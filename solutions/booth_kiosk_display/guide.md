## Preset: Exhibition Booth Kiosk {#standard}

Deploy the dual-pane booth kiosk on any ARM64 / Linux host (`generic_arm64_host`, reComputer R1000/R1100, RK3576/RK3588, or Jetson Orin).

## Step 1: Deploy Booth Kiosk {#deploy_host type=docker_deploy required=true config=devices/host.yaml}

Builds and starts the `booth-kiosk-display` container on port `8088`.

### Prerequisites

- Docker is installed and running on the target host, and port `8088` is free.
- The kiosk host and any live demo devices shown in the left pane are reachable on the same LAN.
- Prepare the left-pane target URL in standard HTTP/HTTPS format (for example `http://<demo-device-ip>:<port>/`).

### Target: Deploy on This Host {#local type=local config=devices/host.yaml}

Deploy directly on this ARM64 / Linux device.

### Target: Deploy to Remote Host {#remote type=remote config=devices/host.yaml}

Deploy over SSH to a remote ARM64 / Linux device.

### Troubleshooting

- If port `8088` is already in use, stop the conflicting service or inspect `docker logs booth-kiosk-display`.

## Step 2: Open Booth Dashboard {#open_dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

Open the SenseCraft UI dual-pane kiosk at `http://<device-ip>:8088/` (or `http://localhost:8088/` when deployed locally) and press `C` to configure your live demo device URL (for example `http://<demo-device-ip>:<port>/`) and rotating scenarios.

### Troubleshooting

- If the page does not load, verify the container is running via `docker ps | grep booth-kiosk-display`.
- If the left pane shows a message instead of the picture, it states the reason (wrong address, port or path, login required, stream stopped). For an MJPEG camera, enter the stream path in **Entry Path**, for example `/stream`.
