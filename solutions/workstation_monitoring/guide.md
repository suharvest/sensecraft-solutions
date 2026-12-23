# Deploy Workstation Time and Material Monitoring

## Preset: Jetson Edge Deployment {#jetson_local}

Use a supported Orin NX 8GB/16GB or Orin Nano 8GB with Ubuntu 22.04, L4T 36.4.3 and kernel 5.15.148-tegra. Install the JetPack NVIDIA Container Toolkit and Docker Compose v2. The user running Docker must have Docker access without sudo and write access to its home directory. Have at least 18GB free for initial download/extraction and backup checkpoints, plus room for your datasets. Training must be stopped before an upgrade.

## Step 1: Deploy the application {#jetson_worktime type=docker_deploy config=devices/jetson_deploy.yaml}

Prepare the device configuration, pull the application image, verify GPU readiness, then start the web and training services. A missing camera does not block deployment.

### Target {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml default=true}

Deploy to a Jetson over SSH. Enter the device address, SSH user and your password or key. Choose a free web port (default 8088) and leave the encoder on Automatic. Then start deployment.

### Wiring

Connect the Jetson to power and your local network; the viewing browser must reach it directly. Allow the web port (default 8088 TCP) and WebRTC media port (8189 TCP/UDP, adjusted if you change the media port offset) through your local firewall. Ports 8554 TCP, 8889 TCP and 9997 TCP are used on the Jetson loopback interface only; change the media port offset only if another application on the Jetson already uses any of 8189, 8554, 8889 or 9997.

### Deployment Complete

The deployment pulls the application image, initializes default configuration and base models, verifies GPU availability, and starts the web and training services. A missing camera does not block deployment.

For an offline Jetson without internet access, export an ARM64 offline bundle from a connected computer first, transfer the complete bundle (including container image archives) to the computer you are deploying from, and run offline deployment. Copying only the Compose file is not sufficient.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Deployment fails after updating services | The device automatically restores the previous configuration, database and services; wait a few minutes for recovery before retrying |
| SSH connection lost during deployment | Wait a few minutes for automatic recovery on the device, then retry deployment |
| Preserving existing data | Persistent data (configurations, database and models) is stored under `~/.sensecraft/deployments/jetson_worktime/persistent/` on the Jetson; back this directory up regularly and keep camera credentials private |
| Previous images removed after cleanup | Avoid running aggressive `docker image prune` while upgrading so automatic rollback images remain available |

### Target {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/jetson_deploy.yaml}

Deploy directly on the Jetson running this tool. Choose a free web port (default 8088) and leave the encoder on Automatic, then click **Deploy**.

### Wiring

1. Connect the Jetson to power and your local network, and attach any USB camera directly if used.
2. Allow the web port (default 8088 TCP) and WebRTC media port (8189 TCP/UDP, adjusted if you change the media port offset) if accessing the dashboard from another machine on the LAN; ports 8554 TCP, 8889 TCP and 9997 TCP stay on loopback (`127.0.0.1`).

### Deployment Complete

The local deployment initializes configuration, verifies GPU availability, and starts the web and training services.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Deployment fails after updating services | Automatic recovery or re-running deployment restores the previous configuration, database and services; wait a few minutes before retrying |
| Port already in use | Change the web port or media port offset in Step 1 and redeploy |
| NVIDIA runtime missing | Install NVIDIA Container Toolkit and restart Docker before retrying |

### Target {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

Deploy to a reComputer J30 (Jetson Orin Nano 8GB, JetPack 6.2) over SSH. Enter the device address, SSH user and your password or key, choose a free web port (default 8088), and start deployment.

### Target {#j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/jetson_deploy.yaml}

Deploy directly on this reComputer J30 (Jetson Orin Nano 8GB, JetPack 6.2). Choose a free web port (default 8088), then click **Deploy**.

## Step 2: Open the monitoring dashboard {#verify_dashboard type=web_dashboard required=false config=devices/dashboard.yaml}

Open the dashboard on the deployed Jetson. The address is filled in from Step 1 (default web port 8088); confirm the page loads and finish the camera setup.

### Deployment Complete

1. Open the displayed Jetson URL. In Settings, add your RTSP camera or select a USB V4L2 device, test the connection and save. Camera credentials are stored locally in the device's persistent configuration.
2. Draw the station/seat and material regions before enabling counting. Privacy mode starts enabled.
3. Official base models are preinstalled. Start with YOLO11n and batch 1 on 8GB devices; upload your own compatible YOLO `.pt` model from the Models page when needed.

Nano uses software H.264 at a lower preview profile; NX uses NVIDIA hardware H.264. If a USB camera is added while running, refresh the device list (access uses the host video group). Finish or pause training before an upgrade; after a restart, an unfinished job is marked interrupted and resumes from its latest complete checkpoint on the training page.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not load | Wait for Step 1 to complete, then refresh; confirm the browser reaches the Jetson web port directly and the firewall allows it |
| No camera image | Re-test the RTSP URL or refresh the USB device list; the host user needs video-group access |
| Preview stutters on Nano | Select Software H.264 in Step 1 and redeploy; keep the lower preview profile |
| Hardware encoder unavailable | Select Software H.264 in Step 1 and redeploy; the host multimedia driver must match the supported L4T baseline |
| Training interrupted after a restart | Resume from the latest complete checkpoint on the training page |
