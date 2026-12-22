## Preset: IP Camera + Edge AI Box {#ip_camera_box}

An edge AI box (`reComputer J40` / `reComputer J30` running TensorRT FP16, or `reComputer R2000` with Hailo-8 running precompiled INT8 HEF) pulls the camera's RTSP stream, detects surface defects, and outputs the verdict on Modbus TCP and MQTT; a PLC is optional.

- **Camera:** Any RTSP camera framed on the strip or part. Have the RTSP URL with credentials ready and test it in VLC first.
- **Model licence:** Open-source models (Apache-2.0), deployable as-is. Training data is the public NEU-DET dataset; its original release carries no formal licence statement, so for commercial use, retrain on your own line images (contact us for custom training). Crazing has the lowest accuracy of the six classes and changing the threshold does not improve it; frame-level false alarms have to be measured on your own line images.
- **Network:** The PLC or MES can reach ports 502 (Modbus) and 1883 (MQTT) on the device.

## Step 1: Deploy Surface Inspection {#deploy_inspection type=docker_deploy required=true config=devices/jetson_inspection.yaml}

Deploys the inspector on your edge AI host. On Jetson Orin, allow about 10 minutes for the first on-device TensorRT engine build; on reComputer R2000 (Hailo-8), the precompiled HEF is downloaded and verified without an on-device build.

### Prerequisites

1. **Jetson (reComputer J40 / J30):** Downloads the selected track's ONNX (default `yolox_tiny_neu6.onnx`) from the CDN and verifies its sha256 (for offline devices, pre-place at `~/edge-inspection-surface/jetson_inspection/models/`). Verdict threshold defaults to `0.35` (calibrated for `yolox`; retune if switching to `dfine` or `rtdetrv2`).
2. **Hailo-8 (reComputer R2000):** Downloads the precompiled HEF (default `yolox_tiny_neu6_o1.hef`, `yolox` only; for offline devices, pre-place at `~/edge-inspection-surface/hailo_inspection/models/`). Set the driver load option `echo 'options hailo_pci force_desc_page_size=4096' | sudo tee /etc/modprobe.d/hailo.conf` and reboot before deploying.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| `Static model does not take explicit shapes` during engine build (Jetson) | When building by hand with upstream `build_engine.sh`, set `TRT_STATIC_SHAPE=true` |
| Engine build fails or stops part way (Jetson) | Confirm `/usr/src/tensorrt/bin/trtexec` exists and 10 GB is free; delete any leftover `.part` file and retry |
| `numpy.core.multiarray` or `cv2` fails to import inside container (Jetson) | Mount only the host's `/usr/lib/python3.10/dist-packages/tensorrt`, not the whole `dist-packages` |
| Deploy stops at `libhailort.so.4.21.0 not found` or `force_desc_page_size` (Hailo) | Install HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`), add the modprobe option from Prerequisite 2, and reboot |
| Container exits on `_pyhailort` import error (Hailo) | Host must run Pi OS bookworm (Python 3.11); on Python 3.13, rebuild with `--build-arg RUNTIME_IMAGE=...trixie-slim` |
| `AssembleError` or low recall (Hailo) | Verify `yolox_tiny_neu6_o1.hef` sha256 against `assets/models/hef_o1.manifest.json` |
| `docker compose` fails reading `._docker-compose.yml` | Run `find . -name '._*' -delete` in the compose directory |
| No video from the camera | Test the RTSP URL in VLC and check the path and credentials |
| sha256 mismatch on ONNX / HEF | Delete the file and redeploy or copy the correct model file again |
| Deploy cannot connect over SSH | Confirm SSH is reachable and the username is right (usually `recomputer`, `nvidia`, `ubuntu`, or `pi`) |

### Target {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_inspection.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX 16GB). Needs JetPack 6.x with NVIDIA container runtime and at least 10 GB free disk.

### Target {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_inspection.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX 16GB). Needs JetPack 6.x with NVIDIA container runtime and at least 10 GB free disk.

### Target {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_inspection.yaml}

Deploy over SSH to a reComputer J30 (Jetson Orin Nano 8GB). Needs JetPack 6.x with NVIDIA container runtime and at least 10 GB free disk.

### Target {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_inspection.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano 8GB). Needs JetPack 6.x with NVIDIA container runtime and at least 10 GB free disk.

### Target {#hailo_remote type=remote device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_inspection.yaml}

Deploy over SSH to a reComputer R2000 with Hailo-8. Needs HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`) and at least 4 GB free disk.

### Target {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_inspection.yaml}

Deploy directly on this reComputer R2000 with Hailo-8. Needs HailoRT 4.21.x (both packages held) and at least 4 GB free disk.

---

## Step 2: Watch the Live Inspection {#preview_inspection type=web_dashboard required=false config=devices/preview_inspection.yaml}

Open the device's own page to see detection boxes on the live frames and the health counters.

### Deployment Complete

Results go to `<device-name>/inspection/<stream-id>/results` on MQTT port 1883, and the verdict is written to Modbus TCP port 502, unit 1, coils 0 and 1.

