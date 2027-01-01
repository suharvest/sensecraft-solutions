"""Comprehensive unit & offline workflow tests for scripts/ci/check_vision_base_gate.py
and scripts/ci/run_vision_base_gate_ci.sh (Stage 1 W1-2 M7-b/M7-c + R1 B2/M1/M2/M3).

Run: uv run --with pyyaml --with pytest pytest -v tests/test_vision_base_gate.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
GATE_SCRIPT = REPO_ROOT / "scripts" / "ci" / "check_vision_base_gate.py"
GATE_CI_SH = REPO_ROOT / "scripts" / "ci" / "run_vision_base_gate_ci.sh"
CHECKER_SCRIPT = REPO_ROOT / "skills" / "extend-vision-solution" / "scripts" / "check_solution_repo.py"
FROZEN_SNAPSHOT = REPO_ROOT / "tests" / "fixtures" / "d663a157_vision_snapshot.json"


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gate = _load_module(GATE_SCRIPT, "check_vision_base_gate")
checker = _load_module(CHECKER_SCRIPT, "check_solution_repo")

VALID_DIGEST_A = "sha256:" + "a" * 64
VALID_DIGEST_B = "sha256:" + "b" * 64
VALID_BASE_IMG_DIGEST = "sha256:" + "d" * 64
VALID_COMMIT = "d03e0ec9ff81c1bff0589d623ea00a81e0fb0296"


def _write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _clean_git_env() -> dict[str, str]:
    env = dict(os.environ)
    for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
        env.pop(var, None)
    env["GIT_AUTHOR_NAME"] = "Test"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    return env


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=_clean_git_env(),
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _make_mini_solutions_repo(root: Path, *, real_scripts: bool = False) -> Path:
    """Create a realistic miniature sensecraft-solutions tree with 1 aux, 1 verified compliant, 2 legacy."""
    root.mkdir(parents=True, exist_ok=True)

    (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (root / ".github" / "workflows" / "guard.yml").write_text("name: ci\n", encoding="utf-8")
    (root / ".github" / "CODEOWNERS").write_text(
        "/.github/CODEOWNERS @suharvest\n"
        "/.github/workflows/guard.yml @suharvest\n"
        "/scripts/ci/check_vision_base_gate.py @suharvest\n"
        "/scripts/ci/run_vision_base_gate_ci.sh @suharvest\n"
        "/scripts/ci/vision_base_auxiliary_services.json @suharvest\n"
        "/scripts/ci/vision_base_compliant_registry.json @suharvest\n"
        "/scripts/ci/vision_base_legacy_allowlist.json @suharvest\n"
        "/skills/extend-vision-solution/scripts/check_solution_repo.py @suharvest\n",
        encoding="utf-8",
    )
    (root / "scripts" / "ci").mkdir(parents=True, exist_ok=True)
    if real_scripts:
        shutil.copy2(GATE_SCRIPT, root / "scripts" / "ci" / "check_vision_base_gate.py")
        shutil.copy2(GATE_CI_SH, root / "scripts" / "ci" / "run_vision_base_gate_ci.sh")
    else:
        (root / "scripts" / "ci" / "check_vision_base_gate.py").write_text("# gate\n", encoding="utf-8")
        (root / "scripts" / "ci" / "run_vision_base_gate_ci.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    (root / "skills" / "extend-vision-solution" / "scripts").mkdir(parents=True, exist_ok=True)
    (root / "skills" / "extend-vision-solution" / "scripts" / "check_solution_repo.py").write_text(
        "# checker\n", encoding="utf-8"
    )

    s1 = root / "solutions" / "parking_demo"
    (s1 / "devices").mkdir(parents=True)
    (s1 / "assets").mkdir(parents=True)
    (s1 / "solution.yaml").write_text("intro:\n  category: vision_video_ai\n", encoding="utf-8")
    (s1 / "devices" / "rk3576.yaml").write_text(
        "id: rk3576_demo\n"
        "type: docker_deploy\n"
        "docker:\n"
        "  compose_file: assets/docker-compose.yml\n"
        "  environment:\n"
        "    PARKING_HEALTH_PORT: '8099'\n",
        encoding="utf-8",
    )
    (s1 / "assets" / "docker-compose.yml").write_text(
        "services:\n"
        "  parking:\n"
        f"    image: ${{PARKING_IMAGE:-sensecraft-missionpack.seeed.cn/solution/nrd-parking-rk:20261223-global@{VALID_DIGEST_A}}}\n"
        "    volumes:\n"
        "      - type: bind\n"
        "        source: /usr/lib/librknnrt.so\n"
        "        target: /usr/lib/librknnrt.so\n"
        "        read_only: true\n",
        encoding="utf-8",
    )

    s2 = root / "solutions" / "fire_demo"
    (s2 / "devices").mkdir(parents=True)
    (s2 / "assets" / "rk").mkdir(parents=True)
    (s2 / "assets" / "jetson").mkdir(parents=True)
    (s2 / "solution.yaml").write_text("intro:\n  category: vision_video_ai\n", encoding="utf-8")
    (s2 / "devices" / "rk3576.yaml").write_text(
        "id: rk3576_fire\ntype: docker_deploy\ndocker:\n  compose_file: assets/rk/docker-compose.yml\n",
        encoding="utf-8",
    )
    (s2 / "devices" / "jetson.yaml").write_text(
        "id: jetson_fire\ntype: docker_deploy\ndocker:\n  compose_file: assets/jetson/docker-compose.yml\n",
        encoding="utf-8",
    )
    (s2 / "assets" / "rk" / "docker-compose.yml").write_text(
        "services:\n"
        "  mosquitto:\n"
        "    image: eclipse-mosquitto:2.0\n"
        "  fire-vision:\n"
        "    image: ${FIRE_IMAGE:-sensecraft-missionpack.seeed.cn/solution/fire-smoke-rk:0.1.0}\n",
        encoding="utf-8",
    )
    (s2 / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        "    image: sensecraft-missionpack.seeed.cn/solution/fire-smoke-jetson:0.1.0\n",
        encoding="utf-8",
    )

    _write_json(
        root / "scripts" / "ci" / "vision_base_auxiliary_services.json",
        {
            "schema_version": 1,
            "service_rules": [
                {"service": "mosquitto", "allowed_image_repos": ["eclipse-mosquitto"]},
            ],
        },
    )
    _write_json(
        root / "scripts" / "ci" / "vision_base_compliant_registry.json",
        {
            "schema_version": 1,
            "images": {
                VALID_DIGEST_A: {
                    "image_repo": "sensecraft-missionpack.seeed.cn/solution/nrd-parking-rk",
                    "provenance_status": "verified",
                    "base_provenance": {
                        "base_repo": "Seeed-Solution/retail-vision",
                        "base_commit": VALID_COMMIT,
                        "base_image_digest": VALID_BASE_IMG_DIGEST,
                        "build_record": "verified OCI build record",
                    },
                }
            },
            "services": [
                {
                    "solution": "parking_demo",
                    "device_id": "rk3576_demo",
                    "service": "parking",
                    "image_repo": "sensecraft-missionpack.seeed.cn/solution/nrd-parking-rk",
                    "pinned_digest": VALID_DIGEST_A,
                    "allowed_env_vars": ["PARKING_IMAGE"],
                    "status": "active",
                }
            ],
        },
    )
    _write_json(
        root / "scripts" / "ci" / "vision_base_legacy_allowlist.json",
        {
            "schema_version": 1,
            "entries": [
                {
                    "solution": "fire_demo",
                    "device_id": "rk3576_fire",
                    "service": "fire-vision",
                    "compose_file": "assets/rk/docker-compose.yml",
                    "image_ref": "sensecraft-missionpack.seeed.cn/solution/fire-smoke-rk:0.1.0",
                    "category_reason": "legacy_rknn_detector",
                },
                {
                    "solution": "fire_demo",
                    "device_id": "jetson_fire",
                    "service": "fire-vision",
                    "compose_file": "assets/jetson/docker-compose.yml",
                    "image_ref": "sensecraft-missionpack.seeed.cn/solution/fire-smoke-jetson:0.1.0",
                    "category_reason": "legacy_jetson_detector",
                },
            ],
        },
    )
    return root


def _materialize_frozen_snapshot(root: Path) -> dict:
    """Materialize the frozen d663a157 72/141 snapshot into an isolated tmp directory."""
    snap = json.loads(FROZEN_SNAPSHOT.read_text(encoding="utf-8"))
    root.mkdir(parents=True, exist_ok=True)
    (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (root / ".github" / "workflows" / "guard.yml").write_text("name: ci\n", encoding="utf-8")
    shutil.copy2(REPO_ROOT / ".github" / "CODEOWNERS", root / ".github" / "CODEOWNERS")
    (root / "scripts" / "ci").mkdir(parents=True, exist_ok=True)
    for fname, content in snap["policies"].items():
        _write_json(root / "scripts" / "ci" / fname, content)
    for sol_name, sol_spec in snap["solutions"].items():
        sol_dir = root / "solutions" / sol_name
        (sol_dir / "devices").mkdir(parents=True, exist_ok=True)
        (sol_dir / "solution.yaml").write_text("intro:\n  category: vision_video_ai\n", encoding="utf-8")
        (sol_dir / "description.md").write_text(f"# {sol_name}\n", encoding="utf-8")
        for dy_name, dy_obj in sol_spec["devices"].items():
            (sol_dir / "devices" / dy_name).write_text(
                yaml.safe_dump(dy_obj, sort_keys=False), encoding="utf-8"
            )
        for cf_rel, cf_obj in sol_spec["composes"].items():
            cpath = sol_dir / cf_rel
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(yaml.safe_dump(cf_obj, sort_keys=False), encoding="utf-8")
    return snap


# === Case 1: allowlist new key, duplicate key, tampered compose_file/reason, stale entry ===

def test_case1_allowlist_expansion_duplicate_tamper_and_stale(tmp_path):
    base = _make_mini_solutions_repo(tmp_path / "base")
    cand = tmp_path / "cand"

    def _fresh_cand():
        if cand.exists():
            shutil.rmtree(cand)
        shutil.copytree(base, cand)
        return cand

    _fresh_cand()
    res0 = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert res0.errors == []

    # 1a) Adding a new allowlist key -> FAIL
    _fresh_cand()
    al_path = cand / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
    al = json.loads(al_path.read_text())
    al["entries"].append({
        "solution": "new_sol",
        "device_id": "rk3576",
        "service": "det",
        "compose_file": "assets/docker-compose.yml",
        "image_ref": "sensecraft-missionpack.seeed.cn/solution/new-det:0.1.0",
        "category_reason": "legacy_rknn_detector",
    })
    _write_json(al_path, al)
    res_new = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("new legacy allowlist entry forbidden" in e for e in res_new.errors)

    # 1b) Duplicate key in allowlist -> FAIL
    _fresh_cand()
    al = json.loads(al_path.read_text())
    al["entries"].append(dict(al["entries"][0]))
    _write_json(al_path, al)
    res_dup = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("duplicate allowlist key" in e for e in res_dup.errors)

    # 1c) Tampered compose_file -> FAIL
    _fresh_cand()
    al = json.loads(al_path.read_text())
    al["entries"][0]["compose_file"] = "assets/rk/other-compose.yml"
    _write_json(al_path, al)
    res_cf = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("tampered compose_file" in e for e in res_cf.errors)

    # 1d) Tampered category_reason -> FAIL
    _fresh_cand()
    al = json.loads(al_path.read_text())
    al["entries"][0]["category_reason"] = "excused_forever"
    _write_json(al_path, al)
    res_reason = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("tampered category_reason" in e for e in res_reason.errors)

    # 1e) Stale/residual allowlist entry -> FAIL
    _fresh_cand()
    (cand / "solutions" / "fire_demo" / "devices" / "jetson.yaml").unlink()
    res_stale = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("stale legacy allowlist entry" in e and "jetson_fire" in e for e in res_stale.errors)


# === Case 2: Real two-PR sequential merge simulation ===

def test_case2_real_two_pr_sequential_merge_simulation(tmp_path):
    main_t0 = _make_mini_solutions_repo(tmp_path / "main_t0")

    pr1 = tmp_path / "pr1"
    shutil.copytree(main_t0, pr1)
    (pr1 / "solutions" / "fire_demo" / "devices" / "jetson.yaml").unlink()
    al1_path = pr1 / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
    al1 = json.loads(al1_path.read_text())
    al1["entries"] = [e for e in al1["entries"] if e["device_id"] != "jetson_fire"]
    _write_json(al1_path, al1)
    assert gate.run_gate(pr1, mode="ratchet", base_dir=main_t0 / "scripts" / "ci").errors == []

    main_t1 = pr1
    pr2 = tmp_path / "pr2"
    shutil.copytree(main_t0, pr2)
    (pr2 / "solutions" / "fire_demo" / "README.md").write_text("docs tweak\n", encoding="utf-8")
    res_pr2_against_t1 = gate.run_gate(pr2, mode="ratchet", base_dir=main_t1 / "scripts" / "ci")
    assert any("new legacy allowlist entry forbidden" in e and "jetson_fire" in e for e in res_pr2_against_t1.errors)


# === Case 3: Fail-closed missing policy / base_dir / pin helper ===

def test_case3_fail_closed_missing_policy_and_pin_helper(tmp_path):
    base = _make_mini_solutions_repo(tmp_path / "base")
    cand = tmp_path / "cand"
    shutil.copytree(base, cand)

    (base / "scripts" / "ci" / "vision_base_legacy_allowlist.json").unlink()
    res_missing = gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("missing required policy file" in e for e in res_missing.errors)

    res_nobase = gate.run_gate(cand, mode="ratchet", base_dir=tmp_path / "nonexistent")
    assert any("--base-dir is required" in e for e in res_nobase.errors)

    real_checker_bytes = CHECKER_SCRIPT.read_bytes()
    real_sha256 = hashlib.sha256(real_checker_bytes).hexdigest()
    pin_zero = _write_json(
        tmp_path / "pin_zero.json",
        {"schema_version": 1, "checker_commit_sha": "0" * 40, "checker_sha256": real_sha256},
    )
    assert any("all-zero" in e for e in gate.verify_pin_and_checker_digest(pin_zero, real_checker_bytes))

    pin_ok = _write_json(
        tmp_path / "pin_ok.json",
        {"schema_version": 1, "checker_commit_sha": VALID_COMMIT, "checker_sha256": real_sha256},
    )
    assert any("failed to download" in e for e in gate.verify_pin_and_checker_digest(pin_ok, None))
    assert any("SHA256 mismatch" in e for e in gate.verify_pin_and_checker_digest(pin_ok, b"tampered"))
    assert gate.verify_pin_and_checker_digest(pin_ok, real_checker_bytes) == []


# === Case 4: Real compose image swap, ${VAR:-default}, device env override mismatch, short & long mounts ===

def test_case4_real_compose_image_override_and_short_long_host_python_mounts(tmp_path):
    base = _make_mini_solutions_repo(tmp_path / "base")

    def _clone(name: str) -> Path:
        dst = tmp_path / name
        shutil.copytree(base, dst)
        return dst

    # 4a) Legacy service swaps to unmatched image -> FAIL
    c1 = _clone("c1")
    (c1 / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n  fire-vision:\n    image: sensecraft-missionpack.seeed.cn/solution/rogue:9.9.9\n",
        encoding="utf-8",
    )
    r1 = gate.run_gate(c1, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("does not match allowlist image_ref" in e for e in r1.errors)

    # 4b) ${VAR:-default} default image changed -> FAIL
    c2 = _clone("c2")
    (c2 / "solutions" / "fire_demo" / "assets" / "rk" / "docker-compose.yml").write_text(
        "services:\n"
        "  mosquitto:\n"
        "    image: eclipse-mosquitto:2.0\n"
        "  fire-vision:\n"
        "    image: ${FIRE_IMAGE:-sensecraft-missionpack.seeed.cn/solution/fire-smoke-rk:0.2.0-unreviewed}\n",
        encoding="utf-8",
    )
    r2 = gate.run_gate(c2, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("does not match allowlist image_ref" in e for e in r2.errors)

    # 4c) Compose default is VALID, but device YAML docker.environment overrides PARKING_IMAGE -> FAIL
    c3 = _clone("c3")
    (c3 / "solutions" / "parking_demo" / "devices" / "rk3576.yaml").write_text(
        "id: rk3576_demo\n"
        "type: docker_deploy\n"
        "docker:\n"
        "  compose_file: assets/docker-compose.yml\n"
        "  environment:\n"
        "    PARKING_IMAGE: sensecraft-missionpack.seeed.cn/solution/unregistered-parking:latest\n",
        encoding="utf-8",
    )
    r3 = gate.run_gate(c3, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("effective image" in e and "unregistered-parking:latest" in e for e in r3.errors)

    # 4d) Unresolved ${IMAGE} without default -> FAIL
    c3b = _clone("c3b")
    (c3b / "solutions" / "parking_demo" / "assets" / "docker-compose.yml").write_text(
        "services:\n  parking:\n    image: ${PARKING_IMAGE}\n",
        encoding="utf-8",
    )
    r3b = gate.run_gate(c3b, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("unresolved image variable" in e for e in r3b.errors)

    # 4e) Short-syntax host-Python rknnlite mount -> FAIL
    c4 = _clone("c4")
    (c4 / "solutions" / "fire_demo" / "assets" / "rk" / "docker-compose.yml").write_text(
        "services:\n"
        "  mosquitto:\n"
        "    image: eclipse-mosquitto:2.0\n"
        "  fire-vision:\n"
        "    image: ${FIRE_IMAGE:-sensecraft-missionpack.seeed.cn/solution/fire-smoke-rk:0.1.0}\n"
        "    volumes:\n"
        "      - /usr/lib/python3/dist-packages/rknnlite:/host-python/rknnlite:ro\n",
        encoding="utf-8",
    )
    r4 = gate.run_gate(c4, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("newly added forbidden host-Python mount" in e for e in r4.errors)

    # 4f) Long-syntax `type: bind` host-Python tensorrt mount -> FAIL
    c5 = _clone("c5")
    (c5 / "solutions" / "parking_demo" / "assets" / "docker-compose.yml").write_text(
        "services:\n"
        "  parking:\n"
        f"    image: ${{PARKING_IMAGE:-sensecraft-missionpack.seeed.cn/solution/nrd-parking-rk:20261223-global@{VALID_DIGEST_A}}}\n"
        "    volumes:\n"
        "      - type: bind\n"
        "        source: /usr/lib/python3.10/dist-packages/tensorrt\n"
        "        target: /host-python/tensorrt\n"
        "        read_only: true\n",
        encoding="utf-8",
    )
    r5 = gate.run_gate(c5, mode="ratchet", base_dir=base / "scripts" / "ci")
    assert any("forbidden host-Python mount" in e for e in r5.errors)


# === Case 5 (B2 + M1): Verified vs grandfathered schema & real 3-step registration->migration->mixed-PR ===

def test_case5_b2_provenance_validation_and_m1_three_step_workflow(tmp_path):
    """End-to-end test of R1 B2 + M1 using actual run_vision_base_gate_ci.sh on a real local git repo:
    1) Standalone registration-only PR (only compliant_registry changed, verified + staged) -> PASS
    2) Follow-up migration PR (compose switched + allowlist deleted + staged->active) -> PASS
    3) Negative: mixed PR (registry + solutions in same PR) and new grandfathered addition -> FAIL
    """
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare", "-b", "main")

    work = tmp_path / "work"
    _make_mini_solutions_repo(work, real_scripts=True)
    _git(work, "init", "-b", "main")
    _git(work, "remote", "add", "origin", str(bare))
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "base")
    _git(work, "push", "-u", "origin", "main")
    sha_t0 = _git(work, "rev-parse", "HEAD")

    runner_tmp = tmp_path / "runner_tmp"
    runner_tmp.mkdir()

    def _run_ci(event: str, base_sha: str, repo_dir: Path) -> subprocess.CompletedProcess[str]:
        env = _clean_git_env()
        env.update({
            "EVENT_NAME": event,
            "PR_BASE_SHA": base_sha if event == "pull_request" else "",
            "MG_BASE_SHA": base_sha if event == "merge_group" else "",
            "PUSH_BEFORE_SHA": base_sha if event == "push" else "",
            "GITHUB_WORKSPACE": str(repo_dir),
            "RUNNER_TEMP": str(runner_tmp),
            "VB_GATE_PYTHON": sys.executable,
        })
        return subprocess.run(
            ["bash", str(repo_dir / "scripts" / "ci" / "run_vision_base_gate_ci.sh")],
            cwd=repo_dir,
            env=env,
            capture_output=True,
            text=True,
        )

    # --- Step 1: Standalone registration-only PR (verified image + staged service) -> PASS ---
    _git(work, "checkout", "-b", "pr-step1-register")
    reg_path = work / "scripts" / "ci" / "vision_base_compliant_registry.json"
    reg = json.loads(reg_path.read_text())
    reg["images"][VALID_DIGEST_B] = {
        "image_repo": "sensecraft-missionpack.seeed.cn/solution/fire-thin-app",
        "tag": "0.2.0",
        "provenance_status": "verified",
        "base_provenance": {
            "base_repo": "Seeed-Solution/vision-base",
            "base_commit": VALID_COMMIT,
            "base_image_digest": VALID_BASE_IMG_DIGEST,
            "build_record": "verified build of fire-thin-app on vision-base",
        },
    }
    reg["services"].append({
        "solution": "fire_demo",
        "device_id": "jetson_fire",
        "service": "fire-vision",
        "image_repo": "sensecraft-missionpack.seeed.cn/solution/fire-thin-app",
        "pinned_digest": VALID_DIGEST_B,
        "allowed_env_vars": [],
        "status": "staged",
    })
    _write_json(reg_path, reg)
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "ci: register verified fire-thin-app digest (staged)")

    p1 = _run_ci("pull_request", sha_t0, work)
    assert p1.returncode == 0, f"Step 1 failed:\n{p1.stdout}\n{p1.stderr}"
    assert "compliant=1 (verified=1, grandfathered=0), legacy=2" in p1.stdout
    assert list(runner_tmp.iterdir()) == []

    # Merge Step 1 into origin/main
    _git(work, "checkout", "main")
    _git(work, "merge", "--ff-only", "pr-step1-register")
    _git(work, "push", "origin", "main")
    sha_t1 = _git(work, "rev-parse", "HEAD")

    # --- Step 2: Migration PR referencing pre-registered digest + deleting allowlist + staged->active -> PASS ---
    _git(work, "checkout", "-b", "pr-step2-migrate")
    (work / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        f"    image: sensecraft-missionpack.seeed.cn/solution/fire-thin-app:0.2.0@{VALID_DIGEST_B}\n",
        encoding="utf-8",
    )
    al_path = work / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
    al = json.loads(al_path.read_text())
    al["entries"] = [e for e in al["entries"] if e["device_id"] != "jetson_fire"]
    _write_json(al_path, al)
    reg2 = json.loads(reg_path.read_text())
    for s in reg2["services"]:
        if s["device_id"] == "jetson_fire":
            s["status"] = "active"
    _write_json(reg_path, reg2)
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "feat: migrate jetson_fire to verified fire-thin-app")

    p2 = _run_ci("pull_request", sha_t1, work)
    assert p2.returncode == 0, f"Step 2 failed:\n{p2.stdout}\n{p2.stderr}"
    assert "compliant=2 (verified=2, grandfathered=0), legacy=1" in p2.stdout
    assert list(runner_tmp.iterdir()) == []

    # --- Step 2b (M1 negative): Migration PR deletes allowlist & updates compose,
    #     but FORGETS to flip status 'staged' -> 'active' -> MUST FAIL closed ---
    _git(work, "checkout", "-b", "pr-step2-forgot-active", sha_t1)
    (work / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        f"    image: sensecraft-missionpack.seeed.cn/solution/fire-thin-app:0.2.0@{VALID_DIGEST_B}\n",
        encoding="utf-8",
    )
    al_forgot = json.loads(al_path.read_text())
    al_forgot["entries"] = [e for e in al_forgot["entries"] if e["device_id"] != "jetson_fire"]
    _write_json(al_path, al_forgot)
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "bad: migrated compose & allowlist without flipping staged->active")

    p2_forgot = _run_ci("pull_request", sha_t1, work)
    assert p2_forgot.returncode != 0, "migration omitting staged->active must fail"
    assert "still 'staged' in scripts/ci/vision_base_compliant_registry.json" in p2_forgot.stdout
    assert list(runner_tmp.iterdir()) == []

    # --- Step 2c (M1 negative): Migration PR deletes status field entirely instead of
    #     explicitly setting status='active' -> MUST FAIL closed (no implicit active default) ---
    _git(work, "checkout", "-b", "pr-step2-missing-status", sha_t1)
    (work / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        f"    image: sensecraft-missionpack.seeed.cn/solution/fire-thin-app:0.2.0@{VALID_DIGEST_B}\n",
        encoding="utf-8",
    )
    al_missing = json.loads(al_path.read_text())
    al_missing["entries"] = [e for e in al_missing["entries"] if e["device_id"] != "jetson_fire"]
    _write_json(al_path, al_missing)
    reg_missing = json.loads(reg_path.read_text())
    for s in reg_missing["services"]:
        if s["device_id"] == "jetson_fire":
            s.pop("status", None)
    _write_json(reg_path, reg_missing)
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "bad: migrated without explicit status field")

    p2_missing = _run_ci("pull_request", sha_t1, work)
    assert p2_missing.returncode != 0, "migration omitting status field must fail closed"
    assert "status is required and must be one of ['active', 'staged']" in p2_missing.stdout
    assert list(runner_tmp.iterdir()) == []

    # --- Step 3a: Mixed PR (registering new compliant entry + editing solutions/ in same PR) -> FAIL ---
    _git(work, "checkout", "-b", "pr-step3-mixed", sha_t0)
    reg_m = json.loads(reg_path.read_text())
    reg_m["images"][VALID_DIGEST_B] = reg["images"][VALID_DIGEST_B]
    reg_m["services"].append({
        "solution": "fire_demo",
        "device_id": "jetson_fire",
        "service": "fire-vision",
        "image_repo": "sensecraft-missionpack.seeed.cn/solution/fire-thin-app",
        "pinned_digest": VALID_DIGEST_B,
        "allowed_env_vars": [],
        "status": "staged",
    })
    _write_json(reg_path, reg_m)
    (work / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        f"    image: sensecraft-missionpack.seeed.cn/solution/fire-thin-app:0.2.0@{VALID_DIGEST_B}\n",
        encoding="utf-8",
    )
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "bad: mixed registration and migration")

    p3a = _run_ci("pull_request", sha_t0, work)
    assert p3a.returncode != 0
    assert "mixed PR forbidden" in p3a.stdout
    assert list(runner_tmp.iterdir()) == []

    # --- Step 3b: Registration-only PR trying to add a NEW grandfathered_pre_gate_unverified image -> FAIL ---
    _git(work, "checkout", "-b", "pr-step3-grandfathered", sha_t0)
    reg_g = json.loads(reg_path.read_text())
    reg_g["images"][VALID_DIGEST_B] = {
        "image_repo": "sensecraft-missionpack.seeed.cn/solution/fire-thin-app",
        "provenance_status": "grandfathered_pre_gate_unverified",
        "base_provenance": {
            "base_repo": "Seeed-Solution/retail-vision",
            "base_commit": None,
            "first_pinned_solutions_commit": VALID_COMMIT,
            "first_pinned_date": "2026-12-31",
            "build_record": "attempted new unverified entry",
        },
    }
    _write_json(reg_path, reg_g)
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "bad: new grandfathered entry")

    p3b = _run_ci("pull_request", sha_t0, work)
    assert p3b.returncode != 0
    assert "new grandfathered_pre_gate_unverified entries are forbidden" in p3b.stdout

    # --- Step 3c: Fabricated base_commit on grandfathered entry fails schema validation ---
    bad_reg_path = tmp_path / "bad_grandfathered.json"
    _write_json(
        bad_reg_path,
        {
            "schema_version": 1,
            "images": {
                VALID_DIGEST_B: {
                    "image_repo": "sensecraft-missionpack.seeed.cn/solution/x",
                    "provenance_status": "grandfathered_pre_gate_unverified",
                    "base_provenance": {
                        "base_repo": "Seeed-Solution/retail-vision",
                        "base_commit": VALID_COMMIT,  # forbidden on grandfathered!
                        "base_image_digest": VALID_BASE_IMG_DIGEST,  # forbidden on grandfathered!
                        "first_pinned_solutions_commit": VALID_COMMIT,
                        "first_pinned_date": "2026-10-08",
                        "build_record": "fabricated sha",
                    },
                }
            },
            "services": [],
        },
    )
    _, _, schema_errs = gate.load_compliant_registry(bad_reg_path)
    assert any("must set base_provenance.base_commit=null" in e for e in schema_errs)
    assert any("must set base_provenance.base_image_digest=null" in e for e in schema_errs)


# === Case 6 (M2): Frozen 72/141 snapshot + real copy-edit PR + live repo structural invariants + 53->51 migration ===

def test_case6_m2_frozen_snapshot_copy_edit_and_migration_decoupled_from_live_tree(tmp_path):
    # 6a) Frozen d663a157 72/141 snapshot on isolated copy with REAL copy edit to description.md
    frozen_base = tmp_path / "frozen_base"
    snap = _materialize_frozen_snapshot(frozen_base)
    frozen_cand = tmp_path / "frozen_cand"
    shutil.copytree(frozen_base, frozen_cand)
    (frozen_cand / "solutions" / "fire_smoke_detection" / "description.md").write_text(
        "# fire_smoke_detection\nUpdated copy text.\n", encoding="utf-8"
    )
    res_frozen = gate.run_gate(
        frozen_cand,
        mode="ratchet",
        base_dir=frozen_base / "scripts" / "ci",
        changed_files=["solutions/fire_smoke_detection/description.md"],
    )
    assert res_frozen.errors == [], res_frozen.errors
    exp = snap["expected"]
    assert res_frozen.total_configs == exp["configs"] == 72
    assert res_frozen.total_services == exp["services"] == 141
    assert res_frozen.auxiliary_count == exp["auxiliary"] == 79
    assert res_frozen.compliant_count == exp["compliant"] == 9
    assert res_frozen.compliant_verified_count == exp["compliant_verified"] == 0
    assert res_frozen.compliant_grandfathered_count == exp["compliant_grandfathered"] == 9
    assert res_frozen.legacy_count == exp["legacy"] == 53
    assert res_frozen.unclassified_count == 0

    # 6b) Simulate legitimate W1-3 migration (2 services: recamera_heatmap_grafana rk_deploy & jetson_deploy)
    #     Shrinking legacy 53 -> 51 and growing compliant_verified 0 -> 2 must PASS cleanly!
    mig_base = tmp_path / "mig_base"
    shutil.copytree(frozen_base, mig_base)
    # Pre-register verified images in base (after Step 1 registration PR merged)
    reg_b_path = mig_base / "scripts" / "ci" / "vision_base_compliant_registry.json"
    reg_b = json.loads(reg_b_path.read_text())
    reg_b["images"][VALID_DIGEST_B] = {
        "tag": "0.2.0",
        "image_repo": "sensecraft-missionpack.seeed.cn/solution/retail-vision-vb",
        "provenance_status": "verified",
        "base_provenance": {
            "base_repo": "Seeed-Solution/vision-base",
            "base_commit": VALID_COMMIT,
            "base_image_digest": VALID_BASE_IMG_DIGEST,
            "build_record": "W1-3 verified build",
        },
    }
    for dev_id in ("jetson_deploy", "rk_deploy"):
        reg_b["services"].append({
            "solution": "recamera_heatmap_grafana",
            "device_id": dev_id,
            "service": "retail-vision",
            "image_repo": "sensecraft-missionpack.seeed.cn/solution/retail-vision-vb",
            "pinned_digest": VALID_DIGEST_B,
            "allowed_env_vars": [],
            "status": "staged",
        })
    _write_json(reg_b_path, reg_b)

    mig_cand = tmp_path / "mig_cand"
    shutil.copytree(mig_base, mig_cand)
    # Update compose files to verified digest & remove host-python mounts
    for cf in ("docker/docker-compose.jetson.yml", "docker/docker-compose.rknn.yml"):
        (mig_cand / "solutions" / "recamera_heatmap_grafana" / cf).write_text(
            "services:\n"
            "  retail-vision:\n"
            f"    image: sensecraft-missionpack.seeed.cn/solution/retail-vision-vb:0.2.0@{VALID_DIGEST_B}\n",
            encoding="utf-8",
        )
    # Delete 2 legacy entries (53 -> 51) & flip staged -> active
    al_m_path = mig_cand / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
    al_m = json.loads(al_m_path.read_text())
    al_m["entries"] = [
        e for e in al_m["entries"]
        if not (e["solution"] == "recamera_heatmap_grafana" and e["device_id"] in ("jetson_deploy", "rk_deploy"))
    ]
    _write_json(al_m_path, al_m)
    reg_m_path = mig_cand / "scripts" / "ci" / "vision_base_compliant_registry.json"
    reg_m = json.loads(reg_m_path.read_text())
    for s in reg_m["services"]:
        if s["solution"] == "recamera_heatmap_grafana":
            s["status"] = "active"
    _write_json(reg_m_path, reg_m)

    res_mig = gate.run_gate(
        mig_cand,
        mode="ratchet",
        base_dir=mig_base / "scripts" / "ci",
        changed_files=[
            "solutions/recamera_heatmap_grafana/docker/docker-compose.jetson.yml",
            "solutions/recamera_heatmap_grafana/docker/docker-compose.rknn.yml",
            "scripts/ci/vision_base_legacy_allowlist.json",
            "scripts/ci/vision_base_compliant_registry.json",
        ],
    )
    assert res_mig.errors == [], res_mig.errors
    assert res_mig.legacy_count == 51
    assert res_mig.compliant_verified_count == 2
    assert res_mig.compliant_grandfathered_count == 9
    assert res_mig.compliant_count == 11

    # 6c) Live REPO_ROOT: assert ONLY structural invariants (never hardcoded 53!)
    res_live = gate.run_gate(REPO_ROOT, mode="self-check")
    assert res_live.errors == [], res_live.errors
    assert res_live.total_configs > 0 and res_live.total_services > 0
    assert res_live.unclassified_count == 0
    assert (
        res_live.auxiliary_count + res_live.compliant_count + res_live.legacy_count
        == res_live.total_services
    )
    assert (
        res_live.compliant_verified_count + res_live.compliant_grandfathered_count
        == res_live.compliant_count
    )


# === Case 7: External repo before/after rename, initial baseline, shrink, forbid restore ===

def test_case7_external_repo_lifecycle_rename_shrink_and_forbid_restore(tmp_path):
    app = tmp_path / "ext_app"
    (app / "vision_base" / "showcase").mkdir(parents=True)
    (app / "vision_base" / "__init__.py").write_text("", encoding="utf-8")
    (app / "vision_base" / "showcase" / "server.py").write_text("x = 1\n", encoding="utf-8")
    (app / "backends").mkdir()
    (app / "backends" / "sources.py").write_text(
        '"""doc VideoCapture"""\nimport cv2\ndef f(s):\n    return cv2.VideoCapture(s)\n',
        encoding="utf-8",
    )
    (app / "LICENSE").write_text("Apache License 2.0\n", encoding="utf-8")

    pre_errs = checker.check(app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert len(pre_errs) == 2
    assert any("vision_base/: collides with the vision-base package; depend on a pinned release" in e for e in pre_errs)
    assert any("backends/sources.py:4: own stream capture" in e for e in pre_errs)

    shutil.move(str(app / "vision_base" / "showcase"), str(app / "sensecraft_showcase"))
    shutil.rmtree(app / "vision_base")
    post_no_base = checker.check(app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision")
    assert post_no_base == ["backends/sources.py:4: own stream capture; use the base's frame source"]

    b1 = _write_json(
        tmp_path / "b1.json",
        {
            "schema_version": 1,
            "entries": [{"rule": "capture", "path": "backends/sources.py", "symbol": "VideoCapture", "max_count": 1}],
        },
    )
    assert checker.check(app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision", baseline=b1) == []

    (app / "backends" / "sources.py").write_text("# migrated to vision-base\n", encoding="utf-8")
    stale_errs = checker.check(
        app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision", baseline=b1, base_baseline=b1
    )
    assert any("stale entry" in e for e in stale_errs)

    b0 = _write_json(tmp_path / "b0.json", {"schema_version": 1, "entries": []})
    assert checker.check(
        app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision", baseline=b0, base_baseline=b1
    ) == []

    (app / "backends" / "sources.py").write_text("import cv2\ncap = cv2.VideoCapture(0)\n", encoding="utf-8")
    restore_errs = checker.check(
        app, scope="code-only", repo_id="Seeed-Solution/fire-smoke-vision", baseline=b1, base_baseline=b0
    )
    assert any("new entry" in e and "forbidden" in e for e in restore_errs)


# === Case 8: Protected workflow / pin / CODEOWNERS tamper checks ===

def test_case8_protected_workflow_and_pin_modification_requires_codeowners(tmp_path):
    base = _make_mini_solutions_repo(tmp_path / "base")
    cand = tmp_path / "cand"
    shutil.copytree(base, cand)

    assert gate.check_protected_surface_changes(base, cand, gate.PLATFORM_PROTECTED_PATHS) == []

    (cand / ".github" / "workflows" / "guard.yml").write_text("name: ci\n# bypassed\n", encoding="utf-8")
    errs = gate.check_protected_surface_changes(base, cand, gate.PLATFORM_PROTECTED_PATHS, codeowners_approved=False)
    assert any(".github/workflows/guard.yml" in e and "CODEOWNERS" in e for e in errs)
    assert gate.check_protected_surface_changes(
        base, cand, gate.PLATFORM_PROTECTED_PATHS, codeowners_approved=True
    ) == []

    ext_base = tmp_path / "ext_base"
    (ext_base / ".github" / "workflows").mkdir(parents=True)
    (ext_base / ".github" / "workflows" / "solution-gate.yml").write_text("name: gate\n", encoding="utf-8")
    (ext_base / ".github" / "solution-gate-pin.json").write_text('{"schema_version": 1}\n', encoding="utf-8")
    (ext_base / ".solution-gate-baseline.json").write_text('{"schema_version": 1, "entries": []}\n', encoding="utf-8")
    (ext_base / ".github" / "CODEOWNERS").write_text(
        "/.github/workflows/solution-gate.yml @suharvest\n"
        "/.github/CODEOWNERS @suharvest\n"
        "/.github/solution-gate-pin.json @suharvest\n"
        "/.solution-gate-baseline.json @suharvest\n",
        encoding="utf-8",
    )
    assert gate.check_codeowners_coverage(ext_base, gate.EXTERNAL_PROTECTED_PATHS) == []

    ext_cand = tmp_path / "ext_cand"
    shutil.copytree(ext_base, ext_cand)
    (ext_cand / ".github" / "solution-gate-pin.json").write_text('{"schema_version": 1, "tampered": true}\n', encoding="utf-8")
    errs_pin = gate.check_protected_surface_changes(
        ext_base, ext_cand, gate.EXTERNAL_PROTECTED_PATHS, codeowners_approved=False
    )
    assert any(".github/solution-gate-pin.json" in e for e in errs_pin)

    (ext_cand / ".github" / "CODEOWNERS").write_text("/.github/CODEOWNERS @suharvest\n", encoding="utf-8")
    cov_errs = gate.check_codeowners_coverage(ext_cand, gate.EXTERNAL_PROTECTED_PATHS)
    assert any(".github/solution-gate-pin.json" in e for e in cov_errs)
    assert any(".github/workflows/solution-gate.yml" in e for e in cov_errs)


# === Case 9: Mapping table & offline exception vs production entrypoint ===

def test_case9_mapping_table_and_offline_exception_vs_production_entrypoint(tmp_path):
    app = tmp_path / "app9"
    for d in ("backends", "tests", "tools", "ui"):
        (app / d).mkdir(parents=True)
    (app / "LICENSE").write_text("Apache License 2.0\n", encoding="utf-8")
    (app / "backends" / "rknn_common.py").write_text(
        '_TOKEN_TO_ATTR = {"0": ("NPU_CORE_0", 1), "0_1": ("NPU_CORE_0_1", 3)}\n'
        "def init_rknn(rknn, mask):\n    rknn.init_runtime(core_mask=mask)\n",
        encoding="utf-8",
    )
    (app / "tests" / "test_npu.py").write_text(
        "import cv2\ncv2.VideoCapture(0)\nrknn.init_runtime(core_mask=1)\n", encoding="utf-8"
    )
    (app / "tools" / "profile.py").write_text(
        "import cv2\ncv2.VideoCapture('a.mp4')\nrknn.init_runtime(core_mask=RKNNLite.NPU_CORE_0)\n",
        encoding="utf-8",
    )
    assert checker.check(app, scope="code-only", repo_id="Seeed-Solution/violence-vision") == []

    (app / "ui" / "server.py").write_text(
        "import cv2\ncap = cv2.VideoCapture(0)\nrknn.init_runtime(core_mask=1)\n",
        encoding="utf-8",
    )
    errs = checker.check(app, scope="code-only", repo_id="Seeed-Solution/violence-vision")
    assert any("ui/server.py:2:" in e and "own stream capture" in e for e in errs)
    assert any("ui/server.py:3:" in e and "NPU_CORE_0" in e for e in errs)


# === Case 10 (M3): Offline execution of ACTUAL scripts/ci/run_vision_base_gate_ci.sh ===

def test_case10_m3_offline_execution_of_actual_platform_ci_workflow_script(tmp_path):
    """Execute the real PR-B workflow shell entrypoint (run_vision_base_gate_ci.sh) offline against
    a local bare git repo covering pull_request, merge_group, push, all-zero SHA, missing base
    objects, fetch failure, and read-only temp dir trap cleanup."""
    bare = tmp_path / "origin.git"
    bare.mkdir()
    _git(bare, "init", "--bare", "-b", "main")

    work = tmp_path / "work"
    _make_mini_solutions_repo(work, real_scripts=True)
    _git(work, "init", "-b", "main")
    _git(work, "remote", "add", "origin", str(bare))
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "initial")
    _git(work, "push", "-u", "origin", "main")
    base_sha = _git(work, "rev-parse", "HEAD")

    # Add a benign copy commit on a PR branch
    _git(work, "checkout", "-b", "pr-copy")
    (work / "solutions" / "fire_demo" / "README.md").write_text("copy update\n", encoding="utf-8")
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "docs: copy update")

    runner_tmp = tmp_path / "runner_tmp"
    runner_tmp.mkdir()

    def _exec(event: str, sha: str) -> subprocess.CompletedProcess[str]:
        env = _clean_git_env()
        env.update({
            "EVENT_NAME": event,
            "PR_BASE_SHA": sha if event == "pull_request" else "",
            "MG_BASE_SHA": sha if event == "merge_group" else "",
            "PUSH_BEFORE_SHA": sha if event == "push" else "",
            "GITHUB_WORKSPACE": str(work),
            "RUNNER_TEMP": str(runner_tmp),
            "VB_GATE_PYTHON": sys.executable,
        })
        return subprocess.run(
            ["bash", str(GATE_CI_SH)],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )

    # 10a) pull_request, merge_group, push normal selection -> exit 0 & clean RUNNER_TEMP
    for ev in ("pull_request", "merge_group", "push"):
        proc = _exec(ev, base_sha)
        assert proc.returncode == 0, f"{ev} failed:\n{proc.stdout}\n{proc.stderr}"
        assert "OK" in proc.stdout
        assert list(runner_tmp.iterdir()) == [], f"temp dir leaked after {ev}"

    # 10b) All-zero SHA -> fail-closed
    proc_zero = _exec("push", "0" * 40)
    assert proc_zero.returncode != 0
    assert "all-zero BASE_SHA rejected" in proc_zero.stderr
    assert list(runner_tmp.iterdir()) == []

    # 10c) Fetch failure (non-existent commit SHA) -> fail-closed
    proc_fetch = _exec("pull_request", "f" * 40)
    assert proc_fetch.returncode != 0
    assert "git fetch of BASE_SHA" in proc_fetch.stderr
    assert list(runner_tmp.iterdir()) == []

    # 10d) Missing base policy object at BASE_SHA -> fail-closed & clean trap cleanup
    _git(work, "checkout", "-b", "broken-base", base_sha)
    (work / "scripts" / "ci" / "vision_base_legacy_allowlist.json").unlink()
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "broken base missing allowlist")
    _git(work, "push", "origin", "broken-base")
    broken_sha = _git(work, "rev-parse", "HEAD")
    _git(work, "checkout", "pr-copy")

    proc_missing = _exec("pull_request", broken_sha)
    assert proc_missing.returncode != 0
    assert "missing trusted base file" in proc_missing.stderr
    assert list(runner_tmp.iterdir()) == [], "temp dir leaked after missing base file failure"

    # 10e) Post-chmod-a-w gate failure: gate exits 1 AFTER chmod -R a-w "$TRUSTED_BASE",
    #      verifying EXIT trap restores u+w and deletes the read-only temp directory.
    _git(work, "checkout", "-b", "pr-rogue-svc", base_sha)
    (work / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml").write_text(
        "services:\n"
        "  fire-vision:\n"
        "    image: sensecraft-missionpack.seeed.cn/solution/fire-smoke-jetson:0.1.0\n"
        "  rogue-detector:\n"
        "    image: sensecraft-missionpack.seeed.cn/solution/unregistered:0.1.0\n",
        encoding="utf-8",
    )
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "bad: add rogue unclassified service")

    proc_post_chmod_fail = _exec("pull_request", base_sha)
    assert proc_post_chmod_fail.returncode != 0
    assert "unclassified service" in proc_post_chmod_fail.stdout
    assert list(runner_tmp.iterdir()) == [], "read-only temp dir leaked after post-chmod gate failure"


# === Case 11: legacy image_ref may be pinned or upgraded, nothing else ===

LEGACY_REPO = "sensecraft-missionpack.seeed.cn/solution/fire-smoke-rk"


def _ref(tag: str, digest: str | None = None, repo: str = LEGACY_REPO) -> str:
    return f"{repo}:{tag}" + (f"@{digest}" if digest else "")


def _run_legacy_change(
    tmp_path: Path,
    base_ref: str,
    cand_ref: str,
    *,
    solution_ref: str | None = None,
    entry_changes: dict | None = None,
    compose_extra: str = "",
) -> list[str]:
    """Ratchet fire_demo/rk3576_fire from base_ref to cand_ref, in both compose and allowlist."""

    def _set(root: Path, allowlist_ref: str, compose_ref: str, changes: dict, extra: str) -> None:
        al_path = root / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
        al = json.loads(al_path.read_text())
        al["entries"][0].update(image_ref=allowlist_ref, **changes)
        _write_json(al_path, al)
        (root / "solutions" / "fire_demo" / "assets" / "rk" / "docker-compose.yml").write_text(
            f"services:\n  fire-vision:\n    image: ${{FIRE_IMAGE:-{compose_ref}}}\n{extra}", encoding="utf-8"
        )

    base = _make_mini_solutions_repo(tmp_path / "base")
    cand = tmp_path / "cand"
    shutil.copytree(base, cand)
    _set(base, base_ref, base_ref, {}, "")
    _set(cand, cand_ref, solution_ref or cand_ref, entry_changes or {}, compose_extra)
    assert gate.run_gate(base, mode="ratchet", base_dir=base / "scripts" / "ci").errors == []
    return gate.run_gate(cand, mode="ratchet", base_dir=base / "scripts" / "ci").errors


@pytest.mark.parametrize(
    ("base_ref", "cand_ref"),
    [
        pytest.param(_ref("0.1.0"), _ref("0.1.0"), id="unchanged"),
        pytest.param(_ref("slim"), _ref("slim", VALID_DIGEST_A), id="pin-same-tag"),
        pytest.param(_ref("0.1.0-dev"), _ref("0.2.1", VALID_DIGEST_B), id="0.1.0-dev-to-0.2.1"),
        pytest.param(_ref("0.1.1-dev"), _ref("0.2.1", VALID_DIGEST_B), id="0.1.1-dev-to-0.2.1"),
        pytest.param(_ref("0.1.0", VALID_DIGEST_A), _ref("0.2.1", VALID_DIGEST_B), id="0.1.0-pinned-to-0.2.1"),
        pytest.param(_ref("0.1.0-dev"), _ref("0.1.0", VALID_DIGEST_B), id="dev-to-release"),
        pytest.param(_ref("0.1.0-dev"), _ref("0.1.0-rc1", VALID_DIGEST_B), id="dev-to-rc"),
        pytest.param(_ref("0.1.0-rc7"), _ref("0.1.0-rc10", VALID_DIGEST_B), id="rc-number-is-numeric"),
        pytest.param(_ref("0.9.0"), _ref("0.10.0", VALID_DIGEST_B), id="minor-is-numeric"),
    ],
)
def test_case11_legacy_image_ref_allowed_changes(tmp_path, base_ref, cand_ref):
    assert _run_legacy_change(tmp_path, base_ref, cand_ref) == []


@pytest.mark.parametrize(
    ("base_ref", "cand_ref", "expected"),
    [
        pytest.param(_ref("0.2.1"), _ref("0.1.0", VALID_DIGEST_B), "is not higher than", id="downgrade"),
        pytest.param(_ref("0.1.0"), _ref("0.1.0-dev", VALID_DIGEST_B), "is not higher than", id="release-to-dev"),
        pytest.param(_ref("0.1.0-rc1"), _ref("0.1.0-rc.1", VALID_DIGEST_B), "is not higher than", id="same-version"),
        pytest.param(
            _ref("0.1.0", VALID_DIGEST_A), _ref("0.1.0", VALID_DIGEST_B), "already pinned to", id="same-tag-new-digest"
        ),
        pytest.param(_ref("0.1.0", VALID_DIGEST_A), _ref("0.1.0"), "must be pinned", id="digest-dropped"),
        pytest.param(_ref("0.1.0", VALID_DIGEST_A), _ref("0.2.1"), "must be pinned", id="upgrade-without-digest"),
        pytest.param(_ref("0.1.0"), _ref("0.2.1", "sha256:abc"), "must be pinned", id="malformed-digest"),
        pytest.param(
            _ref("0.1.0"), f"{LEGACY_REPO}@{VALID_DIGEST_B}", "tag None is not a comparable version", id="tag-dropped"
        ),
        pytest.param(
            _ref("0.1.0"),
            _ref("0.2.1", VALID_DIGEST_B, LEGACY_REPO + "-v2"),
            "image repository must stay",
            id="other-repo",
        ),
        pytest.param(
            _ref("0.1.0"),
            _ref("0.2.1", VALID_DIGEST_B, LEGACY_REPO.replace("sensecraft-missionpack.seeed.cn", "docker.io")),
            "image repository must stay",
            id="other-registry",
        ),
        pytest.param(_ref("0.1.0"), _ref("latest", VALID_DIGEST_B), "'latest' is not a comparable", id="to-latest"),
        pytest.param(_ref("slim"), _ref("0.2.1", VALID_DIGEST_B), "can only keep its tag", id="from-non-version"),
        pytest.param(
            _ref("0.16.0-rk"), _ref("0.17.0-standard-arm64", VALID_DIGEST_B), "can only keep its tag", id="variant-suffix"
        ),
        pytest.param(_ref("0.1.0"), _ref("0.2", VALID_DIGEST_B), "'0.2' is not a comparable", id="two-part-version"),
        pytest.param(_ref("0.1.0"), _ref("0.02.1", VALID_DIGEST_B), "is not a comparable", id="leading-zero"),
    ],
)
def test_case11_legacy_image_ref_rejected_changes(tmp_path, base_ref, cand_ref, expected):
    errors = _run_legacy_change(tmp_path, base_ref, cand_ref)
    assert len(errors) == 1, errors
    assert "altered image_ref" in errors[0] and expected in errors[0]


def test_case11_upgrade_does_not_loosen_other_legacy_rules(tmp_path):
    old, new = _ref("0.1.0"), _ref("0.2.1", VALID_DIGEST_B)
    mount = "/usr/lib/python3.10/dist-packages/tensorrt:/host-python/tensorrt"
    compose_mount = f"    volumes:\n      - {mount}\n"

    # Compose and allowlist must move together, in either direction.
    for name, allowlist_ref, solution_ref in (("compose_only", old, new), ("allowlist_only", new, old)):
        errors = _run_legacy_change(tmp_path / name, old, allowlist_ref, solution_ref=solution_ref)
        assert len(errors) == 1 and "set both to the same reference" in errors[0], errors

    errors = _run_legacy_change(tmp_path / "compose", old, new, entry_changes={"compose_file": "assets/other.yml"})
    assert any("tampered compose_file" in e for e in errors)
    errors = _run_legacy_change(tmp_path / "reason", old, new, entry_changes={"category_reason": "other"})
    assert any("tampered category_reason" in e for e in errors)
    errors = _run_legacy_change(
        tmp_path / "mount_listed",
        old,
        new,
        entry_changes={"legacy_host_python_mounts": [mount]},
        compose_extra=compose_mount,
    )
    assert any("added forbidden host-python mounts" in e for e in errors)
    errors = _run_legacy_change(tmp_path / "mount_unlisted", old, new, compose_extra=compose_mount)
    assert any("newly added forbidden host-Python mount" in e for e in errors)


# --- vision-base is the only source for new bindings; retail-vision is read-only ---

OLD_REPO, NEW_REPO = "Seeed-Solution/retail-vision", "Seeed-Solution/vision-base"
IMAGE_REPO = "sensecraft-missionpack.seeed.cn/solution/fire-thin-app"
FIRE = {"solution": "fire_demo", "device_id": "jetson_fire", "service": "fire-vision"}


def _image(kind: str) -> dict:
    if kind == "old_grandfathered":
        return {"image_repo": IMAGE_REPO, "provenance_status": "grandfathered_pre_gate_unverified",
                "base_provenance": {"base_repo": OLD_REPO, "base_commit": None, "base_image_digest": None,
                                    "first_pinned_solutions_commit": VALID_COMMIT,
                                    "first_pinned_date": "2026-12-31", "build_record": "pre-gate"}}
    repo = {"old_verified": OLD_REPO, "new_verified": NEW_REPO}.get(kind, kind)
    return {"image_repo": IMAGE_REPO, "tag": "t", "provenance_status": "verified",
            "base_provenance": {"base_repo": repo, "base_commit": VALID_COMMIT,
                                "base_image_digest": VALID_BASE_IMG_DIGEST, "build_record": "record"}}


def _service(status: str) -> dict:
    return {**FIRE, "image_repo": IMAGE_REPO, "pinned_digest": VALID_DIGEST_B,
            "allowed_env_vars": [], "status": status}


def _ratchet(tmp_path: Path, base_edit, cand_edit, *, migrate: bool = False) -> list[str]:
    """Apply base_edit to the trusted registry and cand_edit on top of it; return gate errors."""
    root = _make_mini_solutions_repo(tmp_path / "repo", real_scripts=True)
    reg_path = root / "scripts" / "ci" / "vision_base_compliant_registry.json"
    reg = json.loads(reg_path.read_text())
    base_edit(reg)
    _write_json(reg_path, reg)
    trusted = tmp_path / "trusted"
    shutil.copytree(root / "scripts" / "ci", trusted)
    cand_edit(reg)
    _write_json(reg_path, reg)
    changed = ["scripts/ci/vision_base_compliant_registry.json"]
    if migrate:
        compose = root / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml"
        compose.write_text(f"services:\n  fire-vision:\n    image: {IMAGE_REPO}:t@{VALID_DIGEST_B}\n")
        al_path = root / "scripts" / "ci" / "vision_base_legacy_allowlist.json"
        al = json.loads(al_path.read_text())
        al["entries"] = [e for e in al["entries"] if e["device_id"] != "jetson_fire"]
        _write_json(al_path, al)
        changed += ["scripts/ci/vision_base_legacy_allowlist.json",
                    "solutions/fire_demo/assets/jetson/docker-compose.yml"]
    return gate.run_gate(root, mode="ratchet", base_dir=trusted, changed_files=changed).errors


def _add_image(kind):
    return lambda reg: reg["images"].update({VALID_DIGEST_B: _image(kind)})


def _add_service(status):
    return lambda reg: reg["services"].append(_service(status))


def _activate(reg):
    reg["services"][-1]["status"] = "active"


KINDS = [("old_verified", False), ("old_grandfathered", False), ("new_verified", True)]


@pytest.mark.parametrize("kind, allowed", KINDS)
def test_new_staged_service_on_existing_image(tmp_path, kind, allowed):
    errors = _ratchet(tmp_path, _add_image(kind), _add_service("staged"))
    assert (errors == []) is allowed, errors
    assert allowed or any("newly registered" in e or "new compliant service" in e for e in errors)


@pytest.mark.parametrize("kind, allowed", KINDS)
def test_activation_of_staged_service(tmp_path, kind, allowed):
    def base(reg):
        _add_image(kind)(reg)
        _add_service("staged")(reg)

    errors = _ratchet(tmp_path, base, _activate, migrate=True)
    assert (errors == []) is allowed, errors
    assert allowed or (len(errors) == 1 and "activating compliant service" in errors[0]), errors


@pytest.mark.parametrize("kind", [k for k, _ in KINDS])
def test_existing_active_service_stays_valid(tmp_path, kind):
    def base(reg):
        reg["images"][VALID_DIGEST_A] = {
            **_image(kind), "tag": "20261223-global", "image_repo": reg["images"][VALID_DIGEST_A]["image_repo"]}

    assert _ratchet(tmp_path, base, lambda reg: None) == []


@pytest.mark.parametrize("repo", [
    OLD_REPO, "seeed-solution/vision-base", "Seeed-Solution/vision-base ", "evil/vision-base",
    "https://github.com/Seeed-Solution/vision-base", "Seeed-Solution/vision-base.git", ""])
def test_new_image_requires_exact_canonical_repo(tmp_path, repo):
    assert _ratchet(tmp_path, lambda reg: None, _add_image(repo)) != []


@pytest.mark.parametrize("edit", [
    lambda s: s.update(note="x"),
    lambda s: s.update(provenance_status="verified"),
    lambda s: s.update(base_provenance={"base_repo": NEW_REPO}),
    lambda s: s.update(allowed_env_vars=[]),
    lambda s: s.pop("allowed_env_vars"),
    lambda s: s.update(image_repo="other/repo"),
    lambda s: s.update(pinned_digest=VALID_DIGEST_B),
    lambda s: s.update(status="staged"),
])
def test_existing_service_record_is_frozen(tmp_path, edit):
    errors = _ratchet(tmp_path, _add_image("new_verified"), lambda reg: edit(reg["services"][0]))
    assert errors != []


# --- forward-only digest upgrade of an active service ---

PARKING_REPO = "sensecraft-missionpack.seeed.cn/solution/nrd-parking-rk"
OLD_TAG, NEW_TAG = "w1-3-b7252074", "0.2.1-856f12c5"


def _run_active_upgrade(
    tmp_path: Path,
    old_tag: str | None = OLD_TAG,
    new_tag: str | None = NEW_TAG,
    *,
    kind: str = "new_verified",
    old_kind: str = "old_verified",
    new_repo: str = PARKING_REPO,
    registered: bool = True,
    compose_ref: str | None = None,
    edit=lambda reg: None,
    changed: tuple[str, ...] = ("solutions/parking_demo/assets/docker-compose.yml",),
) -> list[str]:
    """Move parking_demo from VALID_DIGEST_A to VALID_DIGEST_B in registry and compose."""
    root = _make_mini_solutions_repo(tmp_path / "repo")
    reg_path = root / "scripts" / "ci" / "vision_base_compliant_registry.json"
    compose = root / "solutions" / "parking_demo" / "assets" / "docker-compose.yml"

    def _set(reg: dict, ref: str) -> None:
        _write_json(reg_path, reg)
        compose.write_text(f"services:\n  parking:\n    image: ${{PARKING_IMAGE:-{ref}}}\n", encoding="utf-8")

    def _img(kind: str, repo: str, tag: str | None) -> dict:
        image = {**_image(kind), "image_repo": repo, "tag": tag}
        if tag is None:
            del image["tag"]
        return image

    reg = json.loads(reg_path.read_text())
    reg["images"][VALID_DIGEST_A] = _img(old_kind, PARKING_REPO, old_tag)
    new_image = {VALID_DIGEST_B: _img(kind, new_repo, new_tag)}
    if registered:
        reg["images"].update(new_image)
    _set(reg, _ref(old_tag or "t", VALID_DIGEST_A, PARKING_REPO))
    trusted = tmp_path / "trusted"
    shutil.copytree(root / "scripts" / "ci", trusted)
    assert gate.run_gate(root, mode="ratchet", base_dir=trusted, changed_files=[]).errors == []

    reg["images"].update(new_image)
    reg["services"][0].update(pinned_digest=VALID_DIGEST_B, image_repo=new_repo)
    edit(reg)
    _set(reg, compose_ref or _ref(new_tag or "t", VALID_DIGEST_B, new_repo))
    files = ["scripts/ci/vision_base_compliant_registry.json", *changed]
    return gate.run_gate(root, mode="ratchet", base_dir=trusted, changed_files=files).errors


@pytest.mark.parametrize(("old_tag", "new_tag", "old_kind"), [
    pytest.param(OLD_TAG, NEW_TAG, "old_verified", id="milestone-to-version"),
    pytest.param(OLD_TAG, "0.2.1", "old_verified", id="milestone-to-plain-version"),
    pytest.param("0.2.0-f01e0ba8", NEW_TAG, "old_verified", id="patch"),
    pytest.param("0.9.0-ffffffff", "0.10.0-00000000", "new_verified", id="numeric-not-lexical"),
    pytest.param("0.2.1-rc1", NEW_TAG, "new_verified", id="rc-to-release"),
    pytest.param("0.2.1-rc.2-ffffffff", "0.2.1-rc.10-00000000", "new_verified", id="rc-number"),
    pytest.param("0.1.0", "0.2.1", "old_grandfathered", id="from-grandfathered"),
])
def test_active_upgrade_allowed(tmp_path, old_tag, new_tag, old_kind):
    assert _run_active_upgrade(tmp_path, old_tag, new_tag, old_kind=old_kind) == []


@pytest.mark.parametrize(("old_tag", "new_tag", "expected"), [
    pytest.param("0.2.2-856f12c5", NEW_TAG, "is not higher than", id="downgrade"),
    pytest.param("0.2.1", "0.2.1-rc1", "is not higher than", id="release-to-rc"),
    pytest.param("0.2.1-00000000", "0.2.1-ffffffff", "is not higher than", id="same-version-other-commit"),
    pytest.param("0.2.1", NEW_TAG, "is not higher than", id="same-version-commit-added"),
    pytest.param(NEW_TAG, NEW_TAG, "already pinned to", id="same-tag-new-digest"),
    pytest.param(NEW_TAG, OLD_TAG, "is not higher than", id="version-to-milestone"),
    pytest.param(OLD_TAG, "w2-1-856f12c5", "is not higher than", id="milestone-to-milestone"),
    pytest.param(OLD_TAG, "latest", "is not a comparable version", id="to-latest"),
    pytest.param(OLD_TAG, "0.2.1-rk", "is not a comparable version", id="to-variant"),
    pytest.param(OLD_TAG, "0.2.1-856f12c", "is not a comparable version", id="short-commit"),
    pytest.param(OLD_TAG, "0.2.1-856f12c5\n", "requires a registered image tag", id="trailing-newline"),
    pytest.param(OLD_TAG, None, "requires a registered image tag", id="target-tag-unregistered"),
    pytest.param("20261223-global", NEW_TAG, "has no defined version order", id="from-date-tag"),
    pytest.param(None, NEW_TAG, "has no defined version order", id="from-unregistered-tag"),
])
def test_active_upgrade_rejects_version(tmp_path, old_tag, new_tag, expected):
    errors = _run_active_upgrade(
        tmp_path, old_tag, new_tag, compose_ref=_ref((new_tag or "t").strip(), VALID_DIGEST_B, PARKING_REPO))
    assert any("upgrading active compliant service" in e and expected in e for e in errors), errors


@pytest.mark.parametrize("kind", ["old_verified", "old_grandfathered"])
def test_active_upgrade_rejects_noncanonical_image(tmp_path, kind):
    errors = _run_active_upgrade(tmp_path, kind=kind)
    assert len(errors) == 1 and "historical entries are read-only" in errors[0], errors


def test_active_upgrade_rejects_other_repository(tmp_path):
    errors = _run_active_upgrade(tmp_path, new_repo=PARKING_REPO + "-v2")
    assert any("mutated existing compliant service binding" in e for e in errors), errors
    # Keeping image_repo while pointing at another repository's digest fails as well.
    errors = _run_active_upgrade(
        tmp_path / "hidden", new_repo=PARKING_REPO + "-v2",
        edit=lambda reg: reg["services"][0].update(image_repo=PARKING_REPO))
    assert any("does not match images[" in e for e in errors), errors


@pytest.mark.parametrize("changed", [(), ("solutions/parking_demo/assets/docker-compose.yml",)])
def test_active_upgrade_requires_image_registered_on_base(tmp_path, changed):
    errors = _run_active_upgrade(tmp_path, registered=False, changed=changed)
    assert any("already registered on the base commit" in e for e in errors), errors


@pytest.mark.parametrize(("compose_ref", "expected"), [
    pytest.param(_ref(NEW_TAG, None, PARKING_REPO), "does not match registered", id="digest-dropped"),
    pytest.param(_ref(OLD_TAG, VALID_DIGEST_A, PARKING_REPO), "does not match registered", id="compose-not-moved"),
    pytest.param(_ref(OLD_TAG, VALID_DIGEST_B, PARKING_REPO), "does not match registered tag", id="compose-old-tag"),
    pytest.param(f"{PARKING_REPO}@{VALID_DIGEST_B}", "does not match registered tag", id="compose-tag-dropped"),
])
def test_active_upgrade_requires_matching_pinned_compose(tmp_path, compose_ref, expected):
    errors = _run_active_upgrade(tmp_path, compose_ref=compose_ref)
    assert len(errors) == 1 and expected in errors[0], errors


@pytest.mark.parametrize(("edit", "expected"), [
    pytest.param(lambda reg: reg["services"][0].update(allowed_env_vars=["PARKING_IMAGE", "X"]),
                 "mutated existing compliant service binding", id="env-added"),
    pytest.param(lambda reg: reg["services"][0].update(allowed_env_vars=[]),
                 "mutated existing compliant service binding", id="env-removed"),
    pytest.param(lambda reg: reg["services"][0].pop("allowed_env_vars"),
                 "mutated existing compliant service binding", id="env-key-dropped"),
    pytest.param(lambda reg: reg["services"][0].update(status="staged"),
                 "mutated existing compliant service binding", id="status-to-staged"),
    pytest.param(lambda reg: reg["services"][0].update(pinned_digest="0.2.1"),
                 "pinned_digest must be sha256", id="digest-not-pinned"),
    pytest.param(lambda reg: reg["images"].pop(VALID_DIGEST_A), "removed existing compliant image", id="old-removed"),
    pytest.param(lambda reg: reg["images"][VALID_DIGEST_A].update(tag="0.0.1"),
                 "mutated existing compliant image", id="old-image-edited"),
    pytest.param(lambda reg: reg["images"][VALID_DIGEST_B].update(tag="9.9.9"),
                 "mutated existing compliant image", id="new-image-edited"),
])
def test_active_upgrade_does_not_loosen_other_rules(tmp_path, edit, expected):
    errors = _run_active_upgrade(tmp_path, edit=edit)
    assert any(expected in e for e in errors), errors


def test_same_digest_retag_and_staged_digest_change_are_rejected(tmp_path):
    def keep_digest(reg):
        reg["services"][0]["pinned_digest"] = VALID_DIGEST_A

    # No upgrade happens: the digest stays and only the compose tag moves.
    errors = _run_active_upgrade(
        tmp_path / "retag", edit=keep_digest, compose_ref=_ref(NEW_TAG, VALID_DIGEST_A, PARKING_REPO))
    assert len(errors) == 1 and "does not match registered tag" in errors[0], errors

    def base(reg):
        reg["images"][VALID_DIGEST_A] = {**_image("new_verified"), "image_repo": PARKING_REPO}
        reg["images"][VALID_DIGEST_B] = {**_image("new_verified"), "image_repo": PARKING_REPO, "tag": "0.2.1"}
        reg["services"].append({**_service("staged"), "image_repo": PARKING_REPO, "pinned_digest": VALID_DIGEST_A})

    for status in ("staged", "active"):
        errors = _ratchet(tmp_path / status, base, lambda reg: reg["services"][-1].update(
            pinned_digest=VALID_DIGEST_B, status=status))
        assert any("mutated existing compliant service binding" in e for e in errors), errors


# --- every new binding needs a registered tag ---

MISSING = object()
BAD_TAGS = [
    pytest.param(tag, id=name) for name, tag in {
        "missing": MISSING, "null": None, "empty": "", "blank": "  ", "number": 1, "list": ["0.2.1"],
        "inner-space": "0.2 .1", "newline": "0.2.1\n", "slash": "a/b", "colon": "a:b", "at-digest": "t@sha256",
        "leading-dot": ".1", "leading-dash": "-1", "non-ascii": "版本1", "too-long": "a" * 129,
    }.items()
]


def _set_tag(tag):
    def edit(reg):
        reg["images"][VALID_DIGEST_B]["tag"] = tag
        if tag is MISSING:
            del reg["images"][VALID_DIGEST_B]["tag"]
    return edit


def _edits(*edits):
    return lambda reg: [edit(reg) for edit in edits]


@pytest.mark.parametrize("tag", BAD_TAGS)
def test_new_bindings_require_registered_tag(tmp_path, tag):
    untagged = _edits(_add_image("new_verified"), _set_tag(tag))
    staged = _edits(untagged, _add_service("staged"))
    for name, base, cand, migrate, what in (
        ("image", lambda reg: None, untagged, False, "new compliant image"),
        ("service", untagged, _add_service("staged"), False, "new compliant service"),
        ("activate", staged, _activate, True, "activating compliant service"),
    ):
        errors = _ratchet(tmp_path / name, base, cand, migrate=migrate)
        assert any(what in e and "requires a registered image tag" in e for e in errors), (name, errors)


@pytest.mark.parametrize("tag", ["latest", "20261223-global", "_x", "a" * 128])
def test_valid_but_unordered_tag_can_be_registered(tmp_path, tag):
    assert _ratchet(tmp_path, lambda reg: None, _edits(_add_image("new_verified"), _set_tag(tag))) == []


@pytest.mark.parametrize("tag", [MISSING, None])
def test_existing_active_service_without_tag_stays_readable(tmp_path, tag):
    def base(reg):
        reg["images"][VALID_DIGEST_A].pop("tag", None)
        if tag is None:
            reg["images"][VALID_DIGEST_A]["tag"] = None

    assert _ratchet(tmp_path, base, lambda reg: None) == []


def test_register_activate_then_retag_same_digest_is_rejected(tmp_path):
    root = _make_mini_solutions_repo(tmp_path / "repo")
    ci = root / "scripts" / "ci"
    reg_path, al_path = ci / "vision_base_compliant_registry.json", ci / "vision_base_legacy_allowlist.json"
    compose = root / "solutions" / "fire_demo" / "assets" / "jetson" / "docker-compose.yml"

    def _step(name: str, change, *changed: str) -> list[str]:
        trusted = tmp_path / name
        shutil.copytree(ci, trusted)
        change()
        return gate.run_gate(root, mode="ratchet", base_dir=trusted, changed_files=list(changed)).errors

    def _edit_registry(*edits):
        reg = json.loads(reg_path.read_text())
        _edits(*edits)(reg)
        _write_json(reg_path, reg)

    def _set_compose(tag: str):
        compose.write_text(f"services:\n  fire-vision:\n    image: {IMAGE_REPO}:{tag}@{VALID_DIGEST_B}\n")

    def _migrate():
        _edit_registry(_activate)
        al = json.loads(al_path.read_text())
        al["entries"] = [e for e in al["entries"] if e["device_id"] != "jetson_fire"]
        _write_json(al_path, al)
        _set_compose("t")

    registry, compose_rel = reg_path.relative_to(root).as_posix(), compose.relative_to(root).as_posix()
    assert _step("register", lambda: _edit_registry(_add_image("new_verified"), _add_service("staged")), registry) == []
    assert _step("activate", _migrate, registry, al_path.relative_to(root).as_posix(), compose_rel) == []
    errors = _step("retag", lambda: _set_compose("9.9.9"), compose_rel)
    assert len(errors) == 1 and "image tag '9.9.9' does not match registered tag 't'" in errors[0], errors
