## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Full inspection on `reComputer J30 / J40`, `reComputer R2000` (Hailo-8), or `reComputer RK3588 / RK3576`: defect, missing-part, ArUco dimension, Modbus 502, MQTT, and HTTP 8080 panel.

- **Compliance:** Only DeepPCB demo weights (no NEU-DET); push your model and ROIs via SenseCraft host (Step 3).
- **Setup:** Fix camera before setting ROIs; free ports 502/1883/8080.

> ⚠️ **Before connecting a PLC:** in versions before 0.2.3, the OK signal may not clear after the stream or network drops, and a broken picture may be judged OK, so upgrade first. If the lens is covered, a time or text overlay on the picture is enough for the result to be OK; turn the overlay off in the camera. First add the protection and run the network-loss test under "Before connecting a PLC" in Step 3.

## Step 1: Deploy the Inspection Runtime {#deploy_assembly type=docker_deploy required=true config=devices/jetson_assembly.yaml}

Downloads or verifies the model, prepares the runtime (builds the TensorRT engine on first deploy on Jetson in about five minutes, stages host `rknnlite` on RK3588/RK3576, or checks HailoRT and downloads the precompiled HEF on Hailo-8), then starts the runtime and its MQTT broker.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#how-to-deploy-on-site).

- Ports 1883, 502 and 8080 free on the host.
- Primary assembly camera URI (`source_uri`, tested in VLC for RTSP) and optional second camera URI (`dimension_source_uri`) framed on the part plus an in-plane ArUco marker for dimension checks.
- **Supported camera inputs by platform:** Jetson (`reComputer J30 / J40`) and Hailo-8 (`reComputer R2000`) accept RTSP/ONVIF cameras, USB cameras (`/dev/videoN` with device pass-through), or recordings under `/data/<file>`; `reComputer RK3588 / RK3576` accept RTSP/RTSPS cameras or recordings staged under `data/` (`/data/<file>`) only (no USB camera input).
- **reComputer J30 / J40:** JetPack 6.x with TensorRT dev packages (`/usr/src/tensorrt/bin/trtexec`), NVIDIA Docker runtime, and >= 10 GB free disk.
- **reComputer R2000 (Hailo-8):** Raspberry Pi OS bookworm (Python 3.11), HailoRT 4.21.x with its Python binding (`apt-mark hold hailort hailort-pcie-driver`), `/dev/hailo0` present, `force_desc_page_size=4096` for `hailo_pci`, and >= 4 GB free disk.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Dimension tolerances, lighting constraints, and Modbus/MQTT specs, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/#performance-and-measured-data).

| Symptom | Fix |
|-------|----------|
| `Image ... is not on this device` | Confirm the device can reach `sensecraft-missionpack.seeed.cn`, then deploy again |
| Engine build fails (Jetson) | Confirm `/usr/src/tensorrt/bin/trtexec` exists and 10 GB is free; delete a half-built `*.engine.part` before retrying |
| `No /dev/hailo0` or `libhailort.so.4.21.0 not found` (Hailo) | Check the accelerator is seated (`lspci`/`dmesg`), install HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`), and match host Python 3.11 (Pi OS bookworm) |
| `librknnrt.so not found` or `rknnlite is not importable` (RK3588 / RK3576) | Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`, then redeploy |
| Missing RKNN model or `edge-inspection-rknn` image (RK3588 / RK3576) | Confirm the device can reach `sensecraft-statics.seeed.cc` and `sensecraft-missionpack.seeed.cn` (or for offline boards, load the image as described under "Devices without internet access" in Step 3, and stage `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn`, sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`, or `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn`, sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`, under `assets/rk/models/` or `/home/<user>/edge-inspection-assembly-rk<soc>/rk<soc>_assembly/models/`, or supply a custom `model_url`) |
| `libhailort.so.4 not found` or `Python binding ... was not found` (Hailo) | The runtime image uses the host's HailoRT files and Python 3.11: use Raspberry Pi OS bookworm with the HailoRT 4.21 packages (trixie ships Python 3.13) |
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

