## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Detection, assembly comparison, dimension measurement, Modbus TCP and MQTT all run on one edge AI host (`reComputer J30` / `reComputer J40` running TensorRT on Orin GPU, `reComputer RK3588` / `reComputer RK3576` running precompiled INT8 RKNN on Rockchip NPU, or `reComputer R2000` running precompiled INT8 HEF on Hailo-8). Jetson and Hailo targets accept RTSP/ONVIF cameras, USB cameras (with device pass-through) or recorded files; RK3588 / RK3576 targets accept RTSP/RTSPS cameras or recorded files staged under `data/` (`/data/<filename>`).

- **Model:** The shipped model is trained on DeepPCB, a bare-board copper-defect dataset, and only proves the chain end to end; a real station needs a model trained on your own images.
- **Known limits:** Expected-item ROIs are picture coordinates, so moving the camera invalidates the template; a tilted part or a calibration reference outside the measured plane biases measurements; all cameras share one Modbus register bank, so per-stream results come from MQTT only.
- **Network:** The camera is reachable from the inspection host, and the PLC can reach port 502 on the host. On RK3588 / RK3576, the bundled Mosquitto broker binds `127.0.0.1:1883` for local commissioning; point `mqtt.host` in `config/config.json` at an authenticated external broker for remote MES consumers.

> ⚠️ **Before connecting a PLC:** the OK signal may not clear after the stream or network drops, so do not release parts on it alone. First add the protection and run the network-loss test under "Before connecting a PLC" in Step 3.

## Step 1: Deploy the Inspection Runtime {#deploy_assembly type=docker_deploy required=true config=devices/jetson_assembly.yaml}

Downloads or verifies the model, prepares the runtime (builds the TensorRT engine on first deploy on Jetson in about five minutes, stages host `rknnlite` on RK3588/RK3576, or checks HailoRT and downloads the precompiled HEF on Hailo-8), then starts the runtime and its MQTT broker.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#how-to-deploy-on-site).

- Ports 1883, 502 and 8080 free on the device.
- The RTSP address tested in VLC.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Dimension tolerances, lighting constraints, and Modbus/MQTT specs, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#performance-and-measured-data).

| Symptom | Fix |
|-------|----------|
| `Image ... is not on this device` | Confirm the device can reach `sensecraft-missionpack.seeed.cn`, then deploy again |
| Engine build fails (Jetson) | Confirm `/usr/src/tensorrt/bin/trtexec` exists and 10 GB is free; delete a half-built `*.engine.part` before retrying |
| `No /dev/hailo0` or `libhailort.so.4.21.0 not found` (Hailo) | Check the accelerator is seated (`lspci`/`dmesg`), install HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`), and match host Python 3.11 (Pi OS bookworm) |
| `librknnrt.so not found` or `rknnlite is not importable` (RK3588 / RK3576) | Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`, then redeploy |
| Missing RKNN model or `edge-inspection-rknn` image (RK3588 / RK3576) | Confirm the device can reach `sensecraft-statics.seeed.cc` and `sensecraft-missionpack.seeed.cn` (or for offline boards, pre-load `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37` / set `INSPECTION_RKNN_IMAGE` and stage `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`, sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`, or `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`, sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`, under `assets/rk/models/` or `/home/<user>/edge-inspection-assembly-rk<soc>/rk<soc>_assembly/models/`, or supply a custom `model_url`) |
| `configure(hef)` crashes after clean identify (Hailo) | Add `force_desc_page_size=4096` for `hailo_pci` in `/etc/modprobe.d/` and reboot |
| ONNX / HEF checksum mismatch | Delete the model file and deploy again so it is downloaded again |
| No video from the camera | Test the RTSP URL in VLC and check the path and credentials |
| Container restarts every ~30 s | A recorded file without looping exits at its end; this is expected |
| Deploy cannot connect | Confirm SSH is reachable and the username is right (usually `recomputer`, `nvidia`, or `pi`) |
| Modbus port 502 refused | Another Modbus server holds the port, or the container did not start; run `docker logs edge-inspection-assembly-app` |

### Target {#jetson_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_assembly.yaml default=true}

