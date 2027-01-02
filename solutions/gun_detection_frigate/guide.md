## Preset: IP Camera + Edge AI Box {#ip_camera_box}

Real-time gun detection with Frigate NVR on an edge AI host (`reComputer J30` / `J40` / `J50`, `reComputer AI Industrial R21` with Hailo, or `reComputer RK3588` / `RK3576`). Detections trigger recordings and snapshots, and alerts can go to other systems over MQTT.

- **Devices:** Edge AI host (`reComputer J30 / J40 / J50`, `reComputer AI Industrial R21 + Hailo`, `reComputer RK3588`, or `reComputer RK3576`); IP camera optional — demo videos run without one.
- **Software:** Docker plus the matching hardware runtime (NVIDIA Container Toolkit on Jetson, HailoRT 4.21.0 on R21, or Rockchip NPU/MPP runtime on RK3588/RK3576), and free disk space (at least **15 GB** on Jetson for the 12.7 GB TensorRT JP6 image; at least **4 GB** on R21, RK3588, and RK3576).
- **Network:** Camera, edge AI host, and this computer on the same network.

## Step 1: Initialize Cameras {#init_cameras type=manual required=false}

Get the RTSP stream URL of your IP camera. Skip this if you only use the demo videos.

### Wiring

1. Connect the IP camera to the same network as the edge AI host
2. Find the camera's IP in your router's DHCP client list or the manufacturer's tool
3. Open the camera's web interface (usually `http://<camera-ip>`) and confirm RTSP is enabled
4. Note the RTSP URL and test it in VLC (**Media > Open Network Stream**)

> **Common RTSP URL formats:**
> - **Hikvision:** `rtsp://admin:password@<ip>:554/Streaming/Channels/101` (main stream) or `/102` (sub stream)
> - **Dahua:** `rtsp://admin:password@<ip>:554/cam/realmonitor?channel=1&subtype=0` (main) or `&subtype=1` (sub)
> - **Uniview:** `rtsp://admin:password@<ip>:554/media/video1` (main) or `/media/video2` (sub); NVR channel: `rtsp://admin:password@<nvr-ip>:554/unicast/c<ch>/s0/live` (main) or `s1/live` (sub)
> - **Generic ONVIF:** Use the camera's ONVIF discovery tool to find the stream URL

Use the sub stream for detection and the main stream for recording. Set the stream codec to **H.264** for best cross-platform compatibility (disable proprietary extensions such as Ultra 265 if decoding fails).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Cannot access camera web interface | Test with `ping <camera-ip>`; make sure camera and computer are on the same subnet |
| RTSP stream not working | Confirm RTSP is enabled, check username/password, test in VLC first |
| Camera not found on network | Power cycle the camera, check the Ethernet cable, use the manufacturer's discovery tool (e.g., Hikvision SADP, Dahua ConfigTool) |

## Step 2: Deploy Frigate {#deploy_frigate type=docker_deploy required=true config=devices/jetson_deploy.yaml}

Deploy Frigate NVR and the gun detection model to your edge AI host.

### Wiring

1. Connect the edge AI host to the same network as your computer (for R21 Hailo, confirm `ls /dev/hailo*` shows `/dev/hailo0`; for RK3588/RK3576, confirm `/dev/rknpu` or `/dev/dri` exists)
2. For remote deployment, enter the host's IP address and SSH credentials
3. Optionally enter RTSP camera URLs (up to 2; applied automatically on all remote targets and on local RK3588 / RK3576 targets)
4. Click **Deploy**. First startup takes 5-10 minutes on Jetson (model compile) or R21 (HailoRT check)

> **RTSP Camera Inputs:** `rtsp_url_1` and `rtsp_url_2` configure two independent cameras (`rtsp_camera_1` and `rtsp_camera_2`), with a single stream per camera used for both `detect` and `record`. Automatic form-based RTSP injection runs on **all remote SSH targets** and on **local RK3588 / RK3576** targets; **local Jetson (`j30_local`, `jetson_local`, `j50_local`) and local R21 Hailo (`r2000_local`)** deployments start with the two built-in demo videos only — add RTSP cameras manually in `config/config.yml` per Step 3 and restart. If you need dual-stream for a single camera (sub stream for detection + main stream for recording), manually edit `config/config.yml` after deployment to configure two `inputs` under the same camera.

