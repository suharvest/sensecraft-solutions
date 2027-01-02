## Preset: IP Camera + Edge AI Box {#ip_camera_box}

An edge AI box (`reComputer J40` / `reComputer J30` running TensorRT FP16, `reComputer RK3588` / `reComputer RK3576` running precompiled YOLOX-Tiny INT8 RKNN, or `reComputer R2000` with Hailo-8 running precompiled INT8 HEF) pulls the camera's RTSP stream, detects surface defects, and outputs the verdict on Modbus TCP and MQTT; a PLC is optional.

- **Camera:** Any RTSP camera framed on the strip or part. Have the RTSP URL with credentials ready and test it in VLC first.
- **Bundled models: validation only.** The default model this step installs is trained on NEU-DET, for which no formal licence was found. Use it to check the camera, PLC and MQTT link. Before commercial use, replace it with a model trained on images from your own line (contact us for custom training). Crazing has the lowest accuracy of the six classes and changing the threshold does not improve it; frame-level false alarms have to be measured on your own line images.
- **Network:** The PLC can reach port 502 (Modbus) on the device. On RK3588 / RK3576, the bundled Mosquitto broker binds `127.0.0.1:1883` for local commissioning; point `mqtt.host` in `config/config.json` at an authenticated external broker for remote MES consumers.

> ⚠️ **Before connecting a PLC:** in versions before 0.2.3, the OK signal may not clear after the stream or network drops, and a broken picture may be judged OK, so upgrade first. If the lens is covered, a time or text overlay on the picture is enough for the result to be OK; turn the overlay off in the camera. First add the protection and run the network-loss test under "Before connecting a PLC" in Step 2.

## Step 1: Deploy Surface Inspection {#deploy_inspection type=docker_deploy required=true config=devices/jetson_inspection.yaml}

Deploys the inspector on your edge AI host. On Jetson Orin, allow about 10 minutes for the first on-device TensorRT engine build; on Rockchip RK3588/RK3576 and reComputer R2000 (Hailo-8), precompiled models are staged and verified without an on-device build.

### Prerequisites

1. **Jetson (reComputer J40 / J30):** Downloads the selected track's ONNX (default `yolox_tiny_neu6.onnx`) from the CDN and verifies its sha256 (for offline devices, pre-place at `~/edge-inspection-surface/jetson_inspection/models/`). Verdict threshold defaults to `0.35` (calibrated for `yolox`; retune if switching to `dfine` or `rtdetrv2`).
2. **Rockchip NPU (reComputer RK3588 / RK3576):** Runs the default `yolox_tiny_neu6` INT8 RKNN model via the digest-pinned shared image `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` (`INSPECTION_MODE=surface`; override with `INSPECTION_RKNN_IMAGE`). Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`. Deployment automatically pulls the shared image and downloads the matching board model (`yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn`, sha256 `a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4`, or `yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn`, sha256 `5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978`) from the Seeed CDN — for offline boards, pre-stage the model under `assets/rk/models/` (local) or `/home/<user>/edge-inspection-surface-rk<soc>/rk<soc>_inspection/models/` (SSH), or supply an internal mirror via `model_url`.
3. **Hailo-8 (reComputer R2000):** Downloads the precompiled HEF (default `yolox_tiny_neu6_o1.hef`, `yolox` only; for offline devices, pre-place at `~/edge-inspection-surface/hailo_inspection/models/`). Set the driver load option `echo 'options hailo_pci force_desc_page_size=4096' | sudo tee /etc/modprobe.d/hailo.conf` and reboot before deploying.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| `Static model does not take explicit shapes` during engine build (Jetson) | When building by hand with upstream `build_engine.sh`, set `TRT_STATIC_SHAPE=true` |
| Engine build fails or stops part way (Jetson) | Confirm `/usr/src/tensorrt/bin/trtexec` exists and 10 GB is free; delete any leftover `.part` file and retry |
| `numpy.core.multiarray` or `cv2` fails to import inside container (Jetson) | Mount only the host's `/usr/lib/python3.10/dist-packages/tensorrt`, not the whole `dist-packages` |
| Deploy stops at `libhailort.so.4.21.0 not found` or `force_desc_page_size` (Hailo) | Install HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`), add the modprobe option from Prerequisite 3, and reboot |
| `librknnrt.so not found` or `rknnlite is not importable` (RK3588 / RK3576) | Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`, then redeploy |
| Missing RKNN model or `edge-inspection-rknn` image (RK3588 / RK3576) | Confirm the device can reach `sensecraft-statics.seeed.cc` and `sensecraft-missionpack.seeed.cn` (or for offline boards, load the image as described under "Devices without internet access" in Step 2, and stage the matching `.rknn` under `assets/rk/models/` or `/home/<user>/edge-inspection-surface-rk<soc>/rk<soc>_inspection/models/`, or supply `model_url`) |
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

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_inspection.yaml}

Deploy over SSH to a reComputer RK3588 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` image and downloads `yolox_tiny_neu6.rk3588.int8.calib64.normal.rknn` (sha256 `a71ac7802f789e706e7ab4db2994fdb87c6e1570c5bb0c8c30242370ef0a18e4`) from the Seeed CDN automatically (or uses a pre-staged model under `/home/<user>/edge-inspection-surface-rk3588/rk3588_inspection/models/` / custom `model_url`).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_inspection.yaml}