Deploy over SSH to a reComputer J30 (Orin Nano 8GB). Needs JetPack 6.x with TensorRT dev packages, Docker with NVIDIA runtime, and at least 10 GB free disk.

### Target {#jetson_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_assembly.yaml}

Deploy directly on this reComputer J30 (Orin Nano 8GB). Same requirements as the remote target: JetPack 6.x with TensorRT dev packages, Docker with NVIDIA runtime, and at least 10 GB free disk.

### Target {#j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_assembly.yaml}

Deploy over SSH to a reComputer J40 (Orin NX 16GB). Needs JetPack 6.x with TensorRT dev packages, Docker with NVIDIA runtime, and at least 10 GB free disk.

### Target {#j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_assembly.yaml}

Deploy directly on this reComputer J40 (Orin NX 16GB). Same requirements as the remote target: JetPack 6.x with TensorRT dev packages, Docker with NVIDIA runtime, and at least 10 GB free disk.

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

Deploy over SSH to a reComputer RK3588 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, RTSP or `/data/<file>` input, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37` image and downloads `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn` (sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`) from the Seeed CDN automatically (for offline boards, pre-stage under `/home/<user>/edge-inspection-assembly-rk3588/rk3588_assembly/models/` or override via `model_url` / `INSPECTION_RKNN_IMAGE`).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

Deploy directly on this reComputer RK3588 (6 TOPS RKNN NPU). Downloads the verified RKNN model from the Seeed CDN automatically (or uses a pre-staged file under `assets/rk/models/` / custom `model_url`); other requirements match the remote target.

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

Deploy over SSH to a reComputer RK3576 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, RTSP or `/data/<file>` input, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.1.0@sha256:b4f107009c07e2d8e116c5488499f6ef4a5806613442679030a21e09724e7e37` image and downloads `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn` (sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`) from the Seeed CDN automatically (for offline boards, pre-stage under `/home/<user>/edge-inspection-assembly-rk3576/rk3576_assembly/models/` or override via `model_url` / `INSPECTION_RKNN_IMAGE`).

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

Deploy directly on this reComputer RK3576 (6 TOPS RKNN NPU). Downloads the verified RKNN model from the Seeed CDN automatically (or uses a pre-staged file under `assets/rk/models/` / custom `model_url`); other requirements match the remote target.

### Target {#hailo_remote type=remote device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_assembly.yaml}

Deploy over SSH to a reComputer R2000 with Hailo-8. Needs HailoRT 4.21.x, `/dev/hailo0` present, and at least 4 GB free disk.

### Target {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_assembly.yaml}

Deploy directly on this reComputer R2000 with Hailo-8. Same requirements as the remote target: HailoRT 4.21.x, `/dev/hailo0` present, and at least 4 GB free disk.

## Step 2: Set Up the Dimension Calibration {#calibrate_dimension type=manual required=false config=devices/calibrate_dimension.yaml}

Optional, only needed for the dimension check. When skipped, the dimension section reports `uncalibrated` and Modbus HR 11 = 4; the assembly comparison is unaffected.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#how-to-deploy-on-site).

- A calibration reference in the **same plane** as the measured surface: an ArUco marker (the example uses `DICT_4X4_50`, id 7, 25 mm wide) or an object of known width. Measure a printed marker with a caliper.
- A known-good part to confirm the result against.
- Step 1 completed.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| `check_aruco.py` exits non-zero | Rebuild the image with `opencv-contrib-python-headless` |
| `status: uncalibrated` | Check that `calibration.roi` bounds the reference and that `aruco_dict` and `aruco_id` match the printed marker |
| `status: not_found` | Raise the contrast, or draw the measurement ROI around the right feature |
| Measurement is consistently off by a few percent | Put the reference in the plane of the part and set `ref_object_width_mm` to the caliper width |
| Everything reads NG at nominal size | Measure several known-good parts and set `tolerance_mm` above their spread |

## Step 3: Watch the Verdicts {#preview_assembly type=web_dashboard required=false config=devices/preview_assembly.yaml}

Opens the panel on port 8080 with live counters, recent events and a preview with detection boxes and assembly ROIs.

### Deployment Complete