### Deployment Complete

Open **http://\<device-ip\>:5000** (or **http://localhost:5000** for local deployment). The two demo videos show gun detection boxes; RTSP cameras entered in the form appear automatically on remote deployments and on local RK3588 / RK3576 deployments (for local Jetson or local R21 Hailo, add RTSP cameras in `config/config.yml` as in Step 3 and restart).

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| NVIDIA runtime not found (Jetson) | `sudo apt install nvidia-container-toolkit && sudo systemctl restart docker` |
| Hailo device not found or HailoRT mismatch (R21) | Check Hailo is seated in the M.2 slot (`ls /dev/hailo*` shows `/dev/hailo0`) and HailoRT **4.21.0** is installed (`dpkg -l hailort`) |
| NPU or codec device node not found (RK3588 / RK3576) | Confirm the Rockchip OS image has NPU/MPP drivers loaded (`ls /dev/rknpu /dev/dri`) |
| Insufficient disk space | At least 15 GB is needed on Jetson (12.7 GB unpacked image + engine cache) and 4 GB on R21 / RK3588 / RK3576; inspect with `docker system df` and remove unneeded containers/images |
| Port 5000 already in use | Run `docker ps --filter publish=5000 --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Ports}}'` first, then stop only the intended container with `docker stop <container_name>` |
| Deployment fails: port `1883` is already in use | This solution always uses port `1883`. Run `sudo ss -ltnp "sport = :1883"` to see which program has it. If you do not need that program, stop it and deploy again. If you do, deploy this solution to another device. |
| Container keeps restarting | Inspect logs: Jetson `docker compose -p gun-detection-frigate logs`; R21 Hailo `docker compose -p gun-detection-r2000-hailo logs`; RK3588 `docker compose -p gun-detection-rk3588 logs` (remote `~/gun-detection-rk3588/rk3588_deploy` or local `assets/rk3588/`); RK3576 `docker compose -p gun-detection-rk3576 logs` (remote `~/gun-detection-rk3576/rk3576_deploy` or local `assets/rk3576/`) |
| RTSP camera not showing | Verify the URL in VLC, then edit `config/config.yml` as in Step 3 and restart (required for local Jetson and local R21 Hailo deployments) |

### Target {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

Deploy over SSH to a reComputer J30 (Jetson Orin Nano 8GB, JetPack 6.2) with Docker, NVIDIA Container Toolkit, and at least 15 GB free disk.

### Target {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano 8GB, JetPack 6.2) with Docker, NVIDIA Container Toolkit, and at least 15 GB free disk.

### Target {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml default=true}

Deploy over SSH to a reComputer J40 (Jetson Orin NX) with Docker and NVIDIA Container Toolkit.

### Target {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml}

Deploy directly on this reComputer J40 (Jetson Orin NX) with Docker and NVIDIA Container Toolkit.

### Target {#j50_remote type=remote device=recomputer_j50 device_name="reComputer J50" config=devices/jetson_deploy.yaml}

Deploy over SSH to a reComputer J50 (Jetson AGX Orin) with Docker and NVIDIA Container Toolkit.

### Target {#j50_local type=local device=recomputer_j50 device_name="reComputer J50" config=devices/jetson_deploy.yaml}

Deploy directly on this reComputer J50 (Jetson AGX Orin) with Docker and NVIDIA Container Toolkit.

### Target {#r2000_remote type=remote device=recomputer_r21_industrial_ai device_name="reComputer AI Industrial R21" config=devices/r2000_hailo_deploy.yaml}

Deploy over SSH to a reComputer AI Industrial R21 with Hailo accelerator (checks and installs HailoRT 4.21.0 if needed; requires at least 4 GB free disk).

### Target {#r2000_local type=local device=recomputer_r21_industrial_ai device_name="reComputer AI Industrial R21" config=devices/r2000_hailo_deploy.yaml}

Deploy directly on this reComputer AI Industrial R21 with Hailo accelerator (requires at least 4 GB free disk).

### Target {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_deploy.yaml}

Deploy over SSH to a reComputer RK3588 with Rockchip NPU runtime (requires at least 4 GB free disk).

### Target {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_deploy.yaml}

Deploy directly on this reComputer RK3588 with Rockchip NPU runtime (requires at least 4 GB free disk).

