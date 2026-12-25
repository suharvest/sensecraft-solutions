> **Model licence**: Open-source models (Apache-2.0), deployable as-is. The weights are trained on the public NEU-DET dataset (Northeastern University Surface Defect Database); attribution is in gallery/ATTRIBUTION.md. To train on your own production line imagery, contact us.

## What it does

A fixed camera watches a steel strip or workpiece. The device checks every frame for six surface defect classes (crazing, inclusion, patches, pitted_surface, rolled-in_scale, scratches) and sends the OK/NG verdict to the line over a Modbus TCP coil and MQTT. Inference runs locally on the device with no cloud upload; optional HTTP preview and snapshot endpoints stay on the local plant network.

## What you get

- **A verdict a PLC can use directly**: coil 0 is NG, coil 1 is OK; registers carry defect class, count and position.
- **One MQTT result per frame**: verdict, reasons and all detection boxes (a broker for local commissioning is bundled).
- **Local debug page**: live view with boxes, timing and counters, recent verdicts.
- **Several cameras per host**: 8 stable streams at 10 FPS on Jetson Orin.
- **Optional anomaly detection**: trained on defect-free images only, highlights defect regions the detector never learned.

## Where it fits

- Strip and coil surface inspection, with the verdict wired to a reject or marking station.
- Retrofitting PLC-driven lines through Modbus alone.
- Recording line data before a real deployment, for re-labelling and setting the threshold.

## Measured results

| Metric | Result |
|---|---|
| Frame captured to verdict on the coil | **P50 9.298 ms / P99 9.549 ms** (reComputer J40 series); **P50 10.56 ms** (reComputer J30 series) |
| Defect detection mAP50 | **0.7577** |
| Precision / recall at threshold 0.35 | **0.7652 / 0.6969** |
| Per-class mAP50 | scratches **0.9685**, pitted surface **0.9301**, crazing **0.3603** |
| Streams per host at 10 FPS | **8** |
| reComputer R2000 (Hailo-8) | **P50 11.61 ms / P99 16.63 ms**, mAP50 **0.7091** |
| reComputer R2000 (Hailo-8) throughput | **106.75 FPS** hardware inference, **46.14 FPS** full pipeline |

Test conditions: NEU6 validation set, 290 images, fed as a 640×640 / 10 FPS video stitched from validation images.

## Detector selection

| Model | Whole-frame misses (290 frames) | CPU latency | Hailo-8 |
|---|---|---|---|
| YOLOX-Tiny (default) | **7** | Baseline | Supported |
| D-FINE-S / RT-DETRv2-S | **0-1** | ~2-3× | Not supported |

Switch via "model.track" in "config/config.json".

## Unsupervised Anomaly Detection (Optional)

EfficientAD-S trains on defect-free reference images only and highlights regions that look unlike them. The result is a separate "anomaly_score" field and does not change the OK/NG verdict. Use it as a region heatmap, not a whole-frame switch; before enabling, collect OK samples with the real camera and recalibrate "anomaly.threshold".

## Output Interfaces

| Interface | Content |
|---|---|
| Modbus TCP 502, coils 0-1 | NG / OK verdict |
| Modbus TCP 502, HR 0-7 | Defect class, count, primary defect position, heartbeat |
| MQTT "&lt;device-name&gt;/inspection/&lt;stream-id&gt;/results" | Per-frame verdict, reasons and boxes |
| HTTP 8080 "/preview.mjpg", "/healthz", "/events", "/snapshot.jpg" | Live view, health counters, recent verdicts |

## Deployment Comparison

| | IP camera + reComputer J30 / J40 | IP camera + reComputer R2000 (Hailo-8) | IP camera + reComputer RK3588 / RK3576 (RKNN) |
|---|---|---|---|
| End-to-end coil latency P50 | **9.298 ms** (J40) / **10.56 ms** (J30) | **11.61 ms** | Measure end-to-end on target board |
| NPU / detector inference | TensorRT FP16 | Hailo-8 **106.75 FPS** | RKNN INT8 median **23.77 ms** (RK3588) / **29.49 ms** (RK3576) |
| mAP50 | **0.7577** | **0.7091** | — (same NEU-DET YOLOX-Tiny base weights; measure on target board) |
| Optional DETR detectors | Yes | No | No |
| Optional anomaly / HTTP 8080 / multi-camera | Yes | Yes | Yes |
| Prerequisite | TensorRT engine built on device | Three Hailo version checks must pass | `rknpu2` 2.3.x & `rknn_toolkit_lite2` (RKNN model & shared image pulled from CDN/registry) |

## Usage Notes

- The threshold is a business decision: raising it from 0.35 to 0.6 moves precision 0.765→0.865 and whole-frame misses from 7 to 39.
- Every validation image has a defect; measure the false-alarm rate on your own line images.
- The deploy steps configure one camera; add more to the on-device `sources` list in `config/config.json` and restart the container.
- Multiple streams share one Modbus register bank and the latest verdict wins; per-stream results come from MQTT.
- The measured input was synthetic video; stress-test with your own video source before fixing a stream count.
- The bundled MQTT broker is anonymous for local debugging (loopback-only on RK3588 / RK3576); point `mqtt.host` at an authenticated broker in production.

## Licensing note

The runtime code and every model (YOLOX, D-FINE, RT-DETRv2, EfficientAD-S) are Apache-2.0, with no Ultralytics code or weights. Jetson, Hailo-8, and Rockchip RK3588 / RK3576 targets pull verified ONNX / HEF / RKNN models directly from the Seeed CDN. The detectors are trained on a Roboflow re-host of NEU-DET (CC BY 4.0 on the re-host; the original release has no formal licence statement), and EfficientAD-S on DeepPCB (MIT). For commercial use, retrain on your own images; contact us for custom training.
