## Preset: Single Box (All-in-One) {#single_box}

One edge AI box runs everything: the MQTT broker, the alert workbench, and the person detector on Jetson Orin (`reComputer J40` / `J30`, TensorRT + NVDEC hardware decode), Rockchip (`reComputer RK3588` / `reComputer RK3576`, RKNN NPU + MPP hardware decode), or `reComputer R2000` with Hailo-8 (Hailo-8 NPU + CPU decode). No second machine is required.

- **Camera:** one **H.264** RTSP camera (H.265 / Ultra 265 is not supported by the detector pipeline — switch the camera's stream codec to H.264 first, and test the URL in VLC).
  - Common RTSP URL formats: **Hikvision** `rtsp://user:pass@<ip>:554/Streaming/Channels/101` (sub `/102`), **Dahua** `rtsp://user:pass@<ip>:554/cam/realmonitor?channel=1&subtype=0` (sub `subtype=1`), **Uniview** `rtsp://user:pass@<ip>:554/media/video1` (sub `/media/video2`; NVR `/unicast/c<ch>/s0/live` or `s1/live`).
- **First deployment:** on Jetson Orin, the TensorRT engine is built on the device (takes about five to six minutes, once); on RK3588, RK3576 and Hailo-8, precompiled models are staged directly.

## Step 1: Deploy the Security Stack {#deploy_edge_security_single_box type=docker_deploy required=true config=devices/jetson_hub_stack.yaml}

Choose your hardware platform and deployment method (remote SSH or local), enter the camera's RTSP URL (and SSH credentials for remote); three containers (`mosquitto`, `hub`, `detector`) are started on the device.

### Prerequisites

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-security/#how-to-deploy-on-site).

- Ports `8090` (workbench), `1883` (broker), and `8099` (camera preview) free on the target device.
- **reComputer J40 / J30 (Jetson Orin):** JetPack 6.x with TensorRT and the `nvidia` container runtime registered with Docker (`sudo apt-get install -y nvidia-container-toolkit && sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`), plus ~6 GB free disk.
- **reComputer RK3588 / reComputer RK3576:** `rknpu2` runtime (`/usr/lib/librknnrt.so`, model built for 2.3.2), `rknn_toolkit_lite2` importable by system `python3`, `/dev/mpp_service` hardware decoder present, plus ~6 GB free disk.
- **reComputer R2000 (Hailo-8):** Hailo PCIe driver loaded (`/dev/hailo0`), matching `hailort` library (`/usr/lib/libhailort.so`) and `hailort-*-cp311-*_aarch64.whl` under your home directory, no other process holding `/dev/hailo0`, plus ~4 GB free disk.

### What to check

- On Jetson, wait for `Engine written:` without interrupting the first build.
- The deploy output confirms the hub health response; retrieve the initial random `admin` password directly from the hub container over an authenticated SSH session (`docker exec <hub-container> cat /data/initial-password.txt`).
- Jetson, RK3588 and RK3576 report `"decode": "hw"`; Hailo-8 reports `"decode": "sw"` (expected — no H.264 hardware decoder).

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Multi-stream capacity, confidence tuning, and temporal state machine, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/edge-security/#performance-and-measured-data).

| Symptom | Action |
|---------|--------|
| Deploy stops at "This preset is Jetson-only" or "nvidia container runtime is not registered" (Jetson) | Confirm JetPack 6.x and install/configure `nvidia-container-toolkit`, restart Docker, then redeploy. |
| Engine build fails or `deserialize_cuda_engine returned None` (Jetson) | Check free disk space (~6 GB), delete `models/yolov8n_fp16.orin.engine`, and redeploy. |
| Deploy stops at "rknnlite is not importable" or decoder error (RK3588 / RK3576) | Install `rknn_toolkit_lite2` under system `python3`, plus `gstreamer1.0-rockchip1` and `gstreamer1.0-plugins-bad`, then redeploy. |
| Model version mismatch on RK3588 / RK3576 | Run `strings /usr/lib/librknnrt.so \| grep 'librknnrt version'`; the shipped model is built for 2.3.2. |
| Deploy stops at `/dev/hailo0 is already held by` or `HAILO_OUT_OF_PHYSICAL_DEVICES(74)` (Hailo) | Stop the other container/process using `/dev/hailo0` and redeploy. |
| Deploy stops at "No hailort cp311 wheel found" (Hailo) | Download the wheel matching your driver version from the Hailo developer zone into your home directory. |
| Hub does not answer on 8090 | Run `docker compose logs hub`; a port conflict is the usual cause. |
| Detector container restarts in a loop | Run `docker compose logs detector`; verify the RTSP URL in VLC from the same machine. |
| Workbench shows no device | Wait 30 s, then confirm `mqtt_host` in `config/detector.yaml` is `mosquitto`. |

### Target {#jetson_hub_host type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX 16GB, TensorRT + NVDEC).

### Target {#jetson_hub_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_hub_stack.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX 16GB, TensorRT + NVDEC).

### Target {#j30_hub_host type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_hub_stack.yaml}

Deploy over SSH to a reComputer J30 (Jetson Orin Nano 8GB, TensorRT + NVDEC).

### Target {#j30_hub_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_hub_stack.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano 8GB, TensorRT + NVDEC).

### Target {#rk3588_board type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

Deploy over SSH to a reComputer RK3588 (RKNN NPU + MPP hardware decode).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_detector.yaml}

