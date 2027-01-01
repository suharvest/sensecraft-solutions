#!/usr/bin/env python3
"""Monotonic vision-base CI gate for sensecraft-solutions.

Classifies every service in `solutions/*/devices/*.yaml` (`docker_deploy`) under
`intro.category == "vision_video_ai"` into audited buckets:
  1. Auxiliary / infrastructure / hub / alarm-panel services
     (`scripts/ci/vision_base_auxiliary_services.json`)
  2. Compliant vision-base / vb-runtime services
     (`scripts/ci/vision_base_compliant_registry.json`), distinguishing:
     - `compliant_verified`: provenance_status == "verified" (40-hex base_commit +
       sha256 base_image_digest + verifiable build_record)
     - `compliant_grandfathered`: provenance_status == "grandfathered_pre_gate_unverified"
       (pre-gate images pinned prior to gate enforcement; base_commit must be null;
       NO new grandfathered entries may ever be added)
  3. Audited legacy detection allowlist
     (`scripts/ci/vision_base_legacy_allowlist.json`, monotonic shrink-only)

Legacy allowlist ratchet (entries may be deleted, never added):
  - `compose_file` and `category_reason` are frozen; `legacy_host_python_mounts` may
    only shrink; the image the solution actually uses must equal `image_ref`.
  - `image_ref` may only change in one of two ways, always within the same repository:
      a. pin:     `repo:tag` -> `repo:tag@sha256:<64-hex>` (same tag)
      b. upgrade: `repo:old[@sha256:...]` -> `repo:new@sha256:<64-hex>`, new > old
  - Versions are `MAJOR.MINOR.PATCH`, optionally followed by `-dev`, `-alpha`, `-beta`
    or `-rc` with an optional number (`-rc3`, `-rc.3`). Order within one
    MAJOR.MINOR.PATCH: dev < alpha < beta < rc < release. Any other tag (`slim`,
    `0.16.0-rk`, `jetson-v1.0.3`) cannot be compared, so it can be pinned but not upgraded.
  - Downgrades, a different digest for the same tag, dropping a digest and switching
    repositories fail.

Active compliant service upgrade (image records are never edited or removed):
  - `pinned_digest` of an `active` service may only move to an image already registered on
    the base commit, `verified`, built from Seeed-Solution/vision-base, in the same
    repository. Every other service field stays frozen.
  - The registered `tag` must be strictly higher, compared with the same version rules as
    above plus two tag forms used by published images:
      a. `<version>-<8-hex commit>` ranks as `<version>`; commits have no order, so a
         rebuild needs a higher version.
      b. `w<wave>-<item>-<8-hex commit>` ranks below every version, so it can be left once
         and never returned to.
  - Compose and registry move in one PR.

Registered tags: a new image, a new service, an activation and an upgrade all need an
image whose `tag` is a valid Docker tag, and the compose tag of an active service must
equal it. Older records without a `tag` stay readable but cannot back a new binding.

Two-step reviewed registration workflow (M1):
  - Step 1 (registration-only PR): modifies ONLY
    `scripts/ci/vision_base_compliant_registry.json` (protected by CODEOWNERS),
    adding new `provenance_status == "verified"` image digests and `status == "staged"`
    service entries without touching `solutions/`, `allowlist`, or `auxiliary`.
  - Step 2 (migration PR): updates `solutions/` compose to the pre-registered digest,
    deletes the legacy entry from `vision_base_legacy_allowlist.json`, and transitions
    the pre-registered service entry from `status == "staged"` to `"active"`.
  - Mixed PRs (adding new compliant entries while simultaneously editing `solutions/`
    or `allowlist`) and new `grandfathered_pre_gate_unverified` additions fail closed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, NamedTuple

import yaml

POLICY_FILENAMES = {
    "auxiliary": "vision_base_auxiliary_services.json",
    "compliant": "vision_base_compliant_registry.json",
    "legacy": "vision_base_legacy_allowlist.json",
}

# Only the canonical repo may back a new image, a new service or an activation.
# retail-vision entries stay readable because published images carry that label.
CANONICAL_BASE_REPO = "Seeed-Solution/vision-base"
HISTORICAL_BASE_REPO = "Seeed-Solution/retail-vision"
ACCEPTED_BASE_REPOS = {CANONICAL_BASE_REPO.lower(), HISTORICAL_BASE_REPO.lower()}

COMPLIANT_SERVICE_FIELDS = frozenset(
    {"solution", "device_id", "service", "image_repo", "pinned_digest", "allowed_env_vars", "status"}
)

COMPLIANT_REGISTRY_REL = "scripts/ci/vision_base_compliant_registry.json"
PROVENANCE_VERIFIED = "verified"
PROVENANCE_GRANDFATHERED = "grandfathered_pre_gate_unverified"
VALID_PROVENANCE_STATUSES = {PROVENANCE_VERIFIED, PROVENANCE_GRANDFATHERED}
VALID_SERVICE_STATUSES = {"active", "staged"}

DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VERSION_TAG_RE = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(dev|alpha|beta|rc)(?:\.?(0|[1-9][0-9]*))?)?"
)
# Release stages in ascending order; None is the final release.
VERSION_STAGES = ("dev", "alpha", "beta", "rc", None)
# A tag Docker accepts; whether it can be ordered is a separate question.
IMAGE_TAG_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")
COMMIT_SUFFIX_RE = re.compile(r"-[0-9a-f]{8}\Z")
MILESTONE_TAG_RE = re.compile(r"w[0-9]+-[0-9]+-[0-9a-f]{8}")
TEMPLATE_VAR_RE = re.compile(r"\{\{[^}]+\}\}")
ENV_EXPR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?:(:[-?]|[-?])([^}]*))?\}|\$([A-Za-z_][A-Za-z0-9_]*)")
FORBIDDEN_HOST_PYTHON_RE = re.compile(
    r"(?:^|/)(?:rknnlite|host-python)(?:/|$)|dist-packages/tensorrt(?:_dispatch|_lean)?(?:/|$)|"
    r"site-packages/rknnlite(?:/|$)|/usr/lib/python[0-9.]*/dist-packages(?:/|$)"
)

PLATFORM_PROTECTED_PATHS = (
    ".github/workflows/guard.yml",
    ".github/CODEOWNERS",
    "scripts/ci/check_vision_base_gate.py",
    "scripts/ci/run_vision_base_gate_ci.sh",
    "scripts/ci/vision_base_auxiliary_services.json",
    "scripts/ci/vision_base_compliant_registry.json",
    "scripts/ci/vision_base_legacy_allowlist.json",
    "skills/extend-vision-solution/scripts/check_solution_repo.py",
)

EXTERNAL_PROTECTED_PATHS = (
    ".github/workflows/solution-gate.yml",
    ".github/CODEOWNERS",
    ".github/solution-gate-pin.json",
    ".solution-gate-baseline.json",
)


class ServiceRecord(NamedTuple):
    solution: str
    device_id: str
    device_file: str
    service: str
    compose_file: str
    raw_image: str
    effective_image: str
    env_vars_used: tuple[str, ...]
    unresolved_vars: tuple[str, ...]
    host_python_mounts: tuple[str, ...]

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.solution, self.device_id, self.service)


class GateResult(NamedTuple):
    errors: list[str]
    total_configs: int
    total_services: int
    auxiliary_count: int
    compliant_count: int
    compliant_verified_count: int
    compliant_grandfathered_count: int
    legacy_count: int
    unclassified_count: int


def _parse_env_mapping(raw: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if v is not None:
                out[str(k)] = str(v)
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and "=" in item:
                k, v = item.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def _load_dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def resolve_compose_value(raw: str, env_map: dict[str, str]) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
    """Expand ${VAR:-default} / ${VAR-default} / ${VAR:?err} / ${VAR} / $VAR."""
    vars_used: list[str] = []
    unresolved: list[str] = []

    def _replace(match: re.Match[str]) -> str:
        braced_var, op, operand, bare_var = match.groups()
        var = braced_var or bare_var
        if var not in vars_used:
            vars_used.append(var)
        in_env = var in env_map
        val = env_map.get(var, "")
        if op == ":-":
            if in_env and val != "":
                return val
            return operand or ""
        if op == "-":
            if in_env:
                return val
            return operand or ""
        if op in (":?", "?"):
            if in_env and (val != "" or op == "?"):
                return val
            unresolved.append(var)
            return match.group(0)
        if in_env and val != "":
            return val
        unresolved.append(var)
        return match.group(0)

    resolved = ENV_EXPR_RE.sub(_replace, raw)
    if TEMPLATE_VAR_RE.search(resolved):
        for tm in TEMPLATE_VAR_RE.findall(resolved):
            unresolved.append(tm)
    return resolved, tuple(vars_used), tuple(dict.fromkeys(unresolved))


def split_image_ref(image_ref: str) -> tuple[str, str | None, str | None]:
    """Split image reference into (repo, tag, digest)."""
    digest: str | None = None
    rest = image_ref.strip()
    if "@" in rest:
        rest, digest = rest.split("@", 1)
    last_slash = rest.rfind("/")
    last_colon = rest.rfind(":")
    if last_colon > last_slash:
        repo = rest[:last_colon]
        tag = rest[last_colon + 1 :]
    else:
        repo = rest
        tag = None
    return repo, tag, digest


def extract_host_python_mounts(volumes: Any, env_map: dict[str, str]) -> tuple[str, ...]:
    """Parse both Docker Compose short syntax (src:dst[:mode]) and long syntax (dict)."""
    if not isinstance(volumes, list):
        return ()
    found: list[str] = []
    for entry in volumes:
        src = ""
        dst = ""
        if isinstance(entry, str):
            expanded, _, _ = resolve_compose_value(entry, env_map)
            parts = expanded.split(":")
            if len(parts) >= 2:
                src, dst = parts[0], parts[1]
            else:
                src = expanded
        elif isinstance(entry, dict):
            raw_src = str(entry.get("source") or "")
            raw_dst = str(entry.get("target") or "")
            src, _, _ = resolve_compose_value(raw_src, env_map)
            dst, _, _ = resolve_compose_value(raw_dst, env_map)
        else:
            continue

        if FORBIDDEN_HOST_PYTHON_RE.search(src) or FORBIDDEN_HOST_PYTHON_RE.search(dst):
            norm = f"{src}:{dst}" if dst else src
            found.append(norm)
    return tuple(sorted(set(found)))


def discover_vision_services(repo_root: Path) -> tuple[int, list[ServiceRecord], list[str]]:
    errors: list[str] = []
    records: list[ServiceRecord] = []
    config_count = 0
    solutions_dir = repo_root / "solutions"
    if not solutions_dir.is_dir():
        return 0, [], [f"solutions directory not found under {repo_root}"]

    for sol_yaml in sorted(solutions_dir.glob("*/solution.yaml")):
        sol_dir = sol_yaml.parent
        sol_name = sol_dir.name
        try:
            sol_data = yaml.safe_load(sol_yaml.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            errors.append(f"solutions/{sol_name}/solution.yaml: invalid YAML ({exc})")
            continue
        if not isinstance(sol_data, dict):
            continue
        if (sol_data.get("intro") or {}).get("category") != "vision_video_ai":
            continue

        devices_dir = sol_dir / "devices"
        if not devices_dir.is_dir():
            continue

        for dev_yaml in sorted(devices_dir.glob("*.yaml")):
            try:
                dev_data = yaml.safe_load(dev_yaml.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"solutions/{sol_name}/devices/{dev_yaml.name}: invalid YAML ({exc})")
                continue
            if not isinstance(dev_data, dict):
                continue
            docker = dev_data.get("docker")
            is_docker_deploy = dev_data.get("type") == "docker_deploy" or (
                isinstance(docker, dict) and bool(docker.get("compose_file"))
            )
            if not is_docker_deploy:
                continue
            if not isinstance(docker, dict) or not docker.get("compose_file"):
                errors.append(
                    f"solutions/{sol_name}/devices/{dev_yaml.name}: docker_deploy missing docker.compose_file"
                )
                continue

            config_count += 1
            device_id = str(dev_data.get("id") or dev_yaml.stem)
            compose_rel = str(docker["compose_file"])
            compose_path = sol_dir / compose_rel
            if not compose_path.is_file():
                errors.append(
                    f"solutions/{sol_name}/devices/{dev_yaml.name}: missing compose_file {compose_rel}"
                )
                continue

            try:
                compose_data = yaml.safe_load(compose_path.read_text(encoding="utf-8")) or {}
            except Exception as exc:
                errors.append(f"solutions/{sol_name}/{compose_rel}: invalid YAML ({exc})")
                continue
            if not isinstance(compose_data, dict):
                errors.append(f"solutions/{sol_name}/{compose_rel}: compose root must be a mapping")
                continue

            env_map: dict[str, str] = {}
            env_map.update(_load_dotenv(compose_path.parent / ".env"))
            for ef in (docker.get("env_file"),):
                if isinstance(ef, str):
                    env_map.update(_load_dotenv(sol_dir / ef))
                elif isinstance(ef, list):
                    for item in ef:
                        if isinstance(item, str):
                            env_map.update(_load_dotenv(sol_dir / item))
            env_map.update(_parse_env_mapping(dev_data.get("env")))
            env_map.update(_parse_env_mapping(dev_data.get("environment")))
            env_map.update(_parse_env_mapping(docker.get("env")))
            env_map.update(_parse_env_mapping(docker.get("environment")))

            services = compose_data.get("services")
            if not isinstance(services, dict) or not services:
                errors.append(f"solutions/{sol_name}/{compose_rel}: no services defined")
                continue

            for svc_name, svc_cfg in services.items():
                if not isinstance(svc_cfg, dict):
                    errors.append(
                        f"solutions/{sol_name}/{compose_rel}: service {svc_name!r} must be a mapping"
                    )
                    continue
                raw_image = str(svc_cfg.get("image") or "").strip()
                if not raw_image:
                    errors.append(
                        f"solutions/{sol_name}/{compose_rel}: service {svc_name!r} has empty image"
                    )
                    continue
                eff_image, vars_used, unresolved = resolve_compose_value(raw_image, env_map)
                mounts = extract_host_python_mounts(svc_cfg.get("volumes"), env_map)
                records.append(
                    ServiceRecord(
                        solution=sol_name,
                        device_id=device_id,
                        device_file=dev_yaml.name,
                        service=str(svc_name),
                        compose_file=compose_rel,
                        raw_image=raw_image,
                        effective_image=eff_image,
                        env_vars_used=vars_used,
                        unresolved_vars=unresolved,
                        host_python_mounts=mounts,
                    )
                )

    return config_count, records, errors


# --- policy loading & validation ------------------------------------------

def _load_json(path: Path, label: str) -> tuple[dict[str, Any] | None, list[str]]:
    if not path.is_file():
        return None, [f"{label}: missing required policy file {path}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, [f"{label}: invalid JSON ({exc})"]
    if not isinstance(data, dict):
        return None, [f"{label}: root must be a JSON object"]
    if data.get("schema_version") != 1:
        return None, [f"{label}: schema_version must be 1"]
    return data, []


def load_auxiliary_policy(path: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    data, errors = _load_json(path, "auxiliary_services")
    if data is None:
        return {}, errors
    rules = data.get("service_rules")
    if not isinstance(rules, list) or not rules:
        return {}, ["auxiliary_services: service_rules must be a non-empty list"]
    out: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(rules):
        where = f"auxiliary_services.service_rules[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be an object")
            continue
        svc = item.get("service")
        prefixes = item.get("allowed_image_repos")
        solutions = item.get("solutions")
        if not isinstance(svc, str) or not svc.strip():
            errors.append(f"{where}: missing service name")
            continue
        if svc in out:
            errors.append(f"{where}: duplicate service rule {svc!r}")
            continue
        if not isinstance(prefixes, list) or not prefixes or not all(isinstance(p, str) and p.strip() for p in prefixes):
            errors.append(f"{where}: allowed_image_repos must be a non-empty list of strings")
            continue
        if solutions is not None and (not isinstance(solutions, list) or not all(isinstance(s, str) for s in solutions)):
            errors.append(f"{where}: solutions must be a list of strings when present")
            continue
        out[svc] = {
            "allowed_image_repos": tuple(prefixes),
            "solutions": set(solutions) if solutions is not None else None,
        }
    return out, errors


def _validate_image_provenance(img_meta: dict[str, Any], where: str) -> list[str]:
    status = img_meta.get("provenance_status")
    if status not in VALID_PROVENANCE_STATUSES:
        return [
            f"{where}: provenance_status must be one of {sorted(VALID_PROVENANCE_STATUSES)}, got {status!r}"
        ]
    prov = img_meta.get("base_provenance")
    if not isinstance(prov, dict):
        return [f"{where}: base_provenance must be an object"]

    errs: list[str] = []
    build_record = prov.get("build_record")
    if not isinstance(build_record, str) or not build_record.strip():
        errs.append(f"{where}: base_provenance.build_record is required")

    base_repo = str(prov.get("base_repo") or "")
    if base_repo.lower() not in ACCEPTED_BASE_REPOS:
        errs.append(
            f"{where}: base_provenance.base_repo must be {CANONICAL_BASE_REPO!r} "
            f"(or the historical {HISTORICAL_BASE_REPO!r}), got {base_repo!r}"
        )

    if status == PROVENANCE_VERIFIED:
        base_commit = prov.get("base_commit")
        if not isinstance(base_commit, str) or not HEX40_RE.fullmatch(base_commit):
            errs.append(f"{where}: verified image requires 40-char hex base_provenance.base_commit")
        base_img_digest = prov.get("base_image_digest")
        if not isinstance(base_img_digest, str) or not DIGEST_RE.fullmatch(base_img_digest):
            errs.append(f"{where}: verified image requires sha256:<64-hex> base_provenance.base_image_digest")
        sol_commit = prov.get("solutions_commit")
        if sol_commit is not None and (not isinstance(sol_commit, str) or not HEX40_RE.fullmatch(sol_commit)):
            errs.append(f"{where}: base_provenance.solutions_commit must be a 40-char hex commit SHA")
    else:
        # grandfathered_pre_gate_unverified: MUST NOT fabricate base_commit or base_image_digest
        if prov.get("base_commit") is not None:
            errs.append(
                f"{where}: grandfathered_pre_gate_unverified image must set base_provenance.base_commit=null"
            )
        if prov.get("base_image_digest") is not None:
            errs.append(
                f"{where}: grandfathered_pre_gate_unverified image must set base_provenance.base_image_digest=null"
            )
        fp_commit = prov.get("first_pinned_solutions_commit")
        if not isinstance(fp_commit, str) or not HEX40_RE.fullmatch(fp_commit):
            errs.append(
                f"{where}: grandfathered_pre_gate_unverified requires 40-char hex first_pinned_solutions_commit"
            )
        fp_date = prov.get("first_pinned_date")
        if not isinstance(fp_date, str) or not DATE_RE.fullmatch(fp_date):
            errs.append(
                f"{where}: grandfathered_pre_gate_unverified requires YYYY-MM-DD first_pinned_date"
            )
    return errs


def load_compliant_registry(
    path: Path,
) -> tuple[dict[tuple[str, str, str], dict[str, Any]], dict[str, dict[str, Any]], list[str]]:
    data, errors = _load_json(path, "compliant_registry")
    if data is None:
        return {}, {}, errors
    images = data.get("images")
    services = data.get("services")
    if not isinstance(images, dict) or not images:
        errors.append("compliant_registry: images must be a non-empty object keyed by digest")
        return {}, {}, errors
    if not isinstance(services, list):
        errors.append("compliant_registry: services must be a list")
        return {}, {}, errors

    valid_images: dict[str, dict[str, Any]] = {}
    for digest, img_meta in images.items():
        where = f"compliant_registry.images[{digest!r}]"
        if not DIGEST_RE.fullmatch(str(digest)):
            errors.append(f"{where}: key must be sha256:<64-hex>")
            continue
        if not isinstance(img_meta, dict):
            errors.append(f"{where}: must be an object")
            continue
        repo = img_meta.get("image_repo")
        if not isinstance(repo, str) or not repo.strip():
            errors.append(f"{where}: image_repo is required")
            continue
        errors += _validate_image_provenance(img_meta, where)
        valid_images[digest] = img_meta

    svc_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    for idx, item in enumerate(services):
        where = f"compliant_registry.services[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be an object")
            continue
        unknown = sorted(set(item) - COMPLIANT_SERVICE_FIELDS)
        if unknown:
            errors.append(f"{where}: unknown field(s) {unknown}")
            continue
        sol = item.get("solution")
        dev = item.get("device_id")
        svc = item.get("service")
        digest = item.get("pinned_digest")
        repo = item.get("image_repo")
        allowed_vars = item.get("allowed_env_vars", [])
        if "status" not in item or not isinstance(item.get("status"), str) or item["status"] not in VALID_SERVICE_STATUSES:
            errors.append(
                f"{where}: status is required and must be one of {sorted(VALID_SERVICE_STATUSES)}, "
                f"got {item.get('status')!r}"
            )
            continue
        svc_status = item["status"]
        if not all(isinstance(x, str) and x.strip() for x in (sol, dev, svc, digest, repo)):
            errors.append(f"{where}: solution, device_id, service, image_repo, pinned_digest are required")
            continue
        if not DIGEST_RE.fullmatch(digest):
            errors.append(f"{where}: pinned_digest must be sha256:<64-hex>")
            continue
        if digest not in valid_images:
            errors.append(f"{where}: pinned_digest {digest} not registered in compliant_registry.images")
            continue
        if valid_images[digest].get("image_repo") != repo:
            errors.append(
                f"{where}: image_repo {repo!r} does not match images[{digest}].image_repo "
                f"{valid_images[digest].get('image_repo')!r}"
            )
        if not isinstance(allowed_vars, list) or not all(isinstance(v, str) and v.strip() for v in allowed_vars):
            errors.append(f"{where}: allowed_env_vars must be a list of strings")
            continue
        key = (sol, dev, svc)
        if key in svc_map:
            errors.append(f"{where}: duplicate service key {key}")
            continue
        svc_map[key] = {
            **item,
            "status": svc_status,
            "image_tag": valid_images[digest].get("tag"),
            "provenance_status": valid_images[digest].get("provenance_status"),
            "base_provenance": valid_images[digest].get("base_provenance"),
        }
    return svc_map, valid_images, errors


def load_legacy_allowlist(path: Path) -> tuple[dict[tuple[str, str, str], dict[str, Any]], list[str]]:
    data, errors = _load_json(path, "legacy_allowlist")
    if data is None:
        return {}, errors
    raw_entries = data.get("entries")
    if not isinstance(raw_entries, list):
        return {}, ["legacy_allowlist: entries must be a list"]

    out: dict[tuple[str, str, str], dict[str, Any]] = {}
    for idx, item in enumerate(raw_entries):
        where = f"legacy_allowlist.entries[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be an object")
            continue
        sol = item.get("solution")
        dev = item.get("device_id")
        svc = item.get("service")
        compose_file = item.get("compose_file")
        image_ref = item.get("image_ref")
        reason = item.get("category_reason")
        legacy_mounts = item.get("legacy_host_python_mounts", [])
        if not all(isinstance(x, str) and x.strip() for x in (sol, dev, svc, compose_file, image_ref, reason)):
            errors.append(
                f"{where}: solution, device_id, service, compose_file, image_ref, category_reason are required"
            )
            continue
        if not isinstance(legacy_mounts, list) or not all(isinstance(m, str) for m in legacy_mounts):
            errors.append(f"{where}: legacy_host_python_mounts must be a list of strings")
            continue
        key = (sol, dev, svc)
        if key in out:
            errors.append(f"{where}: duplicate allowlist key {key}")
            continue
        out[key] = {
            "solution": sol,
            "device_id": dev,
            "service": svc,
            "compose_file": compose_file,
            "image_ref": image_ref,
            "category_reason": reason,
            "legacy_host_python_mounts": sorted(set(legacy_mounts)),
        }
    return out, errors


# --- git changed-files helper & ratchet policy comparison -----------------

def compute_git_changed_files(repo_root: Path, base_sha: str) -> tuple[list[str], list[str]]:
    """Compute tracked changed + untracked files relative to base_sha in a git repo."""
    if not HEX40_RE.fullmatch(base_sha) or base_sha == "0" * 40:
        return [], [f"ratchet: invalid or all-zero --base-sha {base_sha!r}"]
    proc = subprocess.run(
        ["git", "diff", "--name-only", base_sha],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return [], [f"ratchet: git diff against {base_sha} failed: {proc.stderr.strip()}"]
    changed = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if untracked.returncode == 0:
        for line in untracked.stdout.splitlines():
            s = line.strip()
            if s and s not in changed:
                changed.append(s)
    return sorted(set(changed)), []


def _parse_version_tag(tag: str | None) -> tuple[int, int, int, int, int] | None:
    """Return a sortable version, or None when the tag is not a comparable version.

    Unknown suffixes are not comparable on purpose: `0.16.0-rk` names a platform
    variant, so ordering it against another suffix could switch variants.
    """
    match = VERSION_TAG_RE.fullmatch(tag or "")
    if match is None:
        return None
    major, minor, patch, stage, number = match.groups()
    return int(major), int(minor), int(patch), VERSION_STAGES.index(stage), int(number or 0)


def _parse_registered_tag(tag: Any) -> tuple[int, int, int, int, int] | None:
    """_parse_version_tag for compliant images, whose tags may end in a build commit."""
    if not isinstance(tag, str):
        return None
    if MILESTONE_TAG_RE.fullmatch(tag):
        return (-1, 0, 0, 0, 0)
    return _parse_version_tag(COMMIT_SUFFIX_RE.sub("", tag))


def _image_ref_change_error(base_ref: str, cand_ref: str, parse_tag=_parse_version_tag) -> str | None:
    """Return why an image_ref change is forbidden and how to fix it, or None if allowed."""
    if cand_ref == base_ref:
        return None
    b_repo, b_tag, b_digest = split_image_ref(base_ref)
    c_repo, c_tag, c_digest = split_image_ref(cand_ref)
    if c_repo != b_repo:
        return f"image repository must stay {b_repo!r}; publish the new version there"
    if c_digest is None or not DIGEST_RE.fullmatch(c_digest):
        return "new image_ref must be pinned; write it as repo:tag@sha256:<64 lowercase hex>"
    if c_tag == b_tag:
        if b_digest is None:
            return None
        return (
            f"tag {b_tag!r} is already pinned to {b_digest}; restore that digest, "
            "or publish the new image under a higher version tag"
        )
    expected = "is not a comparable version (MAJOR.MINOR.PATCH, optionally with -dev/-alpha/-beta/-rc and a number)"
    b_version = parse_tag(b_tag)
    if b_version is None:
        return f"tag {b_tag!r} {expected}; this entry can only keep its tag or migrate to vision-base"
    c_version = parse_tag(c_tag)
    if c_version is None:
        return f"tag {c_tag!r} {expected}; use a version tag higher than {b_tag!r}"
    if c_version <= b_version:
        return f"tag {c_tag!r} is not higher than {b_tag!r}; use a higher version tag"
    return None


def _binding_image_error(meta: dict[str, Any], what: str) -> str | None:
    """New images, new services, activations and active upgrades share this one rule."""
    status = meta.get("provenance_status")
    repo = (meta.get("base_provenance") or {}).get("base_repo")
    if status != PROVENANCE_VERIFIED or repo != CANONICAL_BASE_REPO:
        return (
            f"ratchet: {what} requires a 'verified' image with base_repo={CANONICAL_BASE_REPO!r} "
            f"(got provenance_status={status!r}, base_repo={repo!r}; historical entries are read-only)"
        )
    tag = meta.get("tag")
    if not isinstance(tag, str) or not IMAGE_TAG_RE.fullmatch(tag):
        return f"ratchet: {what} requires a registered image tag (got tag={tag!r}); the compose tag is checked against it"
    return None


def _active_upgrade_error(
    b_entry: dict[str, Any], c_entry: dict[str, Any], base_imgs: dict[str, dict[str, Any]]
) -> str | None:
    """Return why an active service may not move to c_entry's digest, or None if allowed."""
    key = (c_entry["solution"], c_entry["device_id"], c_entry["service"])
    what = f"upgrading active compliant service {key}"
    target = base_imgs.get(c_entry["pinned_digest"])
    if target is None:
        return f"ratchet: {what} requires an image already registered on the base commit; register it first"
    if err := _binding_image_error(target, what):
        return err
    if _parse_registered_tag(b_entry["image_tag"]) is None:
        return f"ratchet: {what}: registered tag {b_entry['image_tag']!r} has no defined version order"
    b_ref, c_ref = (f"{e['image_repo']}:{e['image_tag']}@{e['pinned_digest']}" for e in (b_entry, c_entry))
    if err := _image_ref_change_error(b_ref, c_ref, _parse_registered_tag):
        return f"ratchet: {what} ({b_ref!r} -> {c_ref!r}): {err}"
    return None