Deploy over SSH to a reComputer RK3588 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, RTSP or `/data/<file>` input, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` image and downloads `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn` (sha256 `7a3128e24d7cc04ae69d296d71ad7f3e8ee12acf72e87061c13477da68689e60`) from the Seeed CDN automatically (for offline boards, pre-stage under `/home/<user>/edge-inspection-assembly-rk3588/rk3588_assembly/models/` or override via `model_url` / `INSPECTION_RKNN_IMAGE`).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_assembly.yaml}

Deploy directly on this reComputer RK3588 (6 TOPS RKNN NPU). Downloads the verified RKNN model from the Seeed CDN automatically (or uses a pre-staged file under `assets/rk/models/` / custom `model_url`); other requirements match the remote target.

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_assembly.yaml}

Deploy over SSH to a reComputer RK3576 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, RTSP or `/data/<file>` input, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` image and downloads `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn` (sha256 `95f6e7a94d488f86dc1182596efffb02a3b55d9a6db5f01368da41acedf01170`) from the Seeed CDN automatically (for offline boards, pre-stage under `/home/<user>/edge-inspection-assembly-rk3576/rk3576_assembly/models/` or override via `model_url` / `INSPECTION_RKNN_IMAGE`).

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
| `check_aruco.py` exits non-zero | Only the Jetson image contains this script. If it fails on Jetson, rebuild the image with `opencv-contrib-python-headless` |
| `status: uncalibrated` | Check that `calibration.roi` bounds the reference and that `aruco_dict` and `aruco_id` match the printed marker |
| `status: not_found` | Raise the contrast, or draw the measurement ROI around the right feature |
| Measurement is consistently off by a few percent | Put the reference in the plane of the part and set `ref_object_width_mm` to the caliper width |
| Everything reads NG at nominal size | Measure several known-good parts and set `tolerance_mm` above their spread |

## Step 3: Watch the Verdicts {#preview_assembly type=web_dashboard required=false config=devices/preview_assembly.yaml}

Opens the page on port 8080 with the live preview, detection boxes and assembly ROIs. The page also shows the status and the most recent verdicts; the raw data is at `/healthz` and `/events`.

### Deployment Complete

The station publishes one MQTT event per frame and keeps the Modbus registers and coils current.

#### ⚠️ Before connecting a PLC: protect against a lost stream

When the video drops, arrives late or is not usable, version 0.2.3 clears the OK signal: both coils become 0 when there is no new result for more than 5 seconds. Older versions do not. Update them first, as described under "Upgrading from an older version" below.

| Coil 0 (NG) | Coil 1 (OK) | Meaning |
|---|---|---|
| 1 | 0 | Defective |
| 0 | 1 | Good |
| 0 | 0 | No result; do not release |

Use only these two coils. Do not treat HR 1 (defect count) = 0 as good: it can also be 0 when the video is lost. When you test with a video file, both coils also become 0 at the end of the file.

If the program exits or a network cable is unplugged, the device cannot clear the signal, so the PLC still needs its own protection. Stop the line or switch to manual inspection in any of these cases:

- A Modbus read fails or times out.
- The heartbeat (HR 6–7) stops changing.
- Both coils are 0.

**Camera settings:**

- Set the keyframe interval (I-frame interval) to 1 to 2 seconds. At 10 frames per second, that is 10 to 20. With a longer interval, a picture from several seconds ago may be used right after connecting.
- Turn off smart encoding (named H.264+, H.265+, Smart and so on) and intra refresh.
- **Turn off the time and text overlay on the picture.** If the lens is covered or the picture is black, a time bar on it is enough for the result to be OK.
- Use a resolution of 1920×1080 or lower, and keep video on TCP, which is the default.
- Use at least 1 frame per second; below that there is never a result.
- For H.264, choose the Main or High profile, not Baseline, which can cause repeated reconnects.

Both H.264 and H.265 can be used.

**"Nothing detected" does not mean the picture is normal.** A picture that is all black, all grey or blank is not judged OK, but one that is blurred, misaligned, partly covered or has no part in it may be. Before releasing parts automatically, confirm separately that the part is in place and the picture is sharp.

**Network-loss test (do this before connecting actuators):**

1. Disconnect the reject, release and other actuators, leaving the PLC only reading signals.
2. Place a good part and confirm that coil 1 is 1.
3. Unplug the camera's network cable (the USB cable for a USB camera). Within 10 seconds both coils should become 0, and the PLC should stop the line or switch to manual.
4. Swap in a defective part, then plug the cable back in. Coil 1 should not become 1, and coil 0 should become 1 after recovery.
5. Once everything is back to normal, unplug the network cable between the PLC and the device. The PLC should treat this as a read failure and stop the line or switch to manual.
6. Reconnect the actuators only after every check passes.

