## What it does

Serves a dual-pane SenseCraft UI exhibition kiosk on port `8088`: the left pane reverse-proxies any live Edge AI device web UI (such as reCamera Pro, Home Assistant, or Grafana), while the right pane rotates Seeed official solution overviews, system architecture diagrams, scene photos, hardware selection cards, and UTM-tracked QR codes.

## What you get

- **Live Device Reverse Proxy**: Supports HTTP, self-signed HTTPS, WebSocket tunneling, MJPEG camera streams, custom entry paths, and left-pane-only fullscreen confinement.
- **Offline-Ready Solution Carousel**: Bundles 68 catalog entries and caches downloaded architecture diagrams, scene photos, hardware thumbnails, and SVG QR codes locally so exhibitions run without internet.
- **Self-Service Config Modal**: Press `C` or click Config to set the device IP/port + directory, customize UTM parameters, or add/reorder scenarios from any `seeedstudio.com/solutions/...` URL.

## Where it fits

- Trade show booths and partner showrooms running a single display with both live Edge AI interaction and multi-industry solution storytelling.
- Sales and FAE demo kits on `generic_arm64_host` (reComputer R10 Series, reComputer R2000 Series, RK3576/RK3588, or Jetson Orin).

## Usage Notes

- RTSP streams cannot be shown directly in a browser. Use the device web page or its MJPEG address, or convert the stream first, for example with MediaMTX.
- An MJPEG address must work without a login; the kiosk does not store device passwords.
- An internet connection is only required once when syncing `catalog.json` or adding a new solution from the catalog; previously cached slides and local LAN device proxies work fully offline.