def _compare_ratchet_policies(
    base_dir: Path,
    cand_dir: Path,
    *,
    changed_files: list[str] | None = None,
) -> tuple[
    dict[str, dict[str, Any]],
    dict[tuple[str, str, str], dict[str, Any]],
    dict[tuple[str, str, str], dict[str, Any]],
    list[str],
]:
    errors: list[str] = []

    base_aux, errs = load_auxiliary_policy(base_dir / POLICY_FILENAMES["auxiliary"])
    errors += [f"base {e}" for e in errs]
    base_comp_svcs, base_comp_imgs, errs = load_compliant_registry(base_dir / POLICY_FILENAMES["compliant"])
    errors += [f"base {e}" for e in errs]
    base_legacy, errs = load_legacy_allowlist(base_dir / POLICY_FILENAMES["legacy"])
    errors += [f"base {e}" for e in errs]

    cand_aux, errs = load_auxiliary_policy(cand_dir / POLICY_FILENAMES["auxiliary"])
    errors += [f"candidate {e}" for e in errs]
    cand_comp_svcs, cand_comp_imgs, errs = load_compliant_registry(cand_dir / POLICY_FILENAMES["compliant"])
    errors += [f"candidate {e}" for e in errs]
    cand_legacy, errs = load_legacy_allowlist(cand_dir / POLICY_FILENAMES["legacy"])
    errors += [f"candidate {e}" for e in errs]

    if errors:
        return base_aux, base_comp_svcs, base_legacy, errors

    # 1. Auxiliary policy cannot be widened in candidate PR
    for svc, rule in sorted(cand_aux.items()):
        if svc not in base_aux:
            errors.append(f"ratchet: candidate added unauthorized auxiliary service rule {svc!r}")
            continue
        b_rule = base_aux[svc]
        extra_repos = set(rule["allowed_image_repos"]) - set(b_rule["allowed_image_repos"])
        if extra_repos:
            errors.append(
                f"ratchet: candidate widened auxiliary service {svc!r} allowed_image_repos with {sorted(extra_repos)}"
            )
        if b_rule["solutions"] is not None:
            if rule["solutions"] is None or (rule["solutions"] - b_rule["solutions"]):
                errors.append(f"ratchet: candidate widened auxiliary service {svc!r} solutions scope")

    # 2. Legacy allowlist strict monotonicity + frozen metadata
    for key, c_entry in sorted(cand_legacy.items()):
        if key not in base_legacy:
            errors.append(f"ratchet: new legacy allowlist entry forbidden: {key}")
            continue
        b_entry = base_legacy[key]
        if c_entry["compose_file"] != b_entry["compose_file"]:
            errors.append(
                f"ratchet: legacy allowlist entry {key} tampered compose_file "
                f"({b_entry['compose_file']!r} -> {c_entry['compose_file']!r})"
            )
        if c_entry["category_reason"] != b_entry["category_reason"]:
            errors.append(
                f"ratchet: legacy allowlist entry {key} tampered category_reason "
                f"({b_entry['category_reason']!r} -> {c_entry['category_reason']!r})"
            )
        image_error = _image_ref_change_error(b_entry["image_ref"], c_entry["image_ref"])
        if image_error:
            errors.append(
                f"ratchet: legacy allowlist entry {key} altered image_ref "
                f"({b_entry['image_ref']!r} -> {c_entry['image_ref']!r}): {image_error}"
            )
        extra_mounts = set(c_entry["legacy_host_python_mounts"]) - set(b_entry["legacy_host_python_mounts"])
        if extra_mounts:
            errors.append(
                f"ratchet: legacy allowlist entry {key} added forbidden host-python mounts {sorted(extra_mounts)}"
            )

    # 3. Compliant registry monotonic & two-step registration-only rules (M1 + B2):
    #    - Existing base images/services cannot be mutated or removed (except one-way
    #      status transition 'staged' -> 'active' during a Step-2 migration PR, and a
    #      forward pinned_digest upgrade of a service that stays 'active').
    #    - New images/services are ONLY allowed in a registration-only PR where
    #      changed_files == {scripts/ci/vision_base_compliant_registry.json}, every
    #      new image has provenance_status == 'verified', and every new service has
    #      status == 'staged'.
    effective_comp = dict(base_comp_svcs)

    for digest, b_meta in sorted(base_comp_imgs.items()):
        if digest not in cand_comp_imgs:
            errors.append(f"ratchet: candidate removed existing compliant image {digest}")
        elif cand_comp_imgs[digest] != b_meta:
            errors.append(f"ratchet: candidate mutated existing compliant image metadata for {digest}")

    for key, b_entry in sorted(base_comp_svcs.items()):
        if key not in cand_comp_svcs:
            errors.append(f"ratchet: candidate removed existing compliant service {key}")
            continue
        c_entry = cand_comp_svcs[key]
        b_status = b_entry["status"]
        c_status = c_entry["status"]
        # The whole record is frozen; only `status`, or the digest of a service that stays
        # active, may move, and only as checked below.
        movable = {"status", "pinned_digest"} if b_status == c_status == "active" else {"status"}
        if any(c_entry.get(f) != b_entry.get(f) for f in COMPLIANT_SERVICE_FIELDS - movable):
            errors.append(
                f"ratchet: candidate mutated existing compliant service binding for {key}; "
                "register new digests via standalone registration PR"
            )
            continue
        if c_entry["pinned_digest"] != b_entry["pinned_digest"]:
            err = _active_upgrade_error(b_entry, c_entry, base_comp_imgs)
            if err:
                errors.append(err)
            effective_comp[key] = c_entry
        elif b_status == "staged" and c_status == "active":
            # Allowed one-way activation in Step-2 migration PR
            err = _binding_image_error(cand_comp_imgs[c_entry["pinned_digest"]], f"activating compliant service {key}")
            if err:
                errors.append(err)
            effective_comp[key] = c_entry
        elif b_status != c_status:
            errors.append(
                f"ratchet: invalid compliant service status transition for {key} ({b_status!r} -> {c_status!r})"
            )

    new_comp_imgs = set(cand_comp_imgs) - set(base_comp_imgs)
    new_comp_svcs = set(cand_comp_svcs) - set(base_comp_svcs)

    if new_comp_imgs or new_comp_svcs:
        norm_changed = {Path(p).as_posix() for p in (changed_files or []) if p.strip()}
        is_registration_only = (norm_changed == {COMPLIANT_REGISTRY_REL})
        if not is_registration_only:
            errors.append(
                "ratchet: mixed PR forbidden when adding compliant registry entries "
                f"(changed_files={sorted(norm_changed) or ['<unspecified>']}); "
                f"register new verified images/staged services in a standalone CODEOWNERS-reviewed PR "
                f"touching ONLY {COMPLIANT_REGISTRY_REL} first"
            )
        else:
            for digest in sorted(new_comp_imgs):
                meta = cand_comp_imgs[digest]
                if meta.get("provenance_status") != PROVENANCE_VERIFIED:
                    errors.append(
                        f"ratchet: new compliant image {digest} must have provenance_status='verified' "
                        "(new grandfathered_pre_gate_unverified entries are forbidden)"
                    )
                elif err := _binding_image_error(meta, f"new compliant image {digest}"):
                    errors.append(err)
            for key in sorted(new_comp_svcs):
                c_entry = cand_comp_svcs[key]
                if c_entry["status"] != "staged":
                    errors.append(
                        f"ratchet: newly registered compliant service {key} in a registration-only PR "
                        f"must have status='staged' (got {c_entry['status']!r})"
                    )
                if c_entry.get("provenance_status") != PROVENANCE_VERIFIED:
                    errors.append(
                        f"ratchet: newly registered compliant service {key} must reference a 'verified' image"
                    )
                elif err := _binding_image_error(
                    cand_comp_imgs[c_entry["pinned_digest"]], f"new compliant service {key}"
                ):
                    errors.append(err)
                effective_comp[key] = c_entry

    return base_aux, effective_comp, cand_legacy, errors


