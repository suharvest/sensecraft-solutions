# Gallery Attribution — `recamera_ocr_reader`

| File | Description | Referenced? | Origin & License |
|---|---|---|---|
| `ocr-reader-live.webp` | 1600×900 real running capture of the Edge PP-OCRv3 RKNN FP16 pipeline on Rockchip RK3576 (`edge-ocr-rknn:0.1.0@sha256:f9bcadafdd32080cc6d20063d2dfc284483f882286001a65eae110c1aa670b71`, `librknnrt 2.3.2`, `ppocr_det.rk3576.fp16.rknn` + `ppocr_rec_en.rk3576.fp16.rknn`): live `/snapshot.jpg` annotated bounding box (`0060`, 98.4% rec / 98.6% det confidence), `/healthz` latency (`54.9 ms` det / `14.8 ms` rec / `69.9 ms` total), and live MQTT `v1.0.0` JSON received from `eclipse-mosquitto:2` | **Yes** — `intro.cover_image` & `intro.gallery[0]` | Input photo: Wikimedia Commons [`File:Aneng AN870 multimeter 01.jpg`](https://commons.wikimedia.org/wiki/File:Aneng_AN870_multimeter_01.jpg), **CC0 1.0 Universal (Public Domain Dedication)**. Inference overlay and telemetry captured live from `edge-ocr-rknn:0.1.0` on RK3576 hardware. |
| `cover.svg` | First-party two-stage PP-OCRv3 pipeline overview SVG | **Yes** — `intro.gallery[1]` | Original first-party SVG created for this solution package. |
