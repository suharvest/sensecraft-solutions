"""Shared, engine-free static checks for solution packages.

Pure functions: every check takes ``(sol_dir, sol_data)`` (a solution directory
``Path`` and the parsed ``solution.yaml`` dict) and returns a ``list[str]`` of
human-readable error strings — empty list means "passed".

These are a faithful port of the high-value rules previously enforced only by
the private pytest suite (``tests/unit/test_solution_spec_compliance.py``).
They are reused by:

* the public ``solutionctl validate`` command (author / PR CI self-check), and
* the private compliance tests (which now delegate here — single source of
  truth, no drift).

STRICT CONSTRAINT: this module MUST NOT import ``provisioning_station`` (the
closed engine) or any third-party HTTP client. Only the standard library and
this package's own parser are allowed.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import yaml

from . import markdown_parser as mp

# Field is a remote reference (URL) rather than an on-disk path when it starts
# with one of these schemes — such references are skipped by local-existence
# checks (and validated separately by ``check_urls_reachable``).
_URL_PREFIXES = ("http://", "https://")


def _is_url(value: str) -> bool:
    return isinstance(value, str) and value.startswith(_URL_PREFIXES)


# ---------------------------------------------------------------------------
# Referenced files exist on disk (intro-level references)
# ---------------------------------------------------------------------------


def check_referenced_files(sol_dir: Path, sol_data: dict) -> list[str]:
    """intro description files, cover image, gallery media, preset architecture
    images, and device_catalog images referenced in solution.yaml must exist on
    disk.  ``http(s)://`` references are skipped (those are URLs, not local
    files).

    Faithful port of ``TestReferencedFilesExist``.
    """
    intro = (sol_data.get("intro") or {})
    missing: list[str] = []

    # --- description files (+ i18n) -----------------------------------------
    desc_file = intro.get("description_file")
    if desc_file and not _is_url(desc_file) and not (sol_dir / desc_file).exists():
        missing.append(f"description_file: {desc_file}")
    for lang, path in (intro.get("description_file_i18n") or {}).items():
        if path and not _is_url(path) and not (sol_dir / path).exists():
            missing.append(f"description_file_i18n[{lang}]: {path}")

    # --- cover image --------------------------------------------------------
    cover = intro.get("cover_image") or ""
    if cover and not _is_url(cover) and not (sol_dir / cover).exists():
        missing.append(f"cover_image: {cover}")

    # --- gallery (+ src_i18n) -----------------------------------------------
    for i, item in enumerate(intro.get("gallery") or []):
        if not isinstance(item, dict):
            continue
        src = item.get("src") or ""
        if src and not _is_url(src) and not (sol_dir / src).exists():
            missing.append(f"gallery[{i}].src: {src}")
        for lang, path in (item.get("src_i18n") or {}).items():
            if path and not _is_url(path) and not (sol_dir / path).exists():
                missing.append(f"gallery[{i}].src_i18n[{lang}]: {path}")

    # --- preset architecture images (+ i18n) --------------------------------
    for i, preset in enumerate(intro.get("presets") or []):
        arch = preset.get("architecture_image") or ""
        if arch and not _is_url(arch) and not (sol_dir / arch).exists():
            missing.append(f"presets[{i}].architecture_image: {arch}")
        for lang, path in (preset.get("architecture_image_i18n") or {}).items():
            if path and not _is_url(path) and not (sol_dir / path).exists():
                missing.append(f"presets[{i}].architecture_image_i18n[{lang}]: {path}")

    # --- device_catalog images ----------------------------------------------
    catalog = intro.get("device_catalog") or {}
    for dev_id, dev in catalog.items():
        if not isinstance(dev, dict):
            continue
        img = dev.get("image") or ""
        if img and not _is_url(img) and not (sol_dir / img).exists():
            missing.append(f"device_catalog.{dev_id}.image: {img}")

    return [f"referenced file not found: {m}" for m in missing]


# ---------------------------------------------------------------------------
# Referenced device assets exist on disk (device-YAML-level references)
# ---------------------------------------------------------------------------

# Device-YAML fields that may carry a local file reference. Nested fields
# (e.g. ``source.path``) are handled separately below.
_DEVICE_FLAT_REF_KEYS = ("path", "file", "compose_file", "flow_file")


def _iter_device_refs(node, prefix: str):
    """Yield ``(label, value)`` for every string-valued reference field found
    recursively under ``node``.

    Captures the flat reference keys at any nesting depth (covers
    ``docker.compose_file``, ``nodered.flow_file``, ``firmware.partitions[].path``,
    ``source.path``, ``files[].file``, etc.) without needing to hard-code the
    full device schema.
    """
    if isinstance(node, dict):
        for key, val in node.items():
            label = f"{prefix}.{key}" if prefix else key
            if key == "path" and "dashboards" in prefix:
                continue
            if key in _DEVICE_FLAT_REF_KEYS and isinstance(val, str):
                yield label, val
            else:
                yield from _iter_device_refs(val, label)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            yield from _iter_device_refs(item, f"{prefix}[{i}]")


def check_referenced_device_assets(sol_dir: Path, sol_data: dict) -> list[str]:
    """Local file references inside ``devices/*.yaml`` (compose_file, flow_file,
    firmware path, source.path, etc.) must point to files that exist on disk.

    Resolution mirrors the engine: device asset paths are resolved relative to
    the solution base_path (``sol_dir``). As a conservative fallback we also
    accept a path that exists relative to the device YAML's own parent
    directory (covers ``../`` style references) so this never false-positives
    on a valid solution.  ``http(s)://`` references are skipped.
    """
    devices_dir = sol_dir / "devices"
    if not devices_dir.is_dir():
        return []

    errors: list[str] = []
    for dev_file in sorted(devices_dir.rglob("*.yaml")):
        try:
            data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            # YAML parse errors are surfaced by the schema/semantics checks;
            # don't double-report here.
            continue
        if not isinstance(data, dict):
            continue
        rel = dev_file.relative_to(sol_dir).as_posix()
        for label, ref in _iter_device_refs(data, ""):
            if not ref or _is_url(ref):
                continue
            # Resolve relative to solution dir (engine base_path) OR relative
            # to the device YAML's parent (handles ../ style references).
            if (sol_dir / ref).exists() or (dev_file.parent / ref).exists():
                continue
            errors.append(
                f"device asset not found: {rel}:{label} -> {ref!r}"
            )
    return errors


# ---------------------------------------------------------------------------
# i18n completeness
# ---------------------------------------------------------------------------


def check_i18n_completeness(sol_dir: Path, sol_data: dict) -> list[str]:
    """Solutions shipping bilingual content must populate every ``_i18n`` field
    for each active (non-EN) language; partial i18n silently falls back to EN
    and hides missing translations.

    Faithful port of ``TestI18nCompleteness``.
    """
    data = sol_data

    # Determine which extra languages (beyond EN) are active. A language is
    # "active" if its guide file or description file exists on disk.
    active_langs: set[str] = set()
    deployment = data.get("deployment") or {}
    guide_i18n = deployment.get("guide_file_i18n") or {}
    for lang, rel_path in guide_i18n.items():
        if rel_path and (sol_dir / rel_path).exists():
            active_langs.add(lang)
    intro = data.get("intro") or {}
    desc_i18n = intro.get("description_file_i18n") or {}
    for lang, rel_path in desc_i18n.items():
        if rel_path and (sol_dir / rel_path).exists():
            active_langs.add(lang)

    if not active_langs:
        return []  # Single-language solution, nothing to check

    missing: list[str] = []
    for lang in sorted(active_langs):
        name_i18n = (data.get("name_i18n") or {})
        if not name_i18n.get(lang):
            missing.append(f"name_i18n.{lang}")

        if not intro.get("summary_i18n", {}).get(lang):
            missing.append(f"intro.summary_i18n.{lang}")
        if not intro.get("description_file_i18n", {}).get(lang):
            missing.append(f"intro.description_file_i18n.{lang}")

        if not deployment.get("guide_file_i18n", {}).get(lang):
            missing.append(f"deployment.guide_file_i18n.{lang}")

        for i, preset in enumerate(intro.get("presets") or []):
            if not preset.get("name_i18n", {}).get(lang):
                missing.append(f"intro.presets[{i}].name_i18n.{lang}")
            if preset.get("description") and not preset.get("description_i18n", {}).get(lang):
                missing.append(f"intro.presets[{i}].description_i18n.{lang}")
            for j, grp in enumerate(preset.get("device_groups") or []):
                if not grp.get("name_i18n", {}).get(lang):
                    missing.append(
                        f"intro.presets[{i}].device_groups[{j}].name_i18n.{lang}"
                    )
                if grp.get("description") and not grp.get("description_i18n", {}).get(lang):
                    missing.append(
                        f"intro.presets[{i}].device_groups[{j}].description_i18n.{lang}"
                    )

    return [
        f"missing i18n field ({', '.join(sorted(active_langs))} active): {m}"
        for m in missing
    ]


# ---------------------------------------------------------------------------
# Duplicate IDs within a single solution
# ---------------------------------------------------------------------------


def check_duplicate_ids(sol_data: dict) -> list[str]:
    """No duplicate preset IDs, device_catalog keys, or device_group IDs within
    one solution.  Duplicates cause non-deterministic runtime behavior.

    Faithful port of ``TestNoDuplicateIds``. (Note: yaml.safe_load collapses
    duplicate mapping keys, so duplicate device_catalog keys in raw YAML are
    not detectable here — kept for parity with the source.)
    """
    intro = sol_data.get("intro") or {}
    violations: list[str] = []

    # Duplicate preset IDs
    seen_presets: dict[str, int] = {}
    for i, preset in enumerate(intro.get("presets") or []):
        pid = preset.get("id")
        if not pid:
            continue
        if pid in seen_presets:
            violations.append(
                f"preset id={pid!r} at presets[{i}] duplicates "
                f"presets[{seen_presets[pid]}]"
            )
        else:
            seen_presets[pid] = i

    # Duplicate device_catalog keys
    seen_devices: dict[str, int] = {}
    catalog = intro.get("device_catalog") or {}
    for i, did in enumerate(catalog.keys()):
        if did in seen_devices:
            violations.append(
                f"device_catalog key={did!r} at position {i} duplicates "
                f"position {seen_devices[did]}"
            )
        else:
            seen_devices[did] = i

    # Duplicate device_group IDs within presets
    for pi, preset in enumerate(intro.get("presets") or []):
        seen_groups: dict[str, int] = {}
        for gi, grp in enumerate(preset.get("device_groups") or []):
            gid = grp.get("id")
            if not gid:
                continue
            if gid in seen_groups:
                violations.append(
                    f"presets[{pi}] device_group id={gid!r} at position {gi} "
                    f"duplicates position {seen_groups[gid]}"
                )
            else:
                seen_groups[gid] = gi

    return [f"duplicate id: {v}" for v in violations]


# ---------------------------------------------------------------------------
# device_ref integrity
# ---------------------------------------------------------------------------


def check_device_ref_integrity(sol_data: dict) -> list[str]:
    """Every preset ``device_ref`` must resolve to a key in
    ``intro.device_catalog``.

    Faithful port of ``TestDeviceRefIntegrity``.
    """
    intro = sol_data.get("intro") or {}
    catalog_keys = set((intro.get("device_catalog") or {}).keys())

    broken: list[str] = []
    for preset in intro.get("presets") or []:
        for grp in preset.get("device_groups") or []:
            for opt in grp.get("options") or []:
                ref = opt.get("device_ref")
                if ref and ref not in catalog_keys:
                    broken.append(
                        f"preset={preset.get('id')} group={grp.get('id')} "
                        f"device_ref={ref!r}"
                    )
    return [f"device_ref not in device_catalog: {b}" for b in broken]


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------


_ALLOWED_VERIFIED = {"deploy-smoke", "hardware", "results"}


def check_verification_claims(sol_dir: Path, sol_data: dict) -> list[str]:
    """Guard against fake verification badges.

    A preset may declare attained verification levels in ``verified`` (a list of
    strings): ``deploy-smoke``, ``hardware`` or ``results``. When a preset
    claims ``deploy-smoke`` it MUST be backed by at least one ``docker_deploy``
    device YAML carrying ``docker.ci_smoke: true`` (the CI compose smoke gate),
    otherwise the badge would be unearned. ``hardware`` and ``results`` are
    maintainer attestations and are not machine-checkable here.
    """
    errors: list[str] = []
    presets = (sol_data.get("intro") or {}).get("presets") or []

    # Pass 1: flag illegal verified values
    for preset in presets:
        if not isinstance(preset, dict):
            continue
        preset_id = preset.get("id")
        verified = preset.get("verified") or []
        if not isinstance(verified, list):
            errors.append(
                f"preset={preset_id} verified must be a list of strings, got {type(verified).__name__}"
            )
            continue
        for i, claim in enumerate(verified):
            if claim not in _ALLOWED_VERIFIED:
                errors.append(
                    f"illegal verified claim: preset={preset_id} verified[{i}]={claim!r} "
                    f"(allowed: deploy-smoke, hardware, results)"
                )

    # Pass 2: deploy-smoke claims must be backed by a ci_smoke device
    deploy_smoke_ids = {
        p.get("id")
        for p in presets
        if isinstance(p, dict)
        and isinstance(p.get("verified"), list)
        and "deploy-smoke" in p.get("verified")
        and p.get("id")
    }
    if not deploy_smoke_ids:
        return errors

    guide_rel = (sol_data.get("deployment") or {}).get("guide_file") or "guide.md"
    guide_path = sol_dir / guide_rel
    if not guide_path.is_file():
        for preset_id in sorted(deploy_smoke_ids):
            errors.append(
                f"verification claim not backed by ci_smoke: preset={preset_id} "
                f"verified='deploy-smoke' (guide not found: {guide_rel})"
            )
        return errors

    result = mp.parse_single_language_guide(
        guide_path.read_text(encoding="utf-8"), "en"
    )
    presets_by_id = {p.id: p for p in result.presets}

    for preset_id in sorted(deploy_smoke_ids):
        guide_preset = presets_by_id.get(preset_id)
        has_ci_smoke = False
        if guide_preset:
            config_paths = []
            for step in guide_preset.steps:
                if step.type != "docker_deploy":
                    continue
                if step.config_file:
                    config_paths.append(step.config_file)
                for target in (step.targets or []):
                    if target.config_file:
                        config_paths.append(target.config_file)
            for rel in dict.fromkeys(config_paths):
                dev_path = sol_dir / rel
                if not dev_path.is_file():
                    continue
                data = yaml.safe_load(dev_path.read_text(encoding="utf-8")) or {}
                if (
                    isinstance(data, dict)
                    and data.get("type") == "docker_deploy"
                    and (data.get("docker") or {}).get("ci_smoke") is True
                ):
                    has_ci_smoke = True
                    break
        if not has_ci_smoke:
            errors.append(
                f"verification claim not backed by ci_smoke: preset={preset_id} "
                f"verified='deploy-smoke'"
            )
    return errors


# ---------------------------------------------------------------------------
# Disallowed local media formats (GIFs excluded from desktop packaging)
# ---------------------------------------------------------------------------

_MARKDOWN_LOCAL_GIF_RE = re.compile(
    r"!\[.*?\]\((?!https?://)([^)]+\.gif)\)", re.IGNORECASE
)


def check_no_local_gifs(sol_dir: Path, sol_data: dict) -> list[str]:
    """Local .gif files are not bundled into the desktop installation package
    (excluded in tauri.conf.json to keep desktop installer under target size).

    Solutions must not include local .gif files on disk or reference local .gif
    files in solution.yaml or markdown guides. Animated media must either be
    uploaded to Seeed FTPS CDN (files.seeedstudio.com) or converted to animated
    WebP (.webp).
    """
    errors: list[str] = []

    # 1. On-disk check for *.gif files in solution directory
    if sol_dir.is_dir():
        for gif_path in sorted(sol_dir.rglob("*.gif")):
            if any(part.startswith(".") for part in gif_path.parts):
                continue
            rel = gif_path.relative_to(sol_dir)
            errors.append(
                f"local .gif file found: {rel} — GIFs are excluded from desktop packaging "
                "to prevent bloated installers. Upload to Seeed FTPS CDN (files.seeedstudio.com) "
                "or convert to animated WebP (.webp)."
            )

    # 2. Check solution.yaml field references
    intro = sol_data.get("intro") or {}
    cover = intro.get("cover_image") or ""
    if cover and not _is_url(cover) and cover.lower().endswith(".gif"):
        errors.append(
            f"cover_image references local .gif: {cover} (will not be bundled in desktop app). "
            "Upload to CDN or convert to WebP."
        )

    for i, item in enumerate(intro.get("gallery") or []):
        if not isinstance(item, dict):
            continue
        src = item.get("src") or ""
        if src and not _is_url(src) and src.lower().endswith(".gif"):
            errors.append(
                f"gallery[{i}].src references local .gif: {src} (will not be bundled in desktop app). "
                "Upload to CDN or convert to WebP."
            )
        for lang, path in (item.get("src_i18n") or {}).items():
            if path and not _is_url(path) and path.lower().endswith(".gif"):
                errors.append(
                    f"gallery[{i}].src_i18n[{lang}] references local .gif: {path}. "
                    "Upload to CDN or convert to WebP."
                )

    for i, preset in enumerate(intro.get("presets") or []):
        arch = preset.get("architecture_image") or ""
        if arch and not _is_url(arch) and arch.lower().endswith(".gif"):
            errors.append(
                f"presets[{i}].architecture_image references local .gif: {arch}. "
                "Upload to CDN or convert to WebP."
            )
        for lang, path in (preset.get("architecture_image_i18n") or {}).items():
            if path and not _is_url(path) and path.lower().endswith(".gif"):
                errors.append(
                    f"presets[{i}].architecture_image_i18n[{lang}] references local .gif: {path}. "
                    "Upload to CDN or convert to WebP."
                )

    for dev_id, dev in (intro.get("device_catalog") or {}).items():
        if isinstance(dev, dict):
            img = dev.get("image") or ""
            if img and not _is_url(img) and img.lower().endswith(".gif"):
                errors.append(
                    f"device_catalog.{dev_id}.image references local .gif: {img}. "
                    "Upload to CDN or convert to WebP."
                )

    # 3. Check markdown guides for local .gif references
    if sol_dir.is_dir():
        for md_file in sorted(sol_dir.glob("*.md")):
            try:
                text = md_file.read_text(encoding="utf-8")
            except OSError:
                continue
            for match in _MARKDOWN_LOCAL_GIF_RE.findall(text):
                errors.append(
                    f"markdown image references local .gif: {md_file.name} -> {match}. "
                    "Upload to Seeed FTPS CDN or convert to .webp."
                )

    return errors


# ---------------------------------------------------------------------------
# reCamera .deb package format checks
# ---------------------------------------------------------------------------


def _is_recamera_device(data: dict) -> bool:
    """Return True if device metadata identifies it as a reCamera device."""
    if not isinstance(data, dict):
        return False
    dev_type = str(data.get("type") or "").lower()
    if dev_type == "recamera_cpp":
        return True
    if str(data.get("device_class") or "").lower() == "recamera":
        return True
    target = str(data.get("target_platform") or "").lower()
    if any(k in target for k in ("recamera", "sg2002", "riscv64")):
        return True
    binary = data.get("binary")
    if isinstance(binary, dict) and binary.get("deb_package"):
        return True
    return False


def _parse_ar_members_from_file(file_path: Path) -> list[str] | None:
    """Parse ar archive member names from file_path using stdlib.

    An ar archive starts with 8 bytes b"!<arch>\n".
    Each member has a 60-byte header:
    - 16 bytes: file identifier (name)
    - 42 bytes: metadata (timestamp, uid, gid, mode, size)
    - 2 bytes: trailer (b"`\n")
    Followed by size bytes of data, and 1 byte newline padding if size is odd.

    Returns None if not a valid ar archive, or list of member names.
    """
    try:
        with open(file_path, "rb") as f:
            magic = f.read(8)
            if magic != b"!<arch>\n":
                return None
            names: list[str] = []
            while True:
                header = f.read(60)
                if len(header) < 60:
                    break
                if header[58:60] != b"`\n":
                    break
                raw_name = header[:16].decode("ascii", errors="replace").strip()
                member_name = raw_name.rstrip("/")
                names.append(member_name)
                try:
                    size = int(header[48:58].decode("ascii", errors="replace").strip())
                except ValueError:
                    break
                skip = size + (size % 2)
                f.seek(skip, 1)
            return names
    except OSError:
        return None


def check_recamera_deb_packages(sol_dir: Path, sol_data: dict) -> list[str]:
    """Inspect local deb packages referenced by reCamera devices.

    reCamera Linux uses an older dpkg/busybox ar that does not support zstd
    compression. Packages must be compressed using gzip ('dpkg-deb -Zgzip -b')
    or xz.
    """
    devices_dir = sol_dir / "devices"
    if not devices_dir.is_dir():
        return []

    errors: list[str] = []
    for dev_file in sorted(devices_dir.rglob("*.yaml")):
        try:
            data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
        except (yaml.YAMLError, OSError):
            continue
        if not isinstance(data, dict):
            continue

        if not _is_recamera_device(data):
            continue

        rel = dev_file.relative_to(sol_dir).as_posix()

        # Extract deb_package path (can be binary.deb_package.path, binary.deb_package, or deb_package.path/deb_package)
        deb_pkg = None
        if isinstance(data.get("binary"), dict):
            deb_pkg = data["binary"].get("deb_package")
        if deb_pkg is None:
            deb_pkg = data.get("deb_package")

        deb_path = None
        if isinstance(deb_pkg, dict):
            deb_path = deb_pkg.get("path")
        elif isinstance(deb_pkg, str):
            deb_path = deb_pkg

        if not deb_path or not isinstance(deb_path, str) or _is_url(deb_path):
            continue

        if not deb_path.lower().endswith(".deb"):
            continue

        # Resolve relative to sol_dir, dev_file.parent, or sol_dir / "packages"
        candidate = None
        for base in (sol_dir, dev_file.parent, sol_dir / "packages"):
            p = base / deb_path
            if p.is_file():
                candidate = p
                break

        if candidate is None:
            continue

        members = _parse_ar_members_from_file(candidate)
        if members is None:
            errors.append(
                f"incompatible deb package: invalid ar archive: "
                f"{rel}:binary.deb_package -> {deb_path}"
            )
            continue

        zst_member = next((m for m in members if ".zst" in m), None)
        if zst_member:
            errors.append(
                f"incompatible deb package: reCamera does not support zstd compression: "
                f"{rel}:binary.deb_package -> {zst_member}. "
                "Use 'dpkg-deb -Zgzip -b' to package with gzip."
            )
            continue

        has_control = any(
            m == "control.tar.gz"
            or m == "control.tar.xz"
            or (m.startswith("control.tar.") and (m.endswith(".gz") or m.endswith(".xz")))
            for m in members
        )
        has_data = any(
            m == "data.tar.gz"
            or m == "data.tar.xz"
            or (m.startswith("data.tar.") and (m.endswith(".gz") or m.endswith(".xz")))
            for m in members
        )
        if not (has_control and has_data):
            errors.append(
                f"incompatible deb package: reCamera requires gzip or xz compression: "
                f"{rel}:binary.deb_package (neither .tar.gz nor .tar.xz found for control/data). "
                "Use 'dpkg-deb -Zgzip -b' to package with gzip."
            )

    return errors


# ---------------------------------------------------------------------------
# Device YAML template variable validation
# ---------------------------------------------------------------------------

_BUILTIN_DEVICE_TEMPLATE_VARS: frozenset[str] = frozenset(
    {"host", "username", "port", "password", "solution_dir"}
)
_TEMPLATE_EXPR_RE = re.compile(r"\{\{([^}]*)\}\}")
_GO_TEMPLATE_KEYWORDS = ("range ", "println ", "index ", "%s", "if ", "else ", "with ", "printf ")


def _is_exempt_go_template(expr: str) -> bool:
    """Return True for Go / Docker ``--format`` template expressions."""
    if expr == "...":
        return True
    if expr.startswith((".", "-")):
        return True
    if expr in {"end", "else"}:
        return True
    return any(tok in expr for tok in _GO_TEMPLATE_KEYWORDS)


def _collect_user_input_ids(dev_data: dict) -> set[str]:
    """Collect ``user_inputs[].id`` from root and ``*_overrides`` sections."""
    ids: set[str] = set()
    for inp in dev_data.get("user_inputs") or []:
        if isinstance(inp, dict) and inp.get("id"):
            ids.add(str(inp["id"]))
    for ov_key in ("remote_overrides", "local_overrides"):
        ov = dev_data.get(ov_key)
        if isinstance(ov, dict):
            for inp in ov.get("user_inputs") or []:
                if isinstance(inp, dict) and inp.get("id"):
                    ids.add(str(inp["id"]))
    return ids


def _iter_string_values(node, prefix: str):
    """Yield ``(field_path, string_value)`` recursively from dicts/lists."""
    if isinstance(node, str):
        yield prefix, node
    elif isinstance(node, dict):
        for k, v in node.items():
            child = f"{prefix}.{k}" if prefix else str(k)
            yield from _iter_string_values(v, child)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _iter_string_values(v, f"{prefix}[{i}]")


def _iter_device_template_fields(node: dict, prefix: str = ""):
    """Yield ``(field_path, text, is_shell_run)`` for deployment template
    subtrees only: ``actions.*.run``, ``actions.*.env``, ``docker.remote_path``,
    ``docker.environment``, and ``post_deployment.*``.

    Non-deployment template subtrees (``ha_integration``,
    ``recamera_pro_app.config_when``, ``*.request_template``, etc.) are
    intentionally excluded.
    """
    pfx = f"{prefix}." if prefix else ""

    actions = node.get("actions")
    if isinstance(actions, dict):
        for hook, action_list in actions.items():
            if not isinstance(action_list, list):
                continue
            for idx, action in enumerate(action_list):
                if not isinstance(action, dict):
                    continue
                if isinstance(action.get("run"), str):
                    yield f"{pfx}actions.{hook}[{idx}].run", action["run"], True
                if isinstance(action.get("env"), dict):
                    for fp, val in _iter_string_values(
                        action["env"], f"{pfx}actions.{hook}[{idx}].env"
                    ):
                        yield fp, val, False

    docker = node.get("docker")
    if isinstance(docker, dict):
        if isinstance(docker.get("remote_path"), str):
            yield f"{pfx}docker.remote_path", docker["remote_path"], False
        if isinstance(docker.get("environment"), dict):
            for fp, val in _iter_string_values(
                docker["environment"], f"{pfx}docker.environment"
            ):
                yield fp, val, False

    post_dep = node.get("post_deployment")
    if isinstance(post_dep, dict):
        for fp, val in _iter_string_values(post_dep, f"{pfx}post_deployment"):
            yield fp, val, False


def check_device_template_vars(sol_dir: Path, sol_data: dict) -> list[str]:
    """Validate ``{{...}}`` template placeholders inside deployment subtrees of
    ``devices/*.yaml``.

    Allowed variables are the device's ``user_inputs[].id`` union the engine
    built-in connection/context variables (``host``, ``username``, ``port``,
    ``password``, ``solution_dir``). Shell ``#`` comment lines in ``run:`` and
    Go/Docker ``--format`` templates are exempted.
    """
    devices_dir = sol_dir / "devices"
    if not devices_dir.is_dir():
        return []

    errors: list[str] = []
    for dev_file in sorted(devices_dir.rglob("*.yaml")):
        try:
            data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue

        rel = dev_file.relative_to(sol_dir).as_posix()
        allowed = _BUILTIN_DEVICE_TEMPLATE_VARS | _collect_user_input_ids(data)

        subtrees: list[tuple[dict, str]] = [(data, "")]
        for ov_key in ("remote_overrides", "local_overrides"):
            ov = data.get(ov_key)
            if isinstance(ov, dict):
                subtrees.append((ov, ov_key))

        seen_errors: set[tuple[str, str]] = set()
        for subtree, prefix in subtrees:
            for field_path, text, is_shell_run in _iter_device_template_fields(
                subtree, prefix
            ):
                lines = text.splitlines() if is_shell_run else [text]
                for line in lines:
                    if is_shell_run and line.lstrip().startswith("#"):
                        continue
                    for match in _TEMPLATE_EXPR_RE.finditer(line):
                        expr = match.group(1).strip()
                        if not expr or _is_exempt_go_template(expr):
                            continue
                        if expr not in allowed and (field_path, expr) not in seen_errors:
                            seen_errors.add((field_path, expr))
                            errors.append(
                                f"undefined template variable '{{{{{expr}}}}}' in "
                                f"{rel}:{field_path} (not in user_inputs or built-ins "
                                f"{sorted(_BUILTIN_DEVICE_TEMPLATE_VARS)})"
                            )
    return errors


def run_static_checks(sol_dir: Path, sol_data: dict) -> list[str]:
    """Run all engine-free static checks and return a flat list of errors,
    each prefixed with the originating check name.
    """
    errors: list[str] = []
    errors.extend(
        f"[referenced_files] {e}" for e in check_referenced_files(sol_dir, sol_data)
    )
    errors.extend(
        f"[referenced_device_assets] {e}"
        for e in check_referenced_device_assets(sol_dir, sol_data)
    )
    errors.extend(
        f"[i18n_completeness] {e}" for e in check_i18n_completeness(sol_dir, sol_data)
    )
    errors.extend(f"[duplicate_ids] {e}" for e in check_duplicate_ids(sol_data))
    errors.extend(
        f"[verification_claims] {e}"
        for e in check_verification_claims(sol_dir, sol_data)
    )
    errors.extend(
        f"[device_ref_integrity] {e}" for e in check_device_ref_integrity(sol_data)
    )
    errors.extend(f"[no_local_gifs] {e}" for e in check_no_local_gifs(sol_dir, sol_data))
    errors.extend(
        f"[recamera_deb_format] {e}"
        for e in check_recamera_deb_packages(sol_dir, sol_data)
    )
    errors.extend(
        f"[device_template_vars] {e}"
        for e in check_device_template_vars(sol_dir, sol_data)
    )
    return errors


# ---------------------------------------------------------------------------
# Tier 2 — semantic checks (parseability of referenced compose / flow files)
# ---------------------------------------------------------------------------


def check_semantics(sol_dir: Path, sol_data: dict) -> list[str]:
    """For every device YAML, any ``compose_file`` that exists on disk must
    parse as YAML, and any ``flow_file`` that exists on disk must parse as JSON.

    Missing files are NOT reported here (that's ``check_referenced_device_assets``)
    and URL references are skipped.
    """
    devices_dir = sol_dir / "devices"
    if not devices_dir.is_dir():
        return []

    errors: list[str] = []
    for dev_file in sorted(devices_dir.rglob("*.yaml")):
        try:
            data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        if not isinstance(data, dict):
            continue

        rel = dev_file.relative_to(sol_dir).as_posix()
        for label, ref in _iter_device_refs(data, ""):
            if not ref or _is_url(ref):
                continue
            # Resolve like check_referenced_device_assets.
            candidate = None
            if (sol_dir / ref).exists():
                candidate = sol_dir / ref
            elif (dev_file.parent / ref).exists():
                candidate = dev_file.parent / ref
            if candidate is None:
                continue  # missing — reported elsewhere

            if label.endswith("compose_file"):
                try:
                    yaml.safe_load(candidate.read_text(encoding="utf-8"))
                except yaml.YAMLError as exc:
                    errors.append(
                        f"compose_file does not parse as YAML: "
                        f"{rel}:{label} -> {ref!r}: {exc}"
                    )
            elif label.endswith("flow_file"):
                try:
                    json.loads(candidate.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, ValueError) as exc:
                    errors.append(
                        f"flow_file does not parse as JSON: "
                        f"{rel}:{label} -> {ref!r}: {exc}"
                    )
    return errors


# ---------------------------------------------------------------------------
# Tier 2 — URL reachability (stdlib only, no third-party HTTP)
# ---------------------------------------------------------------------------


def _collect_urls(sol_dir: Path, sol_data: dict) -> list[tuple[str, str]]:
    """Collect ``(label, url)`` for every ``http(s)://`` reference in
    solution.yaml (cover/gallery/architecture/device_catalog images) and in
    every ``devices/*.yaml`` reference field.
    """
    urls: list[tuple[str, str]] = []
    intro = (sol_data.get("intro") or {})

    def add(label: str, value) -> None:
        if _is_url(value):
            urls.append((label, value))

    add("intro.cover_image", intro.get("cover_image"))
    for i, item in enumerate(intro.get("gallery") or []):
        if isinstance(item, dict):
            add(f"intro.gallery[{i}].src", item.get("src"))
            for lang, path in (item.get("src_i18n") or {}).items():
                add(f"intro.gallery[{i}].src_i18n[{lang}]", path)
    for i, preset in enumerate(intro.get("presets") or []):
        add(f"intro.presets[{i}].architecture_image", preset.get("architecture_image"))
        for lang, path in (preset.get("architecture_image_i18n") or {}).items():
            add(f"intro.presets[{i}].architecture_image_i18n[{lang}]", path)
    for dev_id, dev in (intro.get("device_catalog") or {}).items():
        if isinstance(dev, dict):
            add(f"intro.device_catalog.{dev_id}.image", dev.get("image"))

    devices_dir = sol_dir / "devices"
    if devices_dir.is_dir():
        for dev_file in sorted(devices_dir.rglob("*.yaml")):
            try:
                data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
            except yaml.YAMLError:
                continue
            if not isinstance(data, dict):
                continue
            rel = dev_file.relative_to(sol_dir).as_posix()
            for label, ref in _iter_device_refs(data, ""):
                add(f"{rel}:{label}", ref)

    return urls


def _url_status(url: str, timeout: float) -> int | None:
    """Return the HTTP status code for ``url`` (HEAD, falling back to GET), or
    ``None`` if the request could not be completed (network/timeout/DNS).

    Uses only ``urllib`` from the standard library — no third-party deps.
    """
    headers = {"User-Agent": "sensecraft-solution-spec-validator/1.0"}
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            # Some servers reject HEAD with 405/501 — retry as GET. For any
            # other HTTP status (incl. 4xx) return the code so the caller can
            # decide whether it's a dead link.
            if method == "HEAD" and exc.code in (405, 501):
                continue
            return exc.code
        except (urllib.error.URLError, TimeoutError, OSError):
            # Network error / timeout / DNS failure — fall through to retry as
            # GET; if GET also fails we return None (treated as a warning, not
            # a hard failure, to avoid CI flakiness).
            continue
    return None


def _is_recamera_url_reference(sol_dir: Path, label: str) -> bool:
    """Return True if label points to a field in a reCamera device YAML."""
    if not label.startswith("devices/"):
        return False
    dev_rel = label.split(":", 1)[0]
    dev_file = sol_dir / dev_rel
    if not dev_file.is_file():
        return False
    try:
        data = yaml.safe_load(dev_file.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, OSError):
        return False
    return _is_recamera_device(data)


def _check_remote_deb_zstd(url: str, timeout: float) -> bool:
    """Attempt a lightweight Range: bytes=0-2048 request to read the ar header.
    Returns True if the response contains control.tar.zst or data.tar.zst.
    """
    headers = {
        "User-Agent": "sensecraft-solution-spec-validator/1.0",
        "Range": "bytes=0-2048",
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            chunk = resp.read(2048)
            return b"control.tar.zst" in chunk or b"data.tar.zst" in chunk
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
        return False


def check_urls_reachable(sol_dir: Path, sol_data: dict, timeout: float = 10) -> list[str]:
    """Check that every ``http(s)://`` reference is reachable.

    Policy (designed to avoid CI flakiness *and* false positives):
      * **4xx → error** (dead link / typo — the author's fault, deterministic),
        EXCEPT the "exists but gated" codes below.
      * **401 / 403 / 408 / 429 → NOT a failure** — the resource exists, the host
        just refuses automated clients (Cloudflare bot-block, auth, rate-limit).
        e.g. ``files.seeedstudio.com`` images render fine in a browser / the app
        but return 403 to this stdlib client; flagging them would be a false
        positive on a perfectly good CDN.
      * network error / timeout / 5xx → NOT a failure (transient / server-side).

    Stdlib only.
    """
    errors: list[str] = []
    # 4xx codes meaning "exists but gated", never the author's dead-link bug.
    _gated = {401, 403, 408, 429}
    for label, url in _collect_urls(sol_dir, sol_data):
        status = _url_status(url, timeout)
        if status is not None and 400 <= status < 500 and status not in _gated:
            errors.append(f"dead URL ({status}): {label} -> {url}")
            continue

        clean_url = url.split("?")[0].lower()
        if clean_url.endswith(".deb") and _is_recamera_url_reference(sol_dir, label):
            if _check_remote_deb_zstd(url, timeout):
                errors.append(
                    f"incompatible remote deb package: reCamera does not support zstd compression: "
                    f"{label} -> {url}. Use 'dpkg-deb -Zgzip -b' to package with gzip."
                )
    return errors
