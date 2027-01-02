# Contributing

Thanks for contributing SenseCraft solutions and tooling improvements!

## What lives here

- `solutions/` — solution content (YAML config, bilingual Markdown guides, assets).
- `spec/` — the machine-readable contract (JSON Schema + `CONTRACT.md`) the
  SenseCraft engine validates solutions against. **Generated; do not hand-edit.**
- `packages/` — `sensecraft-solution-spec` (guide parser) and `solutionctl`
  (offline validator + thin client).
- `skills/` — authoring playbooks.

## Authoring / validating a solution

```bash
uv sync --all-packages
# Single CI validation entrypoint (linters, product families, unit tests, solutionctl validate):
uv run python scripts/check.py --scope full
# Quick pre-commit lint/contract pass:
uv run python scripts/check.py --scope fast
# Dead URL check across solutions (or validate a single solution while iterating):
uv run python scripts/check.py --check solutionctl-network
uv run --package sensecraft-solutionctl solutionctl validate solutions/<your_solution> --spec-dir spec --check-urls
# Open/closed boundary & single-source skills symlink guard:
sh scripts/public-repo-guard.sh
```

The `Publish Content to CDN` workflow also runs
`solution-cli validate --require-full solutions/<id>` on every solution. That
runs `sensecraft-engine package validate` (the package rules the App ships),
downloading the signed stable engine when none is installed, and fails if no
engine with that command can be obtained. To run the same check locally:
`npm install -g @seeed-studio/solution-cli`, then
`solution-cli validate --require-full solutions/<your_solution>`.

Read `spec/CONTRACT.md` for the field rules, `docker_deploy` view-derivation,
path resolution, and `guide.md` Step/Target syntax. Start from
`skills/solution-copywriting` and the `prepare-*` skills. For product hardware,
read [`docs/product-family-contract.md`](docs/product-family-contract.md) and
select the family/capability requirement from the offline
[`spec/product-family-manifest.json`](spec/product-family-manifest.json). Do not
author a concrete SKU, product image, or purchase URL in Solution YAML; for a
product-backed entry, `purchase` may contain only `require`.

## Pull requests

1. Keep one solution (or one focused change) per PR.
2. `uv run python scripts/check.py --scope full` and `sh scripts/public-repo-guard.sh` must pass (plus `uv run pytest tests/test_solution_format.py` when editing solution structure).
3. Use public container images. Demo credentials in compose files are **demo
   defaults** — never put real secrets in a solution.

## How your PR is checked and merged

CI runs automatically on every PR. **`guard` and `validate` (`.github/workflows/guard.yml`) must be green to
merge** (enforced by branch protection); `docker-smoke` (`.github/workflows/smoke.yml`) runs on solution changes
and should be green too:

| Check | What it gates |
|-------|---------------|
| `guard` | `sh scripts/public-repo-guard.sh` — open/closed boundary (no engine internals leak into this repo) and single-source `skills/` symlink integrity. |
| `validate` | `uv run python scripts/check.py --scope full` + `uv run python scripts/check.py --check solutionctl-network` (+ `tests/test_publish_solutions.py`) — all content/wording/product-name/asset/GIF/compose-naming linters, product-family constraints, unit tests, and `solutionctl validate --check-urls` on every solution. |
| `docker-smoke` | For presets that opt in with `docker.ci_smoke: true`, brings the compose stack up on a CI runner and checks each declared service's health endpoint — proves the solution **can deploy**. |

**What CI does NOT check** (and the maintainer reviews by hand):
- **Demo videos** — CI has no `ffmpeg`, so `demo-video-test` is skipped but still
  shows `[PASS]`, and the videos are on the CDN, not in git. Before merging, run
  `uv run python scripts/check.py --scope full` locally with `ffmpeg` installed.
  Check each video with `qa_video.sh` before upload and again after downloading it
  from the CDN ([commands](skills/author-solution/references/verification-and-demo-video.md#45-check-before-publishing)).
- **Rendering** — that your solution looks right in the app (no broken images,
  no leaked `{#...}` markers). Run `solutionctl validate` + preview via the
  desktop app's import feature; the maintainer also runs an internal
  render-health check before merge.
- **Output correctness** — whether the deployed thing actually *works right*
  (model accuracy, voice quality). This is never auto-verified; mark a preset
  `verified: [hardware]` only after a real on-device run.

After merge, the maintainer pulls the change into the engine and ships it to
installed apps over the air — no app reinstall needed.

## Developer Certificate of Origin (DCO)

By contributing, you certify the [DCO](https://developercertificate.org/). Sign
off every commit:

```bash
git commit -s -m "your message"
```

This adds a `Signed-off-by: Your Name <you@example.com>` trailer.

## License

Contributions are licensed under **Apache-2.0** (see `LICENSE`).