Deploy directly on this reComputer RK3588 (RKNN NPU + MPP hardware decode).

### Target {#rk3576_board type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_detector.yaml}

Deploy over SSH to a reComputer RK3576 (RKNN NPU + MPP hardware decode). Staging target pending full RTSP-to-alert chassis acceptance; confirm end-to-end container operation on your board during commissioning.

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_detector.yaml}

Deploy directly on this reComputer RK3576 (RKNN NPU + MPP hardware decode). Staging target pending full RTSP-to-alert chassis acceptance; confirm end-to-end container operation on your board during commissioning.

### Target {#hailo_board type=remote device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_detector.yaml}

Deploy over SSH to a reComputer R2000 with Hailo-8 (Hailo-8 NPU + CPU decode).

### Target {#hailo_local type=local device=recomputer_r20_industrial device_name="reComputer R2000 (Hailo-8)" config=devices/hailo_detector.yaml}

Deploy directly on this reComputer R2000 with Hailo-8 (Hailo-8 NPU + CPU decode).

## Step 2: Open the Alert Workbench {#dashboard_edge_security_single_box type=web_dashboard required=true config=devices/single_box_dashboard.yaml}

Log in, draw one boundary, and walk across it to see the first alert.

### Deployment Complete

The broker, the hub and the detector are running on this machine.

#### First login

1. Open `http://<machine>:8090`.
2. Log in as `admin` using the initial random password stored in `/data/initial-password.txt` inside the hub container. Retrieve it over an authenticated SSH session with `docker exec <hub-container> cat /data/initial-password.txt` (`edge_security-hub-1`, `edge_security_rk3588-hub-1`, `edge_security_rk3576-hub-1`, or `edge_security_hailo-hub-1`; line 2 is the password — RK3576 deploy logs do not print plaintext credentials). You must change it on first login.
3. Open **Devices**. Jetson, RK3588 and RK3576 should show online with decode `hw`; Hailo-8 shows decode `sw` (`fallback_active: false`), which is expected.

#### Draw your first rule

1. Open **Rules**. The editor uses a live frame from the detector as its backdrop.
2. Draw a polygon for a restricted zone, or a line for a crossing rule. A line rule can require a direction: `forward`, `backward` or `any`.
3. A zone can carry a dwell time; staying longer raises a separate loitering alert.
4. Save, then walk into the area. The alert appears in **Workbench** within a second, with a snapshot.

#### The video wall

**Workbench → Video wall.** Choose 1, 2, 4, 6 or 9 tiles, or Auto. Each tile shows the detection boxes plus that stream's zone and tripwire. Press `F` for fullscreen and `Esc` to exit. A tile whose device is offline or whose stream is reconnecting turns grey and shows the reason.

#### Tuning confidence without a restart

At the 1, 2 and 4 layouts each tile has a confidence slider. The change applies from the next frame and survives a restart. Lower is more sensitive with more false alarms; higher is more conservative. If the console says the result is unknown, reload the Devices page and read the value the detector reports.

#### Adding a camera from the browser

**Video wall → Add camera.** Pick the detector, paste the RTSP address and name it; when the button completes, the tile is live. After adding one, check the detector's CPU figure on the Devices page before adding the next (especially on Hailo-8 where decode runs on CPU). The trash icon on a tile removes a camera; its alerts are kept.

#### Working the alert list

Each alert can be acknowledged or marked a false positive, with undo, batch mode and CSV export. The interface is available in English and Chinese.

#### What it publishes