Deploy directly on this reComputer RK3588 (6 TOPS RKNN NPU). Downloads the verified RKNN model from the Seeed CDN automatically (or uses a pre-staged file under `assets/rk/models/` / custom `model_url`); other requirements match the remote target.

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_inspection.yaml}

Deploy over SSH to a reComputer RK3576 (6 TOPS RKNN NPU). Needs Rockchip `rknpu2` runtime (2.3.x), `rknn_toolkit_lite2`, and at least 3 GB free disk. Pulls the digest-pinned `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` image and downloads `yolox_tiny_neu6.rk3576.int8.calib64.normal.rknn` (sha256 `5cb9f4b39457298ca65ff819696c43a845b4b44c6899ca8f3f231f0d92499978`) from the Seeed CDN automatically (or uses a pre-staged model under `/home/<user>/edge-inspection-surface-rk3576/rk3576_inspection/models/` / custom `model_url`).

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_inspection.yaml}

Deploy directly on this reComputer RK3576 (6 TOPS RKNN NPU). Downloads the verified RKNN model from the Seeed CDN automatically (or uses a pre-staged file under `assets/rk/models/` / custom `model_url`); other requirements match the remote target.

### Target {#hailo_remote type=remote device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_inspection.yaml}

Deploy over SSH to a reComputer R2000 with Hailo-8. Needs HailoRT 4.21.x (`apt-mark hold hailort hailort-pcie-driver`) and at least 4 GB free disk.

### Target {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_inspection.yaml}

Deploy directly on this reComputer R2000 with Hailo-8. Needs HailoRT 4.21.x (both packages held) and at least 4 GB free disk.

---

## Step 2: Watch the Live Inspection {#preview_inspection type=web_dashboard required=false config=devices/preview_inspection.yaml}

Open the device's own page to see detection boxes on the live frames and the health counters.

### Deployment Complete

Results go to `<device-name>/inspection/<stream-id>/results` on MQTT port 1883 (bound to `127.0.0.1:1883` on RK3588 / RK3576), and the verdict is written to Modbus TCP port 502 on your configured unit ID (default 1), coils 0 and 1.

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
3. Unplug the camera's network cable. Within 10 seconds both coils should become 0, and the PLC should stop the line or switch to manual.
4. Swap in a defective part, then plug the cable back in. Coil 1 should not become 1, and coil 0 should become 1 after recovery.
5. Once everything is back to normal, unplug the network cable between the PLC and the device. The PLC should treat this as a read failure and stop the line or switch to manual.
6. Reconnect the actuators only after every check passes.

#### Upgrading from an older version

All versions before 0.2.3 are affected. The published ones are `edge-inspection-jetson:0.1.1-dev`, `edge-inspection-rpi-hailo:0.1.0-dev` and `edge-inspection-rknn:0.1.0`. The OK signal may not clear after the video drops, and an old or broken picture may be judged OK after it recovers. Upgrade on Jetson, Hailo-8, RK3588 and RK3576.

