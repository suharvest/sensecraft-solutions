> ⚠️ **Licence & Scope Notice: the bundled demo model is trained on DeepPCB, and its commercial use is not confirmed.** The DeepPCB repository has an MIT licence file, but its README says the dataset is for research purposes only. Before commercial use, get confirmation from the DeepPCB author or switch to your own model. DeepPCB covers bare-board copper defects, not real assembly missing-part data. NEU-DET weights are not bundled. For a real production station, retrain on your own assembly data (real PCBA plus caliper measurements) and replace the model on the Edge AI Box.

## What it does

A fixed camera watches one inspection station and checks every frame locally, handing the OK/NG verdict to the PLC over Modbus TCP 502 and to the MES or historian over MQTT at the same time.

This solution ships in **two deployment forms** to fit different line budgets and inspection scopes:

- **Full Quality Inspection Edition (IP Camera + Edge AI Box)**: Runs on **reComputer J30 / J40 (Jetson Orin)**, **reComputer R2000 (Hailo-8)**, or **reComputer RK3588 / RK3576** with an external RTSP/ONVIF IP camera (USB camera passthrough is also supported on Jetson and Hailo-8; RK3588 / RK3576 accept RTSP/RTSPS cameras or recordings under `/data/`). Delivers **defect detection + missing-part comparison + ArUco dimension measurement + Modbus TCP 502 + MQTT + HTTP 8080 web panel**.
- **Lightweight Standalone Defect Detection Edition (reCamera Pro)**: Runs directly on the camera's onboard NPU with no external host, delivering **defect detection + OK/NG verdict + Modbus TCP 502 + optional external MQTT** via a signed App Center package or factory pre-installation. **Does not include missing-part comparison or ArUco dimension measurement** (choose the Edge AI Box full edition for those).

## What you get

- **Missing-part check (Full Edition)**: compares detections against your `assembly.expected[]` slot template to show missing and extra parts.
- **ArUco dimension check (Full Edition)**: converts pixels to millimetres with an in-plane ArUco reference and reports ok, undersize, or oversize against nominal ± tolerance.
- **Ready for the PLC (Both Forms)**: Coil 0 (NG) / Coil 1 (OK) are mutually exclusive; HR 0–7 carry defect class, count, primary box and heartbeat, and HR 8–11 (Full Edition) add missing count, extra count, measured mm ×100 and tolerance code.
- **One MQTT event per frame**: structured JSON verdicts, boxes, and (in the Full Edition) missing-part and dimension details for MES traceability.
- **One-click model and config replacement (reComputer J30 / J40 and R2000 Hailo-8)**: push your production weights and `assembly.expected[]` / ROI profiles from the SenseCraft companion host. On reCamera Pro the model is part of the signed app and changes with an app update from the App Center.

## Where it fits

- PCBA and small-assembly stations where a fixed camera sees every part slot (Full Edition on reComputer J30 / J40 or reComputer R2000 Hailo-8).
- Incoming or outgoing inspection against drawing tolerances using an in-plane ArUco marker (Full Edition).
- Compact PLC stations that only need host-free defect detection with OK/NG coils and optional MQTT reporting (reCamera Pro Lightweight Standalone Edition).

## Measured results

| Metric | Result |
|---|---|
| Frame captured to verdict on the coil | **P50 10.92 ms / P99 11.18 ms** |
| Defect detection mAP50 | **0.9876** |
| Streams per host at 10 fps | **8** |
| Missing-part check | **6 / 6** matched on the template frame, **6 / 6** flagged after swapping boards |
| Dimension error vs calibration reference | **0.65%** worst case |
| Continuous run | **67 hours**, 0 frames dropped, CPU vs TensorRT box agreement **0.9992** |
| reComputer R2000 (Hailo-8) throughput | **106.75 FPS** hardware inference, **43.92 FPS** full pipeline |
| reCamera Pro detection (INT8, 205-image DeepPCB split) | mAP50-95 **0.8000** (fp32 CPU reference **0.8213**), inference **p95 34.5 ms**, precision/recall **0.9299 / 0.9741** at the frozen 0.35 score, **30** missed boxes |
| reCamera Pro INT8 calibration | **64** calibration images, drawn from the same 205-image validation split |
| reCamera Pro fp16 build (same model) | mAP50-95 **0.8221**, **p50 110.3 ms** |

Test device: reComputer J30 series (J3011, Orin Nano 8GB); dataset: DeepPCB6 validation set, 205 images.