# --- CODEOWNERS / protected surface / external pin helpers ----------------

def check_codeowners_coverage(
    repo_root: Path,
    required_paths: tuple[str, ...] = PLATFORM_PROTECTED_PATHS,
) -> list[str]:
    """Verify .github/CODEOWNERS exists and assigns owners to every protected path."""
    co_path = repo_root / ".github" / "CODEOWNERS"
    if not co_path.is_file():
        return [".github/CODEOWNERS: missing required CODEOWNERS file"]
    rules: list[tuple[str, list[str]]] = []
    for raw_line in co_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        pat, owners = parts[0], parts[1:]
        if not all(o.startswith("@") or "@" in o for o in owners):
            continue
        rules.append((pat.lstrip("/"), owners))

    def _matches(pattern: str, rel_path: str) -> bool:
        if pattern == rel_path:
            return True
        if pattern.endswith("/"):
            return rel_path.startswith(pattern)
        if pattern.endswith("/*"):
            prefix = pattern[:-1]
            return rel_path.startswith(prefix) and "/" not in rel_path[len(prefix) :]
        if "*" in pattern:
            rx = "^" + re.escape(pattern).replace(r"\*", "[^/]*") + "$"
            return bool(re.match(rx, rel_path))
        return False

    errors: list[str] = []
    for rel in required_paths:
        if not any(_matches(pat, rel) for pat, _owners in rules):
            errors.append(f".github/CODEOWNERS: protected path {rel!r} has no CODEOWNERS rule")
    return errors


