"""Local operator setup for the camera and empty-bench reference."""

import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np

SETUP_PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SO-ARM 工位设置</title>
<style>
body{margin:32px auto;padding:0 20px;max-width:720px;font:16px/1.5 system-ui}
input,button{font:inherit;padding:.5em} input{width:min(100%,440px);box-sizing:border-box}
form{margin:1rem 0} #preview{max-width:100%;height:auto}
</style>
<h1>SO-ARM 工位设置</h1>
<p id="status" role="status"></p>
<form id="camera"><label for="url">相机 RTSP 地址</label><br>
<input id="url" type="password" required autocomplete="off" placeholder="rtsp://…">
<button>保存 / Save</button></form>
<p>移开机械臂和工具，检查预览中只有空台，再采集标定。</p>
<img id="preview" alt="当前相机预览" hidden>
<p><button id="calibrate">采集空台 / Capture empty bench</button></p>
<p id="result" role="status"></p>
<script>
const labels={camera_missing:'请配置相机 / Camera not configured',
 camera_offline:'等待相机画面 / Waiting for camera',
 awaiting_calibration:'需要空台标定 / Capture the empty bench',
 operational:'工位可以检测 / Ready'};
const output=document.querySelector('#result');
async function refresh(){
 const response=await fetch('/state',{cache:'no-store'});
 const state=await response.json();
 document.querySelector('#status').textContent=labels[state.state];
 const preview=document.querySelector('#preview');
 preview.hidden=!state.camera_online;
 if(state.camera_online) preview.src='/preview.jpg?next='+Date.now();
 document.querySelector('#calibrate').disabled=!state.camera_online;
}
async function submit(path, body){
 const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
 body:JSON.stringify(body)});
 output.textContent=(await response.json()).message;
 await refresh();
}
document.querySelector('#camera').onsubmit=e=>{
 e.preventDefault();
 const field=document.querySelector('#url'), url=field.value;
 field.value='';
 submit('/camera',{url}).catch(()=>{output.textContent='连接中断，请重试。'});
};
document.querySelector('#calibrate').onclick=()=>{
 submit('/calibrate',{}).catch(()=>{output.textContent='连接中断，请重试。'});
};
refresh().catch(()=>{});
setInterval(()=>refresh().catch(()=>{}),1500);
</script></html>"""


def atomic_write(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def rtsp_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(ch.isspace() for ch in value):
        raise ValueError("请输入有效的 RTSP 地址。")
    try:
        parsed = urlsplit(value)
        if parsed.scheme in ("rtsp", "rtsps") and parsed.hostname and parsed.port != 0:
            return value
    except ValueError:
        pass
    raise ValueError("请输入有效的 RTSP 地址。")


class StationSetup:
    def __init__(self, camera, config_dir, inspection_dir):
        self.lock = threading.RLock()
        self.camera = camera
        self.camera_file = Path(config_dir, "camera.json")
        self.reference_file = Path(inspection_dir, "field-empty-station.png")
        self.revision = 0
        try:
            camera.configure(rtsp_url(json.loads(self.camera_file.read_text())["url"]))
        except (OSError, ValueError, TypeError, KeyError):
            pass
        image = cv2.imread(str(self.reference_file)) if self.reference_file.is_file() else None
        self.calibrated = image is not None and image.shape == (256, 144, 3)

    def status(self):
        with self.lock:
            frame = self.camera.fresh()
            if not self.camera.url:
                state = "camera_missing"
            elif frame is None:
                state = "camera_offline"
            elif not self.calibrated:
                state = "awaiting_calibration"
            else:
                state = "operational"
            return dict(state=state, ready=state == "operational",
                        camera_online=frame is not None, calibrated=self.calibrated)

    def inspection_frame(self):
        with self.lock:
            return self.camera.fresh() if self.calibrated else None

    def set_source(self, url):
        url = rtsp_url(url)
        with self.lock:
            if url == self.camera.url:
                return
            self.reference_file.unlink(missing_ok=True)
            self.calibrated = False
            atomic_write(self.camera_file, json.dumps({"url": url}).encode())
            self.camera.configure(url)
            self.revision += 1

    def calibrate(self):
        with self.lock:
            frame = self.camera.fresh()
            if frame is None:
                raise ValueError("相机没有新帧，暂时无法标定。")
            image = cv2.imdecode(np.frombuffer(frame.preview, np.uint8), cv2.IMREAD_REDUCED_COLOR_2)
            thumb = cv2.resize(image, (144, 256), interpolation=cv2.INTER_AREA)
            ok, png = cv2.imencode(".png", thumb)
            if not ok:
                raise ValueError("空台图编码失败。")
            atomic_write(self.reference_file, png.tobytes())
            self.calibrated = True
            self.revision += 1


class SetupHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def allowed(self):
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        try:
            return (urlsplit("//" + host).hostname in ("127.0.0.1", "localhost", "::1")
                    and (origin is None or origin == f"http://{host}"))
        except ValueError:
            return False

    def reply(self, code, body, mime="application/json"):
        if isinstance(body, dict):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        state = self.server.state
        path = urlsplit(self.path).path
        if path == "/":
            return self.reply(200, SETUP_PAGE.encode(), "text/html; charset=utf-8")
        if path == "/state":
            return self.reply(200, state.status())
        if path == "/preview.jpg":
            frame = state.camera.fresh()
            if frame is not None:
                return self.reply(200, frame.preview, "image/jpeg")
            return self.send_error(503)
        return self.send_error(404)

    def do_POST(self):
        if not self.allowed():
            return self.send_error(403)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                return self.send_error(400)
            payload = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            return self.send_error(400)
        if not isinstance(payload, dict):
            return self.send_error(400)
        try:
            path = urlsplit(self.path).path
            if path == "/camera":
                self.server.state.set_source(payload.get("url"))
                return self.reply(200, {"message": "相机配置已保存。"})
            if path == "/calibrate":
                self.server.state.calibrate()
                return self.reply(200, {"message": "空台标定已保存。"})
            return self.send_error(404)
        except ValueError as error:
            return self.reply(400, {"message": str(error)})
        except OSError:
            return self.reply(503, {"message": "无法保存工位设置。"})


def listen_setup(state, port):
    server = ThreadingHTTPServer(("0.0.0.0", port), SetupHandler)
    server.state = state
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