The station publishes one MQTT event per frame and keeps the Modbus registers and coils current.

#### ⚠️ Before connecting a PLC: protect against a lost stream

In current versions, the OK signal may not clear after the video stream or network drops, and an old picture may be judged OK after it recovers. **Do not release parts on the OK signal alone.**

| Coil 0 (NG) | Coil 1 (OK) | Meaning |
|---|---|---|
| 1 | 0 | NG |
| 0 | 1 | OK, but first confirm it is a new result |
| 0 | 0 | No result; do not release |

Add protection in the PLC program. Treat any of the following as "no result", and stop the line or switch to manual inspection:

- A Modbus read fails or times out.
- The heartbeat (HR 6–7) stops changing.
- No new result arrives for more than 5 seconds.

**How to tell whether a result is new:** the heartbeat only shows that the program is running, and it keeps advancing when the picture is frozen. Modbus has no register that marks a new result, so check one of these:

- MQTT topic `<station-name>/inspection/<stream-id>/results`: one message per processed frame. Time each camera separately; if `frame_id` does not change for 5 seconds, there is no new result. `frame_id` starts again from 0 after a restart, so check that it changed, not that it increased.
- `frames_processed` at `http://<device-ip>:8080/healthz`: if it does not increase for 5 seconds, there is no new result. It is the total for all cameras, so use it only with a single camera.

If the PLC cannot read either one directly, have a gateway or host computer check it and notify the PLC. If that is not possible, do not release parts automatically. The MQTT service bundled on RK3588 / RK3576 is reachable only on the device itself; use an external broker to subscribe from elsewhere.

**After the network recovers:** a changing `frame_id` shows that there is a new verdict, not that the picture is current. Stay in manual mode, check that the verdicts for the first few parts match the actual parts, and then have a person turn automatic release back on.

**Network-loss test (do this before connecting actuators):**

1. Disconnect the reject, release and other actuators, leaving the PLC only reading signals.
2. Place a good part and confirm that coil 1 is 1 and that `frame_id` or `frames_processed` is changing.
3. Unplug the camera's network cable (or the USB cable for a USB camera) and wait at least 1 minute. The PLC should stop the line or switch to manual after about 5 seconds, even if coil 1 is still 1 and the heartbeat is still advancing.
4. Swap in a defective part, then plug the cable back in. Confirm that the PLC does not resume automatic release, and check the first few parts by hand.
5. Once everything is back to normal, unplug the network cable between the PLC and the device. The PLC should treat this as a read failure and stop the line or switch to manual.
6. Reconnect the actuators only after every check passes.

#### Quick verification

1. Open `http://<device-ip>:8080/healthz`: `frames_processed` increases and `mqtt_rejected` stays at 0.
2. Run `mosquitto_sub -h <device-ip> -t '<station-name>/inspection/#' -C 5` (on RK3588 / RK3576 the bundled Mosquitto binds `127.0.0.1:1883` only, so run `mosquitto_sub -h 127.0.0.1 -t '<station-name>/inspection/#' -C 5` directly on the board or via an SSH tunnel): each event carries `assembly`, `dimension` and `verdict_reasons`.
3. Take one expected part off the fixture: `missing_count` rises and `verdict` becomes `NG`.
4. Connect a Modbus client to port 502, unit 1: Coil 0 (NG) and Coil 1 (OK) are mutually exclusive, and HR 8 equals the missing count.

#### Configuring the expected-item list

Configure `assembly` and `dimension` per camera under `sources[]` in `config/config.json`:

- `assembly.expected[]`: one entry per part slot with `class` (one of the model classes), `roi` (`[x1, y1, x2, y2]` normalised to this camera's picture), `min_count` and `label` (the name shown when the part is missing).
- `dimension`: on the source that sees the calibration reference; `calibration` bounds the reference, and each `measurements[]` entry has an ROI, nominal size and `tolerance_mm`.
- `rules.ng_on_defect`, `ng_on_missing`, `ng_on_extra` and `ng_on_dimension` decide which reasons fail a board.

#### Reading the outputs

Modbus TCP, unit 1, port 502:

| Register | Meaning |
|---|---|
| Coil 0 / Coil 1 | NG / OK, mutually exclusive |
| HR 0 / HR 1 | Primary defect class id / defect count |
| HR 2–5 | Primary bbox cx, cy, w, h, normalised x10000 |
| HR 6–7 | Heartbeat, Unix seconds as a uint32 high/low word |
| HR 8 / HR 9 | Missing count / extra count |
| HR 10 | Primary measurement in millimetres x100 (long edge) |
| HR 11 | Tolerance code: 0 ok / 1 undersize / 2 oversize / 3 not_found / 4 uncalibrated |

When `HR 10 = 0`, read HR 11 first. MQTT publishes on `<station-name>/inspection/<stream-id>/results`; `verdict = NG` does not imply `defect_count > 0`.

#### Next steps

- Replace the example expected list with your own slots and retrain the model on your own images.
- Point `mqtt.host` at an authenticated external broker as a post-deployment step for remote MES consumers (on RK3588 / RK3576, non-loopback `mqtt` settings in `config/config.json` — including `host`, `port`, custom `topic`, credentials, and TLS — are preserved across redeploys, while the bundled loopback-only Mosquitto uses `<station-name>/inspection/<stream-id>/results`; Jetson and Hailo expose their bundled broker on the host network for local debugging).
- Add cameras by appending to `sources[]`. A reComputer J30 series unit (Orin Nano 8GB) ran 8 streams at 10 fps stably with MQTT and Modbus disabled; plan for fewer with the full I/O path, and measure one stream on Hailo-8 before adding more.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| The panel does not open | Check that the host firewall allows port 8080 |
| Panel loads but the preview is black | Check `/healthz` for a rising `frames_processed`, then the camera URI in the container logs |
| The coil and the registers disagree | Read the registers first and treat the coil as the trigger |
| Everything is NG the moment the line starts | The expected list is still the shipped example; rebuild it for your station |
| `dimension.enabled` is false in every event | That source has no `dimension` block; check the events from the calibration camera's source |

## Step 4: Generate Expected List and ROIs with SAM2 (Optional) {#annotate_sam2 type=manual required=false config=devices/annotate_with_sam2.yaml}

Optional. Runs the upstream semi-automatic annotation tool (`tools/annotation/`) on a GPU workstation to generate the `assembly.expected[]` template and ROI profile from your own images instead of hand-writing ROIs. Nothing in this step runs on the inspection device.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#how-to-deploy-on-site).

- A GPU workstation with the upstream `edge-inspection-assembly` repository (`--backend otsu` needs no GPU but gives weaker results).
- Your own station images and a COCO-style category list.

### Troubleshooting

| Symptom | Fix |
|------|------|
| The SAM2 backend fails to start or is slow | Confirm the workstation has a GPU, or re-run with `--backend otsu` |
| The runtime on the device rejects the generated template | Copy the `assembly.expected[]` template and ROI profile from this step over together and reload |
| SAM2 proposes no useful boxes | Add your parts to the category list, label a few classes by hand, then re-run |

## Preset: reCamera Pro {#recamera_pro}

Detection, the OK/NG verdict, Modbus TCP and MQTT all run on the reCamera Pro; no host is needed.

- **Known limits:** This preset only detects defects; it does not compare assemblies or measure dimensions (choose the IP Camera + Edge AI Box preset for those). The camera runs one App Center application at a time, so activating this one stops the running app.
- **Account:** Admin credentials for the camera's web console.
- **Network:** The PLC can reach port 502 on the camera; prepare a broker address if you want MQTT.

> ⚠️ **Before connecting a PLC:** the OK signal may not clear after the stream or network drops, so do not release parts on it alone. First add the protection and run the network-loss test under "Before connecting a PLC" in Step 1.

## Step 1: Deploy the Inspection Node on reCamera Pro {#deploy_recamera_pro_assembly type=recamera_pro_app required=true config=devices/recamera_pro_assembly.yaml}

Install `inspection-assembly` from the App Center on the camera's web console first; this step applies your settings and makes it the active app. About 20 MB free on `/userdata` is needed.

Fill in a device name, and a broker address if you want verdicts on a broker. With the broker empty, verdicts still leave the device over Modbus TCP.

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#how-to-deploy-on-site).

With a broker configured, every processed frame publishes one JSON record to `inspection/<device name>/results` (QoS 0) carrying the verdict, defect count, boxes and inference time.

#### What the PLC reads

Modbus TCP on port 502, unit 1: coil 0 is NG, coil 1 is OK, and holding registers 0-11 carry the class, defect count, primary box, heartbeat and the assembly and dimension counters.

### Deployment Complete

#### ⚠️ Before connecting a PLC: protect against a lost stream

In current versions, the OK signal may not clear after the video stream or network drops, and an old picture may be judged OK after it recovers. **Do not release parts on the OK signal alone.**

| Coil 0 (NG) | Coil 1 (OK) | Meaning |
|---|---|---|
| 1 | 0 | NG |
| 0 | 1 | OK, but first confirm it is a new result |
| 0 | 0 | No result; do not release |

Add protection in the PLC program. Treat any of the following as "no result", and stop the line or switch to manual inspection:

- A Modbus read fails or times out.
- The heartbeat (HR 6–7) stops changing.
- No new result arrives for more than 5 seconds.

**How to tell whether a result is new:** the heartbeat only shows that the program is running, and it keeps advancing when the picture is frozen. Modbus has no register that marks a new result, so use MQTT:

- Topic `inspection/<device name>/results` carries one message per processed frame. If `frame_id` does not change for 5 seconds, there is no new result. `frame_id` starts again from 0 after the app restarts, so check that it changed, not that it increased.
- This needs a broker address, entered during deployment. If the PLC cannot read MQTT directly, have a gateway or host computer check it and notify the PLC. Without a broker there is no way to tell whether a result is new, so do not release parts automatically.

**After the network recovers:** a changing `frame_id` shows that there is a new verdict, not that the picture is current. Stay in manual mode, check that the verdicts for the first few parts match the actual parts, and then have a person turn automatic release back on.

**Network-loss test (do this before connecting actuators):**

1. Disconnect the reject, release and other actuators, leaving the PLC only reading signals.
2. Place a good part and confirm that coil 1 is 1 and that `frame_id` is changing.
3. Stop the MQTT broker while the camera and PLC stay connected. The PLC should stop the line or switch to manual after about 5 seconds, even if coil 1 is still 1 and the heartbeat is still advancing.
4. Restore the broker, then unplug the camera's network cable and wait at least 1 minute. The PLC should treat this as a read failure and stop the line or switch to manual.
5. Swap in a defective part, then plug the cable back in. Confirm that the PLC does not resume automatic release, and check the first few parts by hand.
6. Reconnect the actuators only after every check passes.

### Troubleshooting

| Symptom | Fix |
|------|------|
| The app is not in the App Center list | Install `inspection-assembly` from the App Center first |
| Activation stops another app | Expected; the App Center runs one application at a time |
| No events on the broker, but the panel shows frames processed | Check the broker address and credentials, and `mqtt.last_error` on the status panel |
| Nothing on Modbus 502 | Confirm the app is the active one and nothing else on the camera holds port 502 |

## Step 2: Confirm One Verdict Leaves the Camera {#verify_recamera_pro_assembly type=manual required=true verify=true config=devices/verify_recamera_pro_assembly.yaml}

Read Modbus TCP from the network to confirm verdicts are leaving the camera.

1. Point the camera at the station so a board is in frame
2. From any machine on the network, read coil 0/1 and holding registers 0-11 on port 502, unit 1
3. Read them again a second later

The check passes when the heartbeat in HR 6/7 has advanced between the two reads and exactly one of coil 0 and coil 1 is set. With a defective board in frame, coil 0 is set and HR 1 is the defect count; with a clean board, coil 1 is set and HR 1 is 0.

### Troubleshooting

| Symptom | Fix |
|------|------|
| Connection refused on 502 | Confirm the app is the active one and no other process holds the port |
| The heartbeat does not advance | The app reads the RTSP substream from the camera's built-in `rkipc`; confirm `rkipc` is running |
| Both coils read 0 | The first frame has not completed yet; read again |

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/)