#### Quick verification

1. Open `http://<device-ip>:8080/`: the MJPEG preview is moving.
2. Open `http://<device-ip>:8080/healthz`: `inference_time_ms` is a few milliseconds, `frames_dropped` is 0 at 10 FPS, and `mqtt.rejected` is 0.
3. Put a defective sample in front of the camera: a box appears with its class name and score.
4. From another machine, run `mosquitto_sub -h <device-ip> -t '<device-name>/inspection/#' -v` and confirm messages arrive.

#### The MQTT message

One message per frame: `verdict` is OK / NG, `defect_count` is the number of defects, and `detections[]` lists every box in the frame (`class_name`, `score`, normalised centre/width/height `bbox`). With no defect, `primary_class_id` is `-1` while the matching Modbus register is `0`.

#### Next steps

- Wire the Modbus coil into your reject or marking station, then run Step 3.
- Point your MES or historian at the MQTT topic.
- Load-test before adding cameras (an Orin NX ran 8 streams stably with MQTT and Modbus writes turned off; on Hailo-8, measure throughput from `/healthz`).

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| The page does not load | Run `docker ps` to confirm the container is up, and check nothing else holds port 8080 |
| Preview moving but no boxes ever appear | Check `/events` for recent verdicts first, then confirm a defect is in frame or lower the threshold |
| `frames_dropped` climbing | Lower the configured FPS or reduce the stream count |
| `mqtt.rejected` non-zero | Check the container logs for contract validation errors |

---

## Step 3: Check the Modbus Output {#plc_check type=manual required=false verify=true config=devices/plc_check.yaml}

Confirm a Modbus master reads the correct verdict. Skip this on an installation that consumes MQTT only.

### Prerequisites

1. A machine on the same network segment that can act as a Modbus TCP master.
2. The device IP and the unit id set during deployment (the table below assumes unit 1).

### Deployment Complete

The register map, unit 1 on port 502:

| Address | Meaning |
|---|---|
| Coil 0 | NG, mutually exclusive with coil 1 |
| Coil 1 | OK, mutually exclusive with coil 0 |
| HR 0 | Primary defect class id (the highest-scoring box in the frame); 0 when OK |
| HR 1 | Defect count |
| HR 2 | Primary box cx, normalised x10000 |
| HR 3 | Primary box cy, normalised x10000 |
| HR 4 | Primary box w, normalised x10000 |
| HR 5 | Primary box h, normalised x10000 |
| HR 6 | Heartbeat Unix seconds, high word of a uint32 |
| HR 7 | Heartbeat Unix seconds, low word of a uint32 |

#### Quick verification

1. Read coils 0-1 and HR 0-7 on unit 1, port 502, for example with the upstream repo's `python evaluation/read_modbus.py --host <device-ip> --port 502 --unit 1`.
2. Sample continuously while a defective sample passes the camera: the coil pair flips.
3. The coils are never both 1 in the same sample; if you read `(1,1)`, stop and investigate.
4. On an NG frame, HR 2-5 are within 0-10000 and match the box in the MQTT message; on an OK frame, HR 0-5 are all zero.
5. HR 6-7 keep advancing even when no new verdict arrives.

#### Next steps

- Have the PLC trigger on the coil; when the coil flips, the registers already hold that frame's data.
- Alarm on a stale heartbeat to tell "no defect" apart from "the inspector stopped".

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| Connection refused on 502 | Check `modbus.enabled` in `config/config.json` on the device and confirm the container is up |
| Registers all zero while MQTT shows detections | Check the unit id, or read again on an NG frame |
| The box position is wrong | HR 2-5 are normalised x10000 centre/width/height; divide by 10000 and multiply by the frame size |
| Several cameras but only one set of registers | There is one register block and the last verdict wins; take per-stream results from MQTT |

---

## Step 4: Enable Unsupervised Anomaly Detection (Optional) {#enable_anomaly type=manual required=false verify=true config=devices/enable_anomaly.yaml}

Optional. Runs EfficientAD-S (trained only on defect-free images; runs on CPU on Hailo-8 with `accelerator: "cpu"`) alongside the detector to flag frames unlike the OK reference set, including defect types the detector was never trained on. It does not affect the verdict.

### Prerequisites

- Step 1 completed; a config edit and container restart are enough.
- The EfficientAD-S ONNX downloaded onto the device from `https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/efficientad_s_pcb.onnx`.
- Before relying on `anomaly_score`, calibrate `anomaly.threshold` with your own OK samples from the actual inspection camera.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| `anomaly_score` never appears in the MQTT event | Confirm `anomaly.enabled: true` was saved and the container restarted; check the container logs for a model-load error at `anomaly.path` |
| `anomaly_score` stays near one value for every sample | Recalibrate `anomaly.threshold` on your own camera's OK set |
| Judging a frame abnormal from a single `anomaly_score` gives inconsistent results | The single-frame score is near random; use the pixel/region signal (`heatmap_ref` plus the score) |

### Next Steps

- [Engineering Wiki](https://wiki.seeedstudio.com/solutions/edge-surface-defect-inspection/)
