"""qa_video.sh against generated clips: one good video and one per fault."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "qa_video.sh"
pytestmark = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed"
)


def make(path, filters="null", source="testsrc2=s=320x180:r=30:d=4", pix="yuv420p"):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", source, "-vf", filters,
         "-c:v", "libx264", "-pix_fmt", pix, str(path)],
        check=True,
    )
    return path


def qa(video, *args):
    sheet = video.with_suffix(".jpg")
    run = subprocess.run(
        ["bash", str(SCRIPT), str(video), "--sheet", str(sheet), *args], capture_output=True, text=True
    )
    return run.returncode, run.stdout + run.stderr, sheet


STALL = "loop=loop=45:size=1:start=45,setpts=N/30/TB"  # one picture held from 1.5 s for 1.5 s


def test_good_video_passes_and_writes_a_sheet(tmp_path):
    code, out, sheet = qa(make(tmp_path / "good.mp4"), "--content-fps", "30")
    assert code == 0, out
    assert sheet.stat().st_size > 0


def test_stall_is_reported_with_its_time(tmp_path):
    code, out, _ = qa(make(tmp_path / "stall.mp4", STALL), "--content-fps", "30")
    assert code == 1
    start, end = re.search(r"([\d.]+)-([\d.]+) s \(", out).groups()
    assert float(start) == pytest.approx(1.5, abs=0.1)
    assert float(end) == pytest.approx(3.0, abs=0.1)


def test_declared_still_range_is_accepted(tmp_path):
    video = make(tmp_path / "stall.mp4", STALL)
    assert qa(video, "--content-fps", "30", "--static-ok", "1.4-3.1")[0] == 0
    assert qa(video, "--content-fps", "30", "--static-ok", "0-1")[0] == 1


def test_stall_that_lasts_to_the_end_is_reported(tmp_path):
    video = make(tmp_path / "end.mp4", "tpad=stop_mode=clone:stop_duration=2")
    code, out, _ = qa(video, "--content-fps", "30")
    assert code == 1
    assert "stalls" in out


def test_limit_follows_the_rate_of_the_solution(tmp_path):
    video = make(tmp_path / "slow.mp4", "fps=5,fps=30")
    assert qa(video, "--content-fps", "5")[0] == 0
    code, out, _ = qa(video, "--content-fps", "15")
    assert code == 1
    assert "well below 15" in out


def test_black_gap_and_pixel_format(tmp_path):
    video = make(
        tmp_path / "black.mp4", "drawbox=enable='between(t,1,2)':color=black:t=fill", pix="yuv444p"
    )
    code, out, _ = qa(video, "--no-live-picture")
    assert code == 1
    assert "black picture at 1" in out
    assert "yuv444p" in out


def test_truncated_file_fails(tmp_path):
    video = make(tmp_path / "cut.mp4", "noise=alls=40:allf=t")
    fast = tmp_path / "fast.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-c", "copy", "-movflags", "+faststart", str(fast)], check=True)
    data = fast.read_bytes()
    fast.write_bytes(data[: len(data) * 7 // 10])
    code, out, _ = qa(fast, "--content-fps", "30")
    assert code == 1
    assert "damaged or incomplete" in out


def test_missing_audio_and_wrong_usage(tmp_path):
    video = make(tmp_path / "good.mp4")
    assert "no audio track" in qa(video, "--no-live-picture", "--require-audio")[1]
    assert qa(video)[0] == 2
    assert qa(video, "--content-fps", "0")[0] == 2
    assert qa(video, "--no-live-picture", "--content-fps", "5")[0] == 2


def test_audio_level(tmp_path):
    video = make(tmp_path / "good.mp4")
    for name, source, code in (("tone", "sine=f=440:d=4", 0), ("mute", "anullsrc=d=4", 1)):
        out = tmp_path / f"{name}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "lavfi", "-i", source, "-c:v", "copy", "-c:a", "aac", "-shortest", str(out)], check=True)
        assert qa(out, "--no-live-picture", "--require-audio")[0] == code