#### Upgrading from an older version

All versions before 0.2.3 are affected. The published ones are `edge-inspection-assembly-jetson:0.1.0-dev`, `edge-inspection-assembly-rpi-hailo` `0.1.0-dev`, `0.2.0` and `0.2.1`, and `edge-inspection-rknn:0.1.0`. The OK signal may not clear after the video drops, and an old or broken picture may be judged OK after it recovers. Upgrade on Jetson, Hailo-8, RK3588 and RK3576.

1. Stop the line or switch the PLC to manual.
2. Check any program that receives the MQTT results: only `verdict` = `OK` means good. 0.2.3 sends `PENDING` when the picture is not usable.
3. If you set `INSPECTION_IMAGE` or `INSPECTION_RKNN_IMAGE`, remove it. Otherwise the old image is still used. It can be in the `.env` file in the deployment folder or in the system environment.
4. Deploy this solution again.
5. Open `http://<device-ip>:8080/healthz` and confirm that `version` is `0.2.3`.
6. Open the preview at `http://<device-ip>:8080/` and confirm that the inspection zones are still in the right place. If the camera crops the left side, 0.2.3 may show an extra strip on the left. The zones are then off by up to about 3%, and the program does not report it. Set the zones again if they have moved.
7. Repeat the network-loss test above before turning automatic release back on.

**Deploying again keeps your settings:** cameras you added, your own model and classes, the rules and an external broker stay as they are. Only the camera entered on the deployment page and the options on that page are updated. Before that, `config/config.json` is backed up to `config-backup/` in the deployment folder, and the last 5 copies are kept. The backups contain camera passwords; only the account used for the deployment can read them.

In these cases the deployment stops before it changes anything on the device, and says why:

- `config.json` is damaged. The message gives the location of the backup and the command to restore it.
- Your own model file is missing, or its number of classes does not match `classes`.
- The image cannot be downloaded, when you deploy to Jetson or Hailo-8 from a computer.

**Is the old program still running after the deployment stops?**

- Deployed from a computer, in the cases above: yes.
- Deployed from a computer, but a later step failed (for example, the image download on RK3588 / RK3576, or a duplicate stream ID there): no, and it does not come back by itself.
- Deployed directly on the device: no. It is stopped at the very beginning and does not come back by itself.

While the program is stopped, PLC reads fail. Fix the problem and deploy again to bring it back.

With several cameras, the meaning of the coils has changed. They used to show only the camera judged most recently; in 0.2.3 they show the whole station. If any camera sees a defect, coil 0 is 1. If any camera is lost, no OK is given.

To go back, set the variable above to the old image in the `.env` file in the deployment folder, deploy again, and restore the PLC protection used with the old version.

#### Devices without internet access

Deploy from a computer. The offline package in the app is not enough on its own; the image has to be loaded separately:

1. While the computer is online, prepare this step under "Offline packages" in the app. Choose the right device model and enter the same values as for the deployment.
2. On the computer, download the image and save it to a file. The image names are in the table below:

   ```bash
   docker pull --platform linux/arm64 <image>
   docker save -o inspection.tar <image>
   ```

3. Copy `inspection.tar` to the device and run `docker load -i inspection.tar`.
4. Add the line `<variable>=<image>` to the `.env` file in the deployment folder on the device. Create the folder and the file if they do not exist.
5. Deploy from the app.

| Device | Variable | Image |
|---|---|---|
| Jetson | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-assembly-jetson:0.2.3` |
| Hailo-8 | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-assembly-rpi-hailo:0.2.3` |
| RK3588 / RK3576 | `INSPECTION_RKNN_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` |

The deployment folder is in the home directory of the user on the device: `~/edge-inspection-assembly-hailo/hailo_assembly` on Hailo-8, `~/edge-inspection-assembly/jetson_assembly` on Jetson, `~/edge-inspection-assembly-rk3576/rk3576_assembly` on RK3576, `~/edge-inspection-assembly-rk3588/rk3588_assembly` on RK3588.