### Target {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_deploy.yaml}

Deploy over SSH to a reComputer RK3576 with Rockchip NPU runtime (requires at least 4 GB free disk).

### Target {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_deploy.yaml}

Deploy directly on this reComputer RK3576 with Rockchip NPU runtime (requires at least 4 GB free disk).

## Step 3: Open Dashboard {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

Click below to open the Frigate dashboard.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Page not loading | Make sure the previous step deployed successfully |
| Wrong host/port | If you deployed to a remote device, use its IP in the URL |

### Deployment Complete

#### Quick Verification

1. Open the Frigate dashboard and check the **Birdseye** view for all cameras
2. Confirm gun detection boxes appear on the demo videos
3. Click an event to see its timestamped snapshot

#### Adding or Modifying Cameras

Open the Frigate configuration directory for your platform and deployment method, then edit `config/config.yml`:

| Platform | Remote SSH directory | Local directory (inside solution dir) | Restart command |
|---|---|---|---|
| reComputer J30 / J40 / J50 | `~/gun-detection-frigate/jetson_deploy` | `assets/jetson/` | `docker compose -p gun-detection-frigate restart` |
| reComputer AI Industrial R21 (Hailo) | `~/gun-detection-r2000-hailo/r2000_hailo_deploy` | `assets/r2000-hailo/` | `docker compose -p gun-detection-r2000-hailo restart` |
| reComputer RK3588 | `~/gun-detection-rk3588/rk3588_deploy` | `assets/rk3588/` | `docker compose -p gun-detection-rk3588 restart` |
| reComputer RK3576 | `~/gun-detection-rk3576/rk3576_deploy` | `assets/rk3576/` | `docker compose -p gun-detection-rk3576 restart` |

Add camera entries under `cameras:` in `config/config.yml`:

```yaml
  my_camera:
    enabled: true
    ffmpeg:
      inputs:
        - path: rtsp://admin:password@192.168.1.100:554/Streaming/Channels/101
          roles:
            - detect
            - record
    detect:
      width: 1920
      height: 1080
      fps: 5
    objects:
      track:
        - gun
```

Save and run the matching `docker compose -p <project> restart` command from the table above inside that directory.

#### Next Steps