1. Stop the line or switch the PLC to manual.
2. Check any program that receives the MQTT results: only `verdict` = `OK` means good. 0.2.3 sends `PENDING` when the picture is not usable.
3. If you set `INSPECTION_IMAGE` or `INSPECTION_RKNN_IMAGE`, remove it. Otherwise the old image is still used. It can be in the `.env` file in the deployment folder or in the system environment.
4. Deploy this solution again.
5. Open `http://<device-ip>:8080/healthz` and confirm that `version` is `0.2.3`.
6. Open the preview at `http://<device-ip>:8080/` and confirm that it shows the same area as before. If the camera crops the left side, 0.2.3 may show an extra strip on the left, and the program does not report it. If that strip affects the verdicts, turn off the cropping on the left in the camera or adjust the lens.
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
| Jetson | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-jetson:0.2.3` |
| Hailo-8 | `INSPECTION_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rpi-hailo:0.2.3` |
| RK3588 / RK3576 | `INSPECTION_RKNN_IMAGE` | `sensecraft-missionpack.seeed.cn/solution/edge-inspection-rknn:0.2.3` |

The deployment folder is in the home directory of the user on the device: `~/edge-inspection-surface/hailo_inspection` on Hailo-8, `~/edge-inspection-surface/jetson_inspection` on Jetson, `~/edge-inspection-surface-rk3576/rk3576_inspection` on RK3576, `~/edge-inspection-surface-rk3588/rk3588_inspection` on RK3588.

When you upgrade later, prepare the offline package again, load the new image and change this line.

#### Quick verification

1. Open `http://<device-ip>:8080/`: the MJPEG preview is moving.
2. Open `http://<device-ip>:8080/healthz`: `frames_processed` advances steadily, `inference_time_ms` stays stable for your hardware tier (NPU inference only: ~9.4 ms / 106.75 FPS on Hailo-8, ~23.77 ms median on RK3588, ~29.49 ms median on RK3576; published capture-to-coil end-to-end P50 is 9.3–11.6 ms on Jetson / Hailo-8 and should be measured separately on RK boards), `frames_dropped` is 0 at 10 FPS, and `mqtt.rejected` is 0.
3. Put a defective sample in front of the camera: a box appears with its class name and score.
4. Run `mosquitto_sub -h <device-ip> -t '<device-name>/inspection/#' -v` from another machine (on RK3588 / RK3576, the bundled broker listens on `127.0.0.1:1883` only, so subscribe directly on the board with `mosquitto_sub -h 127.0.0.1 ...` or via an SSH tunnel; for remote MES consumers, configure `mqtt.host` to an authenticated external broker post-deployment — non-loopback `mqtt` settings including `host`, `port`, custom `topic`, credentials, and TLS are preserved across redeploys, while the bundled broker uses `<device-name>/inspection/<stream-id>/results`).

#### The MQTT message

One message per frame. `verdict` is `OK`, `NG` or `PENDING`, and **only `OK` means good**. `PENDING` means there is no result, for example because the picture is not usable. Treat the part as not inspected; `pending_reason` says why. Do not treat "not `NG`" as good. No messages arrive while the video is lost, so check the time as well. With several cameras, keep `seconds_since_last_message` separately for each one:

```python
def is_good(event, seconds_since_last_message):
    return seconds_since_last_message <= 5 and event["verdict"] == "OK"
```

`defect_count` is the number of defects, and `detections[]` lists every box in the frame (`class_name`, `score`, normalised centre/width/height `bbox`). With no defect, `primary_class_id` is `-1` while the matching Modbus register is `0`.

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
2. The device IP and the unit ID configured during deployment (default 1).

### Deployment Complete

The register map on port 502 for your configured unit ID (default 1):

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

1. Read coils 0-1 and HR 0-7 on port 502 using your configured unit ID (default 1), for example with the upstream repo's `python evaluation/read_modbus.py --host <device-ip> --port 502 --unit <unit-id>`.
2. Sample continuously while a defective sample passes the camera: the coil pair flips.
3. The coils are never both 1 in the same sample; if you read `(1,1)`, stop and investigate.
4. On an NG frame, HR 2-5 are within 0-10000 and match the box in the MQTT message; on an OK frame, HR 0-5 are all zero.
5. HR 6-7 keep advancing even when no new verdict arrives.

#### Next steps

- Have the PLC trigger on the coil; when the coil flips, the registers already hold that frame's data.
- Alarm on a stale heartbeat to catch a stopped program. The heartbeat keeps advancing when the picture is frozen, so also check for new results as described under "Before connecting a PLC" in Step 2.

### Troubleshooting

| Symptom | Fix |
|-------|----------|
| Connection refused on 502 | Check `modbus.enabled` in `config/config.json` on the device and confirm the container is up |
| Registers all zero while MQTT shows detections | Check the unit id, or read again on an NG frame |
| The box position is wrong | HR 2-5 are normalised x10000 centre/width/height; divide by 10000 and multiply by the frame size |
| Several cameras but only one set of registers | The coils show the whole station: if any camera sees a defect, coil 0 is 1 and the registers describe that camera; coil 1 is 1 only when every camera has a new good result. Take per-stream results from MQTT |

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

## Preset: reCamera Pro {#recamera_pro}

The camera finds surface defects, judges OK or NG, and outputs the result over Modbus TCP and, if you want, MQTT. No external host is needed. You install the app **Industrial Inspection**, choose a model, and check one result, all in a browser.

