"""Runtime wiring around the unchanged station release."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

sys.path.insert(0, "/trial")
import candidate_live
import torch
import torchvision

OPENER = build_opener(ProxyHandler({}))
BANNER = """<p id="deployment-status" role="status" style="margin:.3em 1em"></p>
<script>
const deploymentLabels={
camera_missing:'请先在 Jetson 本机设置页配置相机（18850）。 / Configure the camera.',
camera_offline:'相机未出帧，检测暂停。 / Waiting for camera.',
awaiting_calibration:'请采集空台标定。 / Capture the empty bench.',
operational:''};
async function deploymentState(){
const banner=document.getElementById('deployment-status');
try{
 const state=await (await fetch('/station-status',{cache:'no-store'})).json();
 banner.textContent=deploymentLabels[state.state];
 banner.hidden=state.ready;
}catch{banner.hidden=false;banner.textContent='工位连接中断。 / Station unreachable.';}
}
deploymentState();setInterval(deploymentState,1000);
</script>""".encode()


def read_station_state():
    try:
        with OPENER.open("http://127.0.0.1:18769/station-state", timeout=.25) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {"state": "camera_offline", "ready": False, "camera_online": False, "calibrated": False}


class StationHandler(candidate_live.Handler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self.json_response(200, {"status": "healthy", "models": "tensorrt-fp32"})
        if path == "/station-status":
            return self.json_response(200, read_station_state())
        if path == "/":
            raw = Path("/trial/inspection.html").read_bytes().replace(b"<body><main>", b"<body><main>" + BANNER, 1)
            return self.image_response("text/html; charset=utf-8", raw, {})
        if path in ("/compare", "/inspection-replay", "/turn-review"):
            return self.send_error(404)
        return super().do_GET()

    def do_POST(self):
        if urlsplit(self.path).path == "/api/inspection" and not read_station_state()["ready"]:
            return self.json_response(409, {"error": "需要实时相机与空台标定。"})
        return super().do_POST()

    def inspection_summary(self, timing):
        summary = super().inspection_summary(timing)
        if not read_station_state()["ready"]:
            workflow = summary["workflow"]
            workflow["analysis_stalled"] = True
            workflow["recording_paused"] = True
            if workflow["phase"] == "passed":
                workflow["phase"] = "inspecting"
        return summary


def verify_models():
    # BinaryTrial's historical compatibility path accepts an ONNX-only model.
    # The SenseCraft image pins both TensorRT artifacts and requires CUDA NMS.
    root = Path("/trial/binary-candidate")
    spec = json.loads((root / "classifier-trt.json").read_text())
    classifier = (root / "classifier.engine").read_bytes()
    if sha256(classifier).hexdigest() != spec["engine"]:
        raise ValueError("The FP32 classifier does not match its release metadata")
    box = torch.tensor([[0., 0., 1., 1.]], device="cuda")
    if torchvision.ops.nms(box, torch.ones(1, device="cuda"), .5).tolist() != [0]:
        raise RuntimeError("CUDA TorchVision NMS is unavailable")


def main():
    verify_models()
    server_type = candidate_live.ThreadingHTTPServer
    candidate_live.ThreadingHTTPServer = lambda address, _handler: server_type(("0.0.0.0", address[1]), StationHandler)
    candidate_live.main()


if __name__ == "__main__":
    main()