- Configure alerts over MQTT (port 1883)
- Adjust the detection threshold in `config/config.yml` (`objects.filters.gun.threshold`)
- Set recording retention (`record.retain.days`)
- [Frigate Documentation](https://docs.frigate.video/)

## Step 4: Deploy Home Assistant (Optional) {#deploy_ha type=docker_deploy required=false config=devices/ha_host.yaml}

Select this step only if Home Assistant is not installed yet. If Home Assistant is already running on port 8123 on the target host, the deployer detects it and skips installation automatically. If you already have a standalone HAOS or external Home Assistant instance, uncheck this step and proceed to Step 5.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Home Assistant already running on port 8123 | The deployer detects the running instance and skips installation; proceed to Step 5 |
| Local install fails on macOS or Windows | The container uses Docker host networking, which Docker Desktop disables by default on macOS and Windows (requires Docker Desktop 4.34+ with host networking manually enabled in Settings; otherwise deploy remotely via SSH to a Linux host or connect an existing Home Assistant instance) |

### Target: Deploy Remotely via SSH {#ha_remote type=remote default=true}

Deploy Home Assistant on a remote Linux host (such as the edge AI host or another LAN server) over SSH (recommended).

### Target: Deploy Locally {#ha_local type=local}

Deploy Home Assistant on this machine via local Docker (Linux hosts recommended; Docker Desktop on macOS/Windows disables host networking by default).

## Step 5: Connect Frigate to Home Assistant (Optional) {#connect_ha type=ha_integration required=false config=devices/ha_integration.yaml}

Connect Frigate to Home Assistant in one step. This step automatically installs the official `frigate-hass-integration` (`v5.15.7`, compatible with HAOS, local Docker HA, and remote Docker HA), restarts Home Assistant, configures both the Frigate and MQTT integrations, and creates the default persistent gun-detection alert automation (`gun_detection_ha_alert`).

### Prerequisites

- **Remote Docker HA:** Enter the HA host SSH credentials in the SSH section at the top and the HA Web UI administrator username and password below (a newly deployed HA instance is initialized automatically with this account). HAOS and local Docker HA do not require manually configuring an SSH Add-on.
- **Cross-host setup:** If Frigate is deployed locally (`localhost`) while Home Assistant runs on another device, replace the host address in `Frigate URL` and `MQTT Broker` with the Frigate device's LAN IP.
- **Existing MQTT integration:** If Home Assistant already has a configured and loaded MQTT integration, the engine reuses that existing connection without overwriting its broker address. Ensure Frigate (`mqtt.host` in `config/config.yml`) and Home Assistant point to the same MQTT broker, and verify in Home Assistant that `frigate/events` messages arrive before enabling alerts.
- **MQTT security:** The bundled Mosquitto broker started with Frigate allows anonymous LAN connections by default to simplify initial setup. For production deployments, configure Mosquitto username/password authentication and ACLs, and fill in `MQTT Username` and `MQTT Password` below.

### Deployment Complete

> **Warning:** Do not directly modify the auto-created `[Managed by SenseCraft: gun_detection_frigate] Gun Detection Alert` automation—redeploying this solution will overwrite managed automations and erase your changes.

To forward gun-detection alerts to your phone without losing your configuration on redeploy, use either option below:

1. **Create a separate custom automation:**
   In Home Assistant, open **Settings → Automations & Scenes → Create Automation → Create new automation**, switch to YAML mode, and create a standalone automation using the Frigate integration's proxied snapshot path `/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg` (so remote phones can load the snapshot through Home Assistant without exposing Frigate directly).

   **iOS Critical Alert example:**

   ```yaml
   alias: "Gun Detection Mobile Push (iOS)"
   mode: queued
   max: 10
   trigger:
     - platform: mqtt
       topic: "frigate/events"
   condition:
     - condition: template
       value_template: "{{ trigger.payload_json is defined and trigger.payload_json.get('type') == 'new' and trigger.payload_json.get('after', {}).get('label') == 'gun' and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo'] }}"
   action:
     - action: notify.mobile_app_<your_phone>
       data:
         title: "Gun Detected"
         message: "Camera: {{ trigger.payload_json.after.camera }}"
         data:
           image: "/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg"
           push:
             sound:
               name: default
               critical: 1
               volume: 1.0
   ```

   **Android high-priority channel example:**

   ```yaml
   alias: "Gun Detection Mobile Push (Android)"
   mode: queued
   max: 10
   trigger:
     - platform: mqtt
       topic: "frigate/events"
   condition:
     - condition: template
       value_template: "{{ trigger.payload_json is defined and trigger.payload_json.get('type') == 'new' and trigger.payload_json.get('after', {}).get('label') == 'gun' and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo'] }}"
   action:
     - action: notify.mobile_app_<your_phone>
       data:
         title: "Gun Detected"
         message: "Camera: {{ trigger.payload_json.after.camera }}"
         data:
           image: "/api/frigate/notifications/{{ trigger.payload_json.after.id }}/snapshot.jpg"
           ttl: 0
           priority: high
           channel: alarm_stream
   ```

   > **Note:** The examples above exclude the built-in demo cameras (`handgun_demo`, `machinegun_demo`) so looping demo videos do not flood your phone; to test mobile push notifications using the built-in demo videos, temporarily remove `and trigger.payload_json.get('after', {}).get('camera') not in ['handgun_demo', 'machinegun_demo']` from the condition.

2. **Use the community Blueprint:**
   Import the **Frigate Notifications Blueprint** in Home Assistant to visually select the camera, the `gun` label, target mobile devices, and critical-alert or silence action buttons. Because it is user-managed, it is preserved when you redeploy this solution.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Home Assistant login fails | Verify the HA Web UI administrator username and password and ensure port 8123 is reachable |
| Frigate or MQTT unreachable from HA | When HA and Frigate run on different hosts, set `Frigate URL` and `MQTT Broker` to the Frigate device's LAN IP instead of `localhost` |
| Existing HA MQTT integration does not receive `frigate/events` | When MQTT is already configured and loaded in HA, the engine reuses the existing connection instead of overwriting its broker address; ensure `mqtt.host` in Frigate's `config/config.yml` and HA point to the same broker, and verify `frigate/events` messages arrive in HA before enabling alerts |