When you upgrade later, prepare the offline package again, load the new image and change this line.

#### Quick verification

**A. Out-of-box pipeline check (bundled DeepPCB demo weights & example template):**

1. Open `http://<device-ip>:8080/` and `http://<device-ip>:8080/healthz`: confirm the MJPEG preview loads with assembly ROIs rendered, `frames_processed` increases, and `mqtt.rejected` stays at 0 (detection boxes appear when feeding a known-positive DeepPCB-compatible bare-board sample; clean boards or unrelated assemblies may legitimately show zero boxes).
2. Run `mosquitto_sub -h <device-ip> -t '<station-name>/inspection/#' -C 5` (on RK3588 / RK3576 the bundled Mosquitto binds `127.0.0.1:1883` only, so run `mosquitto_sub -h 127.0.0.1 -t '<station-name>/inspection/#' -C 5` directly on the board or via an SSH tunnel): confirm each stream publishes events carrying `verdict`, `verdict_reasons`, `assembly`, and `dimension`.
3. Connect a Modbus TCP client to port 502, unit 1: confirm Coil 0 (NG) and Coil 1 (OK) are mutually exclusive and HR 6/7 heartbeat advances. With several cameras the coils show the whole station and the registers describe only one of them (the defective one, if any), so correlate Modbus HR 8 (`assembly.missing_count`) or HR 10/11 (measured mm x100 / tolerance code) against MQTT with **one active source** at a time (or subscribe to that source's specific `<station-name>/inspection/<stream-id>/results` topic when verifying multi-stream MQTT delivery separately).

**B. Production missing-part acceptance (after pushing your own retrained model and `assembly.expected[]` template below):**

4. Set `rules.ng_on_defect` to `false` in a full `config.json` when your model's classes are parts: the shipped `true` counts every detected part as a defect, so a good assembly never reads OK. With the assembly camera as the single active Modbus source (or checking its dedicated MQTT topic), place a known-good assembly in the fixed view and confirm all expected slots match (`missing_count = 0`) and `verdict` is `OK`; remove one expected component and confirm `missing_count` rises, `verdict` flips to `NG`, and Modbus HR 8 equals `missing_count`.

#### Updating models and assembly/ROI configuration

**Recommended — SenseCraft companion host one-click push:**

Use the SenseCraft companion host to push your own production-retrained model weights (`.engine` for reComputer J30 / J40, `.hef` for reComputer R2000 Hailo-8) together with your `assembly.expected[]` slot template, ArUco calibration ROI, and `measurements[]` tolerances in one click. On RK3588 / RK3576, replace the model by hand as described below. Remember: out-of-box packages contain only DeepPCB demo weights (bare-board copper defects; see `LICENSES.md`), not NEU-DET weights.

**Advanced fallback — manual model/config replacement and offline scripts:**

For air-gapped or scripted stations, stage your own model and edit `config/config.json` in the active deployment directory:

- **Active deployment directories:**
  - **reComputer J30 / J40:** remote SSH `~/edge-inspection-assembly/jetson_assembly`, local `assets/jetson` (or `.`), project `edge_inspection_assembly`.
  - **reComputer R2000 (Hailo-8):** remote SSH `~/edge-inspection-assembly-hailo/hailo_assembly`, local `assets/rpi-hailo` (or `.`), project `edge_inspection_assembly_hailo`.
  - **reComputer RK3588 / RK3576:** remote SSH `~/edge-inspection-assembly-rk3588/rk3588_assembly` or `~/edge-inspection-assembly-rk3576/rk3576_assembly`, local `assets/rk` (or `.`), project `edge_inspection_assembly_rk3588` or `edge_inspection_assembly_rk3576`.
- **Model replacement:**
  - **reComputer J30 / J40:** Copy your retrained YOLOX `.onnx` into `models/`, build an FP16 TensorRT engine on the Jetson (`/usr/src/tensorrt/bin/trtexec --onnx=models/<name>.onnx --saveEngine=models/<name>.engine --fp16 --skipInference --builderOptimizationLevel=3`), and set `model.path` to `/models/<name>.engine` plus your `classes[]` list in `config/config.json`.
  - **reComputer R2000 (Hailo-8):** Place your HailoRT 4.21.x-compatible INT8 `.hef` (compiled with DFC 3.31.x) into `models/`, and set `model.path` to `/models/<name>.hef` plus your `classes[]` list in `config/config.json`.
  - **reComputer RK3588 / RK3576:** Stage your target-matched `.rknn` into `models/` (`model_url` on the deployment page only changes where the bundled model is downloaded from; it cannot be your own model), and update `model.path` (`/models/<name>.rknn`) and `classes[]` in `config/config.json`.
- **Expected-item & dimension config:** Edit `sources[]` in `config/config.json` (or generate `assembly.expected[]` offline via the SAM2 script in Step 4):
  - `assembly.expected[]`: one entry per part slot with `class` (matching `classes[]`), `roi` (`[x1, y1, x2, y2]` normalised to this camera's picture), `min_count` and `label`.
  - `dimension`: on the source seeing the ArUco marker; `calibration` bounds the marker and each `measurements[]` entry sets ROI, nominal size and `tolerance_mm`.
  - `rules.ng_on_defect`, `ng_on_missing`, `ng_on_extra` and `ng_on_dimension` select which conditions trigger NG. Keep `ng_on_defect` at `true` only when the model's classes are defects.
- **Apply changes and verify reload:** Run `docker compose -p <project> restart inspection` from the active deployment directory above (e.g. `edge_inspection_assembly`, `edge_inspection_assembly_hailo`, `edge_inspection_assembly_rk3588`, or `edge_inspection_assembly_rk3576`; use `up -d --force-recreate inspection` if environment variables also changed), then re-check `http://<device-ip>:8080/healthz` and `docker logs --tail 30 edge-inspection-assembly-app` to confirm the new model loaded cleanly and `frames_processed` advances.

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

`verdict` is `OK`, `NG` or `PENDING`, and **only `OK` means good**. `PENDING` means there is no result, for example because the picture is not usable. Treat the part as not inspected; `pending_reason` says why. Do not treat "not `NG`" as good. No messages arrive while the video is lost, so check the time as well. With several cameras, keep `seconds_since_last_message` separately for each one:

```python
def is_good(event, seconds_since_last_message):
    return seconds_since_last_message <= 5 and event["verdict"] == "OK"
```

#### Next steps

- Replace the example DeepPCB demo weights and expected-slot list via the SenseCraft companion host (or manual fallback above) before going live on production parts.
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

## Step 4: Generate Expected List and ROIs with SAM2 (Optional Fallback) {#annotate_sam2 type=manual required=false config=devices/annotate_with_sam2.yaml}

Optional offline fallback for air-gapped or batch workflows. Prefer the SenseCraft companion host one-click ROI/model push from Step 3 for routine setup; use this step when generating `assembly.expected[]` on a GPU workstation via `tools/annotation/`. Nothing here runs on the inspection device.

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

The camera finds defects on bare circuit boards, judges OK or NG, and outputs the result over Modbus TCP and, if you want, MQTT. No external host is needed. You install the app **Industrial Inspection**, choose a model, and check one result, all in a browser.

- **Camera:** reCamera Pro with firmware V1.3.4 or later, and the admin login of its web console.
- **Model:** The app has a built-in demo model for bare circuit boards without components, trained on DeepPCB. It is for trying out. For commercial use, change to a model trained on images from your own line (contact us for custom training).
- **Network:** The PLC can reach port 502 on the camera. For MQTT, have the address of a broker ready.
- **Not included:** missing-part comparison and ArUco dimension measurement; use `IP Camera + Edge AI Box` for these.

## Step 1: Deploy the Inspection Node on reCamera Pro {#deploy_recamera_pro_assembly type=recamera_pro_app required=true config=devices/recamera_pro_assembly.yaml}

Applies your settings to the app **Industrial Inspection** (`inspection-assembly`) and starts it. It stops the other running apps first. Enter a device name, and a broker address if you want results over MQTT.

### Prerequisites

1. Open the web console of the camera and go to **App Center > App Store**.
2. Install **Industrial Inspection**, version 0.1.8 or later. If an earlier version, called Assembly Inspection, is installed, update it. Keep about 20 MB of storage free.
3. In **OSD Settings**, turn off the time and any other text on the picture. With text on it, a covered lens may still be judged OK.

### Deployment Complete

After a new installation no model is chosen yet, so there is no result: both coils are 0. Continue with Step 2. After an update, the app goes on with the model it used before.

### Troubleshooting

| Symptom | Fix |
|------|------|
| `inspection-assembly` is not installed on this device | Install **Industrial Inspection** from the App Store of the camera, then run this step again |
| Another app stopped | Expected. This step stops the other apps |
| The app does not start | Open **Details** on its card and read the reason. Another program may use port 502 |

## Step 2: Choose the Model {#choose_recamera_pro_model type=manual required=true}

Open **Configure > Runtime** on the card of the app, enter `pcb-demo` in **Uploaded model**, and save. The app restarts and judges with the built-in circuit board demo.

### Prerequisites

Only for your own model: add it first, then enter its ID in place of `pcb-demo`. To add it, select **Workflow models > Upload model > Advanced import** on the card, set **Model source** to **Import RKNN**, enter a new ID such as `line1/1`, choose the `.json` and the `.rknn`, and select **Prepare model**. The SenseCraft desktop app does the same in one step (Devices, Push Model & Config). Convert your model with `platforms/rknn/export_recamera_model.py` of the edge-inspection-assembly repository.

### Check the model

Select **View results**. After about 10 seconds the picture shows OK or NG. Below it are the name of the model and the classes it can find. **Check them after every change:** the app runs any model in the right format, and cannot tell whether it fits your product. Running Step 1 again keeps the model.

### Troubleshooting

| Symptom | Fix |
|------|------|
| The picture says `no model, see app card` | **Uploaded model** is empty. Enter `pcb-demo` or the ID of your model |
| The app fails after saving | The ID is not in the list, or the model is damaged. Clear **Uploaded model**, save, and select **Retry**. Then choose a model again |
| The picture says `picture unusable` | The lens is covered, or the surface is so even that the picture has almost no contrast. Add light from the side |

## Step 3: Confirm One Verdict Leaves the Camera {#verify_recamera_pro_assembly type=manual required=true verify=true config=devices/verify_recamera_pro_assembly.yaml}

Read Modbus TCP from the network to confirm that results leave the camera.

1. Put a board with a known defect in the picture.
2. From any machine on the network, read coils 0-1 and holding registers 0-12 on port 502, unit 1. Coil 0 must be 1.
3. Put a good board in the picture and read again. Coil 1 must be 1.

### Wiring

| Coil 0 (NG) | Coil 1 (OK) | Meaning |
|---|---|---|
| 1 | 0 | NG |
| 0 | 1 | OK |
| 0 | 0 | No valid result. **Do not release the part** |

- HR 0-5 carry the class, defect count and position of the main defect, HR 6-7 the heartbeat. HR 12 is 1 while the result is valid. HR 8-10 are 0 and HR 11 is 4 (not calibrated), because missing-part comparison and dimension measurement are not included.
- With a broker, every judged picture sends one JSON message to `inspection/<device name>/results` (QoS 0). `PENDING` means no result.

#### ⚠️ Before connecting a PLC

- Release a part only when coil 1 is 1. Treat a failed read, and 0/0, as no result.
- If the picture stops, both coils go to 0 after 5 seconds, in some cases after up to 10. Until then the last result stays. The heartbeat keeps running and does not show that the picture is new.
- **An OK does not prove that a part is there.** An empty conveyor, a partly covered lens, or a blurred picture can be judged OK. Confirm separately that the part is in place.
- Use the camera's own picture. Do not release parts with an external camera: some lost pictures are not noticed.
- Measure missed defects and false alarms with your own good and defective parts before you release parts automatically.

**Test before connecting actuators:** disconnect the reject and release outputs, unplug the network cable of the camera for a minute, and check that the PLC stops the line or switches to manual. Plug it in again and check the first parts by hand.

### Troubleshooting

| Symptom | Fix |
|------|------|
| Connection refused on 502 | Check in the App Center that the app is running and that nothing else uses port 502 |
| Both coils are 0 | Open **View results**. It shows the reason, for example that no model is chosen |
| A known defect is judged OK | Check that the right model is in use. Then lower **Frozen defect score** under **Configure > Inspection**, and check your light and focus |
| No messages on the broker | Check the broker address and login under **Configure > MQTT** |

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/edge-assembly-inspection/)