- **Camera:** reCamera Pro with firmware V1.3.4 or later, and the admin login of its web console.
- **Model:** **Evaluation only.** The steel model you download in Step 2 is trained on NEU-DET, for which no formal licence was found. Use it to check the camera, PLC and MQTT link. For commercial use, change to a model trained on images from your own line (contact us for custom training).
- **Network:** The PLC can reach port 502 on the camera. For MQTT, have the address of a broker ready.
- **Not included:** the optional EfficientAD-S anomaly check.

## Step 1: Deploy the Inspection Node on reCamera Pro {#deploy_recamera_pro_inspection type=recamera_pro_app required=true config=devices/recamera_pro_inspection.yaml}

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

Add the steel evaluation model in the web console of the camera, then choose it in the app.

### Prerequisites

1. Download both files: [yolox_tiny_neu6.rv1126b.int8.rknn](https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.rknn) and [yolox_tiny_neu6.rv1126b.int8.json](https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.json).
2. On the card of the app, select **Workflow models > Upload model > Advanced import**.
3. Set **Model source** to **Import RKNN** and enter `steel/1` as **Workflow model ID**.
4. Choose the `.json` under **Model configuration (model.json)** and the `.rknn` under **Model file**. Select **Prepare model** and wait until `steel/1` is in the list.
5. Close the window. Open **Configure > Runtime**, enter `steel/1` in **Uploaded model**, and save. The app restarts.

To use your own model later, repeat these steps with a new ID. The SenseCraft desktop app does the same in one step (Devices, Push Model & Config).

### Check the model

Select **View results**. After about 10 seconds the picture shows OK or NG. Below it are the name of the model and the classes it can find. **Check them after every change:** the app runs any model in the right format, and cannot tell whether it fits your product. Running Step 1 again keeps the model.

### Troubleshooting

| Symptom | Fix |
|------|------|
| The picture says `no model, see app card` | **Uploaded model** is empty. Enter the ID from the list under **Workflow models** |
| The app fails after saving | The ID is not in the list, or the model is damaged. Clear **Uploaded model**, save, and select **Retry**. Then choose a model again |
| The picture says `picture unusable` | The lens is covered, or the surface is so even that the picture has almost no contrast. Add light from the side |

## Step 3: Confirm One Verdict Leaves the Camera {#verify_recamera_pro_inspection type=manual required=true verify=true config=devices/verify_recamera_pro_inspection.yaml}

Read Modbus TCP from the network to confirm that results leave the camera.

1. Put a part with a known defect in the picture.
2. From any machine on the network, read coils 0-1 and holding registers 0-12 on port 502, unit 1. Coil 0 must be 1.
3. Put a good part in the picture and read again. Coil 1 must be 1.

### Wiring

| Coil 0 (NG) | Coil 1 (OK) | Meaning |
|---|---|---|
| 1 | 0 | NG |
| 0 | 1 | OK |
| 0 | 0 | No valid result. **Do not release the part** |

- HR 0-5 carry the class, defect count and position of the main defect, HR 6-7 the heartbeat. HR 12 is 1 while the result is valid.
- With a broker, every judged picture sends one JSON message to `inspection/<device name>/results` (QoS 0). `PENDING` means no result.

#### ⚠️ Before connecting a PLC

- Release a part only when coil 1 is 1. Treat a failed read, and 0/0, as no result.
- If the picture stops, both coils go to 0 after 5 seconds, in some cases after up to 10. Until then the last result stays. The heartbeat keeps running and does not show that the picture is new.
- **An OK does not prove that a part is there.** An empty conveyor, a partly covered lens, or a blurred picture can be judged OK. Confirm separately that the part is in place.
- Use the camera's own picture. Do not release parts with an external camera: some lost pictures are not noticed.
- Measure missed defects and false alarms with your own good and defective parts before you release parts automatically. In the RV1126B simulator, at the default score of 0.35, the steel model judged 7 of 520 pictures with defects OK.

**Test before connecting actuators:** disconnect the reject and release outputs, unplug the network cable of the camera for a minute, and check that the PLC stops the line or switches to manual. Plug it in again and check the first parts by hand.

### Troubleshooting

| Symptom | Fix |
|------|------|
| Connection refused on 502 | Check in the App Center that the app is running and that nothing else uses port 502 |
| Both coils are 0 | Open **View results**. It shows the reason, for example that no model is chosen |
| A known defect is judged OK | Check that the right model is in use. Then lower **Frozen defect score** under **Configure > Inspection**, and check your light and focus |
| No messages on the broker | Check the broker address and login under **Configure > MQTT** |

### Next Steps

- [Engineering Wiki](https://wiki.seeedstudio.com/solutions/edge-surface-defect-inspection/)