def check_protected_surface_changes(
    base_repo_root: Path,
    cand_repo_root: Path,
    protected_paths: tuple[str, ...] = PLATFORM_PROTECTED_PATHS,
    *,
    codeowners_approved: bool = False,
) -> list[str]:
    """Offline helper: detect modifications to protected files between base and candidate."""
    changed: list[str] = []
    for rel in protected_paths:
        b_file = base_repo_root / rel
        c_file = cand_repo_root / rel
        b_bytes = b_file.read_bytes() if b_file.is_file() else None
        c_bytes = c_file.read_bytes() if c_file.is_file() else None
        if b_bytes != c_bytes:
            changed.append(rel)
    if changed and not codeowners_approved:
        return [
            "protected surface modified without CODEOWNERS review approval: "
            + ", ".join(changed)
        ]
    return []


def verify_pin_and_checker_digest(pin_path: Path, checker_bytes: bytes | None) -> list[str]:
    """Offline helper: validate an external repo's .github/solution-gate-pin.json and checker SHA256."""
    errors: list[str] = []
    if not pin_path.is_file():
        return [f"solution-gate-pin: missing {pin_path}"]
    try:
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"solution-gate-pin: invalid JSON ({exc})"]
    if not isinstance(pin, dict) or pin.get("schema_version") != 1:
        return ["solution-gate-pin: schema_version must be 1"]

    ref = str(pin.get("checker_commit_sha") or "")
    expected_sha256 = str(pin.get("checker_sha256") or "")
    if not HEX40_RE.fullmatch(ref) or ref == "0" * 40:
        errors.append(f"solution-gate-pin: invalid or all-zero checker_commit_sha {ref!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
        errors.append(f"solution-gate-pin: invalid checker_sha256 {expected_sha256!r}")
    if checker_bytes is None:
        errors.append("solution-gate-pin: failed to download checker script (fail-closed)")
        return errors
    actual_sha256 = hashlib.sha256(checker_bytes).hexdigest()
    if re.fullmatch(r"[0-9a-f]{64}", expected_sha256) and actual_sha256 != expected_sha256:
        errors.append(
            f"solution-gate-pin: checker SHA256 mismatch (expected={expected_sha256}, actual={actual_sha256})"
        )
    return errors


# --- classification & gate evaluation -------------------------------------

def _is_auxiliary(rec: ServiceRecord, aux_rules: dict[str, dict[str, Any]]) -> bool:
    rule = aux_rules.get(rec.service)
    if not rule:
        return False
    if rule["solutions"] is not None and rec.solution not in rule["solutions"]:
        return False
    repo, _, _ = split_image_ref(rec.effective_image)
    return repo in rule["allowed_image_repos"]


def run_gate(
    repo_root: Path,
    *,
    mode: str = "self-check",
    base_dir: Path | None = None,
    base_sha: str | None = None,
    changed_files: list[str] | None = None,
) -> GateResult:
    cand_policy_dir = repo_root / "scripts" / "ci"
    errors: list[str] = []

    if mode == "self-check":
        aux_rules, e1 = load_auxiliary_policy(cand_policy_dir / POLICY_FILENAMES["auxiliary"])
        comp_svcs, _, e2 = load_compliant_registry(cand_policy_dir / POLICY_FILENAMES["compliant"])
        legacy_map, e3 = load_legacy_allowlist(cand_policy_dir / POLICY_FILENAMES["legacy"])
        errors += e1 + e2 + e3
    elif mode == "ratchet":
        if base_dir is None or not base_dir.is_dir():
            return GateResult(
                errors=[f"ratchet: --base-dir is required and must exist (got {base_dir!r})"],
                total_configs=0,
                total_services=0,
                auxiliary_count=0,
                compliant_count=0,
                compliant_verified_count=0,
                compliant_grandfathered_count=0,
                legacy_count=0,
                unclassified_count=0,
            )
        resolved_changed = changed_files
        if resolved_changed is None and base_sha is not None:
            resolved_changed, git_errs = compute_git_changed_files(repo_root, base_sha)
            errors += git_errs
        aux_rules, comp_svcs, legacy_map, r_errs = _compare_ratchet_policies(
            base_dir,
            cand_policy_dir,
            changed_files=resolved_changed,
        )
        errors += r_errs
    else:
        return GateResult(
            errors=[f"unsupported mode {mode!r}"],
            total_configs=0,
            total_services=0,
            auxiliary_count=0,
            compliant_count=0,
            compliant_verified_count=0,
            compliant_grandfathered_count=0,
            legacy_count=0,
            unclassified_count=0,
        )

    # Disjointness check: active compliant service may NEVER also appear in legacy_allowlist.
    # Staged compliant services MAY coexist with legacy_allowlist while awaiting their Step-2 migration PR.
    for key in sorted(set(comp_svcs) & set(legacy_map)):
        if comp_svcs[key]["status"] == "active":
            errors.append(
                f"policy overlap: active compliant {key} also appears in legacy_allowlist; "
                "remove stale legacy entry"
            )

    total_configs, records, disc_errs = discover_vision_services(repo_root)
    errors += disc_errs

    aux_count = 0
    comp_verified_count = 0
    comp_grandfathered_count = 0
    legacy_count = 0
    unclassified_count = 0
    seen_legacy_keys: set[tuple[str, str, str]] = set()
    seen_comp_keys: set[tuple[str, str, str]] = set()
    seen_service_keys: set[tuple[str, str, str]] = set()

    for rec in records:
        if rec.key in seen_service_keys:
            errors.append(f"duplicate discovered service key {rec.key} in {rec.compose_file}")
            continue
        seen_service_keys.add(rec.key)

        if rec.unresolved_vars:
            errors.append(
                f"{rec.key} ({rec.compose_file}): unresolved image variable(s) "
                f"{list(rec.unresolved_vars)} in {rec.raw_image!r} (fail-closed)"
            )
            unclassified_count += 1
            continue

        # 1. Compliant registry check:
        #    ONLY status == 'active' qualifies as a live compliant match.
        #    A 'staged' entry is permitted ONLY while the service still lives in legacy_allowlist
        #    (waiting for its Step-2 migration PR); once removed from legacy_allowlist, forgetting
        #    to flip status 'staged' -> 'active' MUST fail closed.
        comp_spec = comp_svcs.get(rec.key)
        if comp_spec is not None:
            comp_status = comp_spec["status"]
            if comp_status == "staged":
                if rec.key not in legacy_map:
                    unclassified_count += 1
                    errors.append(
                        f"compliant {rec.key}: service is still 'staged' in {COMPLIANT_REGISTRY_REL} "
                        "after leaving legacy_allowlist; flip status to 'active' in the migration PR"
                    )
                    continue
                # Still in legacy_allowlist -> fall through to legacy_allowlist check below
            else:
                seen_comp_keys.add(rec.key)
                repo, tag, digest = split_image_ref(rec.effective_image)
                allowed_vars = set(comp_spec.get("allowed_env_vars", []))
                if rec.env_vars_used:
                    disallowed = set(rec.env_vars_used) - allowed_vars
                    if disallowed:
                        errors.append(
                            f"compliant {rec.key}: unauthorized image env var(s) {sorted(disallowed)} "
                            f"(allowed: {sorted(allowed_vars)})"
                        )
                if repo != comp_spec["image_repo"] or digest != comp_spec["pinned_digest"]:
                    errors.append(
                        f"compliant {rec.key}: effective image {rec.effective_image!r} does not match "
                        f"registered {comp_spec['image_repo']}@{comp_spec['pinned_digest']}"
                    )
                elif comp_spec["image_tag"] is not None and tag != comp_spec["image_tag"]:
                    errors.append(
                        f"compliant {rec.key}: image tag {tag!r} does not match registered tag "
                        f"{comp_spec['image_tag']!r} for {digest}"
                    )
                if rec.host_python_mounts:
                    errors.append(
                        f"compliant {rec.key}: forbidden host-Python mount(s) {list(rec.host_python_mounts)}"
                    )
                if comp_spec.get("provenance_status") == PROVENANCE_VERIFIED:
                    comp_verified_count += 1
                else:
                    comp_grandfathered_count += 1
                continue

        # 2. Auxiliary service check (dual binding: service name + exact image repo)
        if _is_auxiliary(rec, aux_rules):
            if rec.host_python_mounts:
                errors.append(
                    f"auxiliary {rec.key}: forbidden host-Python mount(s) {list(rec.host_python_mounts)}"
                )
            aux_count += 1
            continue

        # 3. Legacy allowlist check
        if rec.key in legacy_map:
            seen_legacy_keys.add(rec.key)
            entry = legacy_map[rec.key]
            if rec.compose_file != entry["compose_file"]:
                errors.append(
                    f"legacy {rec.key}: compose_file {rec.compose_file!r} does not match "
                    f"allowlist {entry['compose_file']!r}"
                )
            if rec.effective_image != entry["image_ref"]:
                errors.append(
                    f"legacy {rec.key}: effective image {rec.effective_image!r} does not match "
                    f"allowlist image_ref {entry['image_ref']!r}; set both to the same reference in one PR"
                )
            allowed_mounts = set(entry.get("legacy_host_python_mounts", []))
            new_mounts = set(rec.host_python_mounts) - allowed_mounts
            if new_mounts:
                errors.append(
                    f"legacy {rec.key}: newly added forbidden host-Python mount(s) {sorted(new_mounts)}"
                )
            legacy_count += 1
            continue

        # 4. Unclassified -> fail-closed
        unclassified_count += 1
        errors.append(
            f"unclassified service {rec.key} ({rec.compose_file}, image={rec.effective_image!r}): "
            "must be a registered vision-base compliant service or recognized auxiliary service"
        )

    # Stale/residual legacy allowlist entries -> FAIL
    for key in sorted(set(legacy_map) - seen_legacy_keys):
        errors.append(
            f"stale legacy allowlist entry {key}: service no longer exists or moved; remove it"
        )

    # Active compliant entries must exist in repo (staged entries may await migration PR)
    for key, spec in sorted(comp_svcs.items()):
        if key not in seen_comp_keys and spec["status"] == "active":
            errors.append(f"stale compliant registry entry {key}: active service not found in repo")

    if (repo_root / ".github" / "CODEOWNERS").is_file() or mode == "ratchet":
        errors += check_codeowners_coverage(repo_root, PLATFORM_PROTECTED_PATHS)

    return GateResult(
        errors=errors,
        total_configs=total_configs,
        total_services=len(records),
        auxiliary_count=aux_count,
        compliant_count=comp_verified_count + comp_grandfathered_count,
        compliant_verified_count=comp_verified_count,
        compliant_grandfathered_count=comp_grandfathered_count,
        legacy_count=legacy_count,
        unclassified_count=unclassified_count,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Vision-base monotonic CI gate for sensecraft-solutions.")
    ap.add_argument("--repo-root", default=".", help="Path to candidate sensecraft-solutions repo")
    ap.add_argument("--mode", choices=("self-check", "ratchet"), default="self-check")
    ap.add_argument(
        "--base-dir",
        default=None,
        help="Path to trusted base scripts/ci policy directory (required in ratchet mode)",
    )
    ap.add_argument(
        "--base-sha",
        default=None,
        help="Trusted base commit SHA (used in ratchet mode to compute changed files via git diff)",
    )
    ap.add_argument(
        "--changed-files-file",
        default=None,
        help="Optional file listing newline-separated changed repo-relative paths relative to base",
    )
    ap.add_argument("--json", action="store_true", dest="as_json", help="Print machine-readable JSON summary")
    args = ap.parse_args(argv)

    changed_files: list[str] | None = None
    if args.changed_files_file:
        cf_path = Path(args.changed_files_file)
        if not cf_path.is_file():
            print(f"FAIL changed-files-file not found: {cf_path}")
            return 1
        changed_files = [l.strip() for l in cf_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    res = run_gate(
        Path(args.repo_root).resolve(),
        mode=args.mode,
        base_dir=Path(args.base_dir).resolve() if args.base_dir else None,
        base_sha=args.base_sha,
        changed_files=changed_files,
    )

    summary = {
        "ok": len(res.errors) == 0,
        "mode": args.mode,
        "configs": res.total_configs,
        "services": res.total_services,
        "auxiliary": res.auxiliary_count,
        "compliant": res.compliant_count,
        "compliant_verified": res.compliant_verified_count,
        "compliant_grandfathered": res.compliant_grandfathered_count,
        "legacy": res.legacy_count,
        "unclassified": res.unclassified_count,
        "static_boundary_note": (
            "Resolves compose defaults + repo device YAML env/environment + adjacent .env; "
            "external runtime deploy-time shell overrides are outside static inspection scope."
        ),
        "errors": res.errors,
    }
    if args.as_json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(
            f"vision-base-gate ({args.mode}): configs={res.total_configs} services={res.total_services} "
            f"[auxiliary={res.auxiliary_count}, compliant={res.compliant_count} "
            f"(verified={res.compliant_verified_count}, grandfathered={res.compliant_grandfathered_count}), "
            f"legacy={res.legacy_count}, unclassified={res.unclassified_count}]"
        )
        for err in res.errors:
            print(f"FAIL {err}")
        if not res.errors:
            print("OK")
    return 1 if res.errors else 0


if __name__ == "__main__":
    sys.exit(main())