> 📖 **Engineering Reference:** Full architecture internals, measured benchmarks, and failure modes are documented in the [Engineering Wiki · Edge Assembly Inspection](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/).

> ⚠️ **Add lost-stream protection before connecting a PLC.** In current versions, the OK signal (coil 1) may not clear after the video stream or network drops, and an old picture may be judged OK after it recovers. Do not release parts on the OK signal alone; stop the line or switch to manual inspection if a read fails, the heartbeat stops, or no new result arrives for more than 5 seconds. The deployment guide has the details and a network-loss test.

## Output Interfaces

| Interface | Content |
|---|---|
| MQTT (`<device-name>/inspection/<stream-id>/results` on Edge AI Box; `inspection/<device-name>/results` on reCamera Pro when an external broker is configured) | Per-frame verdict, reasons, boxes; missing-part and dimension details included in the Full Edition |
| Modbus TCP 502 (Unit 1) | Coil 0 NG / Coil 1 OK; HR 0–7 defect info & heartbeat (both forms); HR 8–11 missing count, extra count, millimetres ×100, tolerance code (Full Edition; on reCamera Pro HR 8–10 are 0 and HR 11 is 4) |
| HTTP 8080 (`/healthz`, `/events`, `/preview.mjpg` — Full Edition only) | Health counters, recent events, live MJPEG view with boxes and slot ROIs |

`HR 10 = 0` does not mean 0 mm was measured; read the tolerance code in HR 11 first.

## Semi-automatic Annotation Tool

For advanced offline workflows, `tools/annotation/` in the upstream repository runs on a GPU workstation: draw boxes, SAM 2.1 generates the slot areas, and the tool exports the `assembly.expected[]` template. For routine commissioning on reComputer J30 / J40 and R2000 Hailo-8, push models and `assembly.expected[]` / ROI updates directly from the SenseCraft companion host (see the deployment guide).

## Deployment Comparison

| | Full Edition: Camera + reComputer J30 / J40 | Full Edition: Camera + reComputer R2000 (Hailo-8) | Lightweight Edition: reCamera Pro |
|---|---|---|---|
| Positioning | Full assembly, dimension & defect inspection | Industrial full inspection (Hailo-8) | Lightweight standalone industrial defect detection |
| mAP50 | **0.9876** | **0.9858** | **0.9870** |
| Latency P50 | End to end **10.92 ms** | End to end **11.89 ms** | Inference **30.9 ms** |
| Defect detection | Yes | Yes | Yes |
| Missing-part comparison & ArUco dimension check | Yes | Yes | **No** (choose Edge AI Box full edition) |
| HTTP 8080 live preview & multi-camera | Yes | Yes | No (camera Web Console App Center status panel) |
| Host required | Yes | Yes | No |
| Delivery & model update | Docker deploy + SenseCraft companion one-click model/ROI push (manual `.engine`/config & offline SAM2 fallback) | Docker deploy + SenseCraft companion one-click model/ROI push (manual `.hef`/config & offline SAM2 fallback) | Signed app from the App Center or factory pre-install; the model changes with an app update |
| First deploy | TensorRT engine built on device, ~5 minutes | Three HailoRT 4.21.x checks must pass | Install or enable signed `inspection-assembly` app |

## Usage Notes

- Template slot areas are picture coordinates; moving or refocusing the camera means rebuilding them. Fix the camera first.
- The bundled DeepPCB model and template are commissioning examples; replace them with your own product's slots and retrained model before going live.
- Dimension measurement assumes a single plane: a tilted part, a reference at a different distance, or a low-contrast edge causes error or a failed measurement.
- Reading coil and registers in two requests can span two verdicts; read registers first and treat the coil as the trigger.
- Multiple streams share one register bank holding only the latest verdict; per-stream results come from MQTT.
- The bundled Edge AI Box MQTT broker is local and anonymous; use an authenticated external broker in production.

## Licensing & Compliance

Runtime code and the YOLOX detector are Apache-2.0, with zero Ultralytics code or weights. Out-of-box factory firmware and deployment packages bundle only demo weights trained on DeepPCB, and no NEU-DET weights. **Commercial use of the DeepPCB weights is not confirmed**: the repository's licence file is MIT, while its README limits the dataset to research. Ask the author or use your own model before commercial use. Customers deploy their own retrained production weights on the Edge AI Box edition. Full component and dataset records are in `LICENSES.md` and `gallery/ATTRIBUTION.md`.
