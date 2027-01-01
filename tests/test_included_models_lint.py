"""Unit tests for the included_models check."""

import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))

import lint_included_models as lint  # noqa: E402

ENTRY = """
    - name: Detector
      commercial_use: validation_only
      note: Retrain before commercial use.
      note_i18n: {zh: 商用前需重新训练。}
      presets: [box]
      files: ["det*.onnx"]
"""


def make(tmp_path: Path, models: str, device: str = "url: https://cdn.example/det_v1.onnx\n") -> Path:
    sol = tmp_path / "solutions" / "demo"
    (sol / "devices" / "apps").mkdir(parents=True)
    (sol / "devices" / "apps" / "a.yaml").write_text(device, encoding="utf-8")
    (sol / "solution.yaml").write_text(
        f"id: demo\nintro:\n  presets:\n    - id: box\n{models}", encoding="utf-8"
    )
    return sol


def test_missing_field_fails(tmp_path):
    assert "missing" in lint.check_solution(make(tmp_path, ""))[0]
    assert lint.main(tmp_path) == 1


def test_model_without_an_entry_fails(tmp_path):
    errors = lint.check_solution(make(tmp_path, "  included_models: []\n"))
    assert errors == [
        "devices/apps/a.yaml: model file 'det_v1.onnx' is not covered by intro.included_models"
    ]


def test_complete_entry_passes(tmp_path):
    assert lint.check_solution(make(tmp_path, f"  included_models:{ENTRY}")) == []
    assert lint.main(tmp_path) == 0


def test_solution_without_models_passes(tmp_path):
    assert lint.check_solution(make(tmp_path, "  included_models: []\n", "port: 80\n")) == []


def test_incomplete_entries_fail(tmp_path):
    models = textwrap.indent(
        textwrap.dedent(
            """
            included_models:
              - name: A
                commercial_use: "yes"
                note: x
                files: ["det*"]
              - name: B
                commercial_use: allowed
                note: x
                note_i18n: {zh: 甲}
                presets: [nope]
            """
        ),
        "  ",
    )
    text = "\n".join(lint.check_solution(make(tmp_path, models)))
    assert "A: commercial_use must be one of" in text
    assert "A: note and note_i18n.zh are required" in text
    assert "B: commercial_use 'allowed' needs a source URL" in text
    assert "B: preset 'nope' does not exist" in text


def test_only_complete_model_file_names_count(tmp_path):
    device = (
        "# old: gone.onnx\n"
        "a: docker-compose.rknn.yml\n"
        "b: /models/$NAME.onnx and ${NAME}.fp16.rknn and *.hef\n"
        "c: /opt/models/real-1.0.rk3588.rknn, then quit.\n"
    )
    sol = make(tmp_path, "  included_models: []\n", device)
    assert list(lint.model_files(sol)) == ["real-1.0.rk3588.rknn"]
