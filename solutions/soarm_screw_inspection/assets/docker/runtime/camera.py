"""Single RTSP decoder for the frozen station's raw and preview protocols."""

import json
import os
import struct
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

# OpenCV's FFmpeg backend can print camera URLs on decoder failures.
os.environ["OPENCV_FFMPEG_DEBUG"] = "0"
os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "-8"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
import cv2

RAW = struct.Struct("!QHH")
PREVIEW = struct.Struct("!QI")
NATIVE_SIZE = (1440, 2560)
PREVIEW_SIZE = (720, 1280)
FRESH_SECONDS = 1.25


@dataclass(frozen=True)
class Exposure:
    seq: int
    timestamp: float
    native: object
    preview: bytes


class Camera:
    def __init__(self):
        self.condition = threading.Condition()
        self.url = None
        self.generation = 0
        self.latest = None
        self.sequence = 0
        self.stop = threading.Event()

    def configure(self, url):
        with self.condition:
            if url == self.url:
                return False
            self.url = url
            self.latest = None
            self.generation += 1
            self.condition.notify_all()
            return True

    def fresh(self):
        with self.condition:
            frame = self.latest
            return frame if frame and time.monotonic() - frame.timestamp < FRESH_SECONDS else None

    def run(self):
        while not self.stop.is_set():
            with self.condition:
                url, generation = self.url, self.generation
            if not url:
                self.stop.wait(.25)
                continue
            capture = cv2.VideoCapture()
            try:
                opened = capture.open(url, cv2.CAP_FFMPEG, [
                    cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000,
                    cv2.CAP_PROP_READ_TIMEOUT_MSEC, 2000,
                ])
                while opened and not self.stop.is_set():
                    with self.condition:
                        if generation != self.generation:
                            break
                    ok, native = capture.read()
                    if not ok:
                        break
                    if native.shape == (1440, 2560, 3):
                        native = cv2.rotate(native, cv2.ROTATE_90_COUNTERCLOCKWISE)
                    if native.shape != (2560, 1440, 3):
                        break
                    preview = cv2.resize(native, PREVIEW_SIZE, interpolation=cv2.INTER_AREA)
                    ok, jpeg = cv2.imencode(".jpg", preview, [cv2.IMWRITE_JPEG_QUALITY, 89])
                    if ok:
                        with self.condition:
                            if generation != self.generation:
                                break
                            self.sequence += 1
                            self.latest = Exposure(self.sequence, time.monotonic(), native, jpeg.tobytes())
                            self.condition.notify_all()
            except cv2.error:
                # The source can reconnect. Exceptions from the decoder can contain the URL.
                pass
            finally:
                capture.release()
                with self.condition:
                    if generation == self.generation:
                        self.latest = None
                    self.condition.notify_all()
            self.stop.wait(.4)


class BrokerHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def reply(self, payload, mime="application/octet-stream"):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlsplit(self.path)
        camera, state = self.server.camera, self.server.state
        try:
            if url.path == "/station-state":
                return self.reply(json.dumps(state.status()).encode(), "application/json")
            if url.path == "/api/collection-frame" and url.query == "info=1":
                return self.reply(b"soarm-raw-bgr-v1")
            if url.path == "/api/collection-frame":
                frame = state.inspection_frame()
                if frame is None:
                    return self.send_error(503)
                return self.reply(RAW.pack(frame.seq, *NATIVE_SIZE) + frame.native.tobytes())
            if url.path != "/api/preview":
                return self.send_error(404)
            if state.inspection_frame() is None:
                return self.send_error(503)
            self.connection.settimeout(1.5)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.end_headers()
            last = 0
            while not camera.stop.is_set():
                with camera.condition:
                    camera.condition.wait_for(
                        lambda: camera.latest is None or camera.latest.seq != last, timeout=.5
                    )
                frame = state.inspection_frame()
                if frame is None:
                    return
                if frame.seq != last:
                    self.wfile.write(PREVIEW.pack(frame.seq, len(frame.preview)) + frame.preview)
                    last = frame.seq
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            return


def listen_brokers(camera, state):
    servers = [ThreadingHTTPServer(("127.0.0.1", port), BrokerHandler) for port in (18769, 18770)]
    for server in servers:
        server.camera, server.state = camera, state
        threading.Thread(target=server.serve_forever, daemon=True).start()
    return servers
