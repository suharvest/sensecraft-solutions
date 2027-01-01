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

Surface defect detection (`yolox_tiny_neu6` INT8), the OK/NG verdict and Modbus TCP (plus optional external MQTT forwarding when a broker is configured) all run on the reCamera Pro (RV1126B NPU); no external host is needed.

- **Known limits:** Runs the `yolox_tiny_neu6` detector only (no optional EfficientAD-S anomaly pass). The camera runs one App Center application at a time, so activating this one stops the running app.
- **Account:** Admin credentials for the camera's web console.
- **Network:** The PLC can reach port 502 on the camera; prepare a broker address if you want MQTT.

> ⚠️ **Before connecting a PLC:** the OK signal may not clear after the stream or network drops, so do not release parts on it alone. With an H.265 camera, a broken picture may also be judged OK; use H.264. First add the protection and run the network-loss test under "Before connecting a PLC" in Step 1.

## Step 1: Deploy the Inspection Node on reCamera Pro {#deploy_recamera_pro_inspection type=recamera_pro_app required=true config=devices/recamera_pro_inspection.yaml}

Applies your settings and makes `inspection-surface` the active app on reCamera Pro (requires about 20 MB free on `/userdata`). Fill in a device name, and a broker address if you want verdicts over MQTT; leave the broker empty for Modbus TCP only.

### Prerequisites

Before running this step, complete two staging prerequisites on the camera (App Center catalog distribution is enabled only after catalog publication):

1. Upload and install the signed `inspection-surface` `.tar.gz` release package locally in the camera web console (**App Center → Local Upload**).
2. Separately download the RV1126B model [yolox_tiny_neu6.rv1126b.int8.calib64.normal.rknn](https://sensecraft-statics.seeed.cc/solution-app/edge_inspection_surface/models/yolox_tiny_neu6.rv1126b.int8.calib64.normal.rknn) (sha256 `a0b5a9e90da377db565996a4afec400c18909dab0ddf8759bbe58e1d27c6223f`) into `/userdata/local/models/inspection-surface/` (the application package does not bundle the model).

### Wiring

With a broker configured, every processed frame publishes one JSON record to `inspection/<device name>/results` (QoS 0) carrying the verdict, defect count, boxes and inference time. (The HTTP 8080 commissioning page is provided by the IP Camera + Edge AI Box preset; on reCamera Pro, use the camera's App Center status panel and Modbus TCP 502.)

#### What the PLC reads

Modbus TCP on port 502, unit 1: coil 0 is NG, coil 1 is OK, and holding registers 0-7 carry the primary class, defect count, primary box and heartbeat.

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

**With the camera set to H.265, a broken picture may be judged OK.** Measured on the same camera with `inspection-assembly` 0.1.6: with H.265 set, 567 of 750 frames were broken. Treat `inspection-surface` as affected too. The model finds no defects in a broken picture and reports OK. Set up the camera's video settings before connecting a PLC:

- Set the camera's video encoding to **H.264**. Turn off smart encoding (named H.264+, H.265+, Smart and so on) and intra refresh.
- Set the keyframe interval (I-frame interval) to 1 to 2 seconds. At 10 frames per second, that is 10 to 20.
- Use a resolution of 1920×1080 or lower.

**"Nothing detected" does not mean the picture is normal.** Even with H.264, a covered lens, a black or blurred picture, or a misplaced part may still be judged OK. Before releasing parts automatically, confirm separately that the part is in place and the picture is sharp.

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
| The app is not in the App Center list | Upload and install the signed `inspection-surface` `.tar.gz` release package locally in App Center first, and separately place `yolox_tiny_neu6.rv1126b.int8.calib64.normal.rknn` (sha256 `a0b5a9e90da377db565996a4afec400c18909dab0ddf8759bbe58e1d27c6223f`) in `/userdata/local/models/inspection-surface/` |
| Activation stops another app | Expected; the App Center runs one application at a time |
| No events on the broker, but the panel shows frames processed | Check the broker address and credentials, and `mqtt.last_error` on the status panel |
| Nothing on Modbus 502 | Confirm the app is the active one and nothing else on the camera holds port 502 |

## Step 2: Confirm One Verdict Leaves the Camera {#verify_recamera_pro_inspection type=manual required=true verify=true config=devices/verify_recamera_pro_inspection.yaml}

Read Modbus TCP from the network to confirm verdicts are leaving the camera.

1. Point the camera at the inspection station so the strip or workpiece is in frame
2. From any machine on the network, read coil 0/1 and holding registers 0-7 on port 502, unit 1
3. Read them again a second later

The check passes when the heartbeat in HR 6/7 has advanced between the two reads and exactly one of coil 0 and coil 1 is set. With a defective sample in frame, coil 0 is set and HR 1 is the defect count; with a clean sample, coil 1 is set and HR 1 is 0.

### Troubleshooting

| Symptom | Fix |
|------|------|
| Connection refused on 502 | Confirm the app is the active one and no other process holds the port |
| The heartbeat does not advance | The app reads the RTSP substream from the camera's built-in `rkipc`; confirm `rkipc` is running |
| Both coils read 0 | The first frame has not completed yet; read again |

### Next Steps

- [Engineering Wiki](https://wiki.seeedstudio.com/solutions/edge-surface-defect-inspection/)