| Topic | Contents |
|---|---|
| `sensecraft/security/<device_id>/detections/<stream_id>` | per-frame person boxes with track ids |
| `sensecraft/security/<device_id>/status` | online status and decoder in use |
| `sensecraft/security/<device_id>/events/<stream_id>` | alert events judged by the hub |

In this preset port 1883 accepts local connections only. To let another machine subscribe, change the mosquitto port mapping in the compose file from `127.0.0.1:1883:1883` to `1883:1883`, add a `password_file` to `config/mosquitto.conf`, and set matching credentials in `config/detector.yaml`. Opening the port without a password lets any device on the network publish forged alerts.

#### Scaling across multiple boxes

For one shared alert list across several detector boards, deploy the **Shared Hub** preset on an always-on machine and set `mqtt_host` in each detector's `config/detector.yaml` to that machine's address.

### Troubleshooting

| Symptom | Action |
|---------|--------|
| Login rejects the password | Over an authenticated SSH session on the board, read `/data/initial-password.txt` inside the hub container (`docker exec <hub-container> cat /data/initial-password.txt`). |
| Rule editor shows a grey canvas instead of a frame | Set `preview_advertise_host` in `config/detector.yaml` to the machine's LAN address, not `127.0.0.1`. |
| Alerts have no snapshot thumbnail | Check the detector log; if the broker restarted, wait 30 s for the detector to reconnect. |
| Nothing fires when you cross the line | On the Devices page, confirm the detection rate is normal and the person is detected continuously. |

## Preset: Shared Hub (Optional Expansion) {#hub_only}

Use this only when several detector devices are already running and should share one alert list. The Single Box preset already includes a hub and does not need this preset.

This preset runs the broker and the alert workbench on an always-on machine, with no detector. After deploying, change `mqtt_host` in each detector's `config/detector.yaml` from `mosquitto` to this machine's address and restart the detector.

## Step 1: Deploy the Hub {#deploy_edge_security_hub_only type=docker_deploy required=true config=devices/hub_stack.yaml}

Enter this machine's address; the broker and the hub are started.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/edge-security/#how-to-deploy-on-site).

- An always-on arm64 or x86_64 machine with Docker.
- Ports 8090 and 1883 free.
- About 3 GB of free disk; alert data grows with alert volume.

### What to check

- The deploy output shows the hub health response, and the admin login on first boot.

### Troubleshooting

| Symptom | Action |
|---------|--------|
| Hub does not answer on 8090 | `docker compose logs hub`. A port conflict is the usual cause. |
| Detectors connect and drop repeatedly | Run only one hub per broker. |
| Alerts stop after the first few | Check `handler_errors` in `/api/health`; if it keeps rising, read the hub log. |

### Target {#hub_host_machine type=remote device=generic_arm64_host device_name="Generic Docker Host" config=devices/hub_stack.yaml default=true}

### Target {#hub_local type=local device=generic_arm64_host device_name="Generic Docker Host" config=devices/hub_stack.yaml}

Run the hub on this machine, the one running SenseCraft Solution. No SSH setup is needed. Detectors on other boards connect over MQTT.

## Step 2: Open the Alert Workbench {#dashboard_edge_security_hub_only type=web_dashboard required=true config=devices/hub_dashboard.yaml}

Log in and change the password; the device list stays empty until a detector connects.

### Deployment Complete

The hub is running and waiting for detectors on port 1883.

#### First login

1. Open `http://<machine>:8090`.
2. Log in as `admin` with the random password the deploy step printed (also in `/data/initial-password.txt` inside the hub container), and set a new password when prompted.
3. **Devices** is empty until a detector connects.

#### Connecting a detector

On each detector device, edit `config/detector.yaml` next to its compose file, set `mqtt_host` to this machine's address, and run `docker compose up -d detector`.

#### What is stored here

The alert database, snapshots and rule configuration live in the `data/` directory next to the compose file. Back up that directory.

#### Reserved for later

Jetson, RK3588 and Hailo detectors are verified against Shared Hub; RK3576 shares the same MQTT contract and single-box detector config; a reCamera detection node is not available yet.

### Troubleshooting

| Symptom | Action |
|---------|--------|
| Detector shows online then offline in a loop | Give each detector a distinct name. |
| Alerts appear with no thumbnail | The detector did not answer the snapshot request; the alert is still recorded. Check the detector log. |
| Device clocks differ between sites | No action needed; rule timing and ordering use the hub's clock. |

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/edge-security/)
