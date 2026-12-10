# Deploy SO-ARM Screw Inspection

## Preset: Jetson Edge Deployment {#jetson_edge}

The station runs on a reComputer J40 series device in the industrial form factor with the Orin NX 16GB module, on Ubuntu 22.04, L4T 36.4.3 and kernel 5.15.148-tegra. Docker Compose v2 and the NVIDIA container runtime must already be installed, and the user running Docker needs Docker access without `sudo`. Keep at least 22GB free for the image and the inspection volume.

This is an internal candidate. The public image reference is reserved but not pushed, so the deployment expects an image that is already present on the station.

The deployment uses its own Compose project, so it does not touch any other stack, container or port on the device.

## Step 1: Deploy the inspection station {#jetson_station type=docker_deploy required=true config=devices/jetson.yaml}

Deploy using SSH or the Jetson’s local Docker engine. The dashboard opens after the GPU models initialize.

### Target {#jetson_remote type=remote device=jetson device_name="Jetson Orin" config=devices/jetson.yaml default=true}

Enter the station address, the SSH user and your password or key, choose a free operator dashboard port (default 18849), then start the deployment. The step checks the prerequisites and stops with a clear message when one is missing; it does not install anything on the station.

### Target {#jetson_local type=local device=jetson device_name="Jetson Orin" config=devices/jetson.yaml}

From the Jetson itself, select this target and deploy using its local Docker engine. Open the setup page at `http://127.0.0.1:18850/`.

### Prerequisites

- Ubuntu 22.04 ARM64, L4T 36.4.3 and kernel `5.15.148-tegra`.
- Docker with the NVIDIA container runtime registered, and Docker Compose v2.
- SSH access to the station with a user that can run Docker.

### Wiring

1. Connect the station to power and to your local network.
2. Connect the camera that looks at the bench to the same network; the station reaches it over RTSP.
3. Allow the operator dashboard port (default 18849 TCP) through the local firewall if you open the dashboard from another machine.
4. The setup page is published on `127.0.0.1:18850` on the station only. Reach it through an SSH tunnel; it is never exposed to the LAN.

### Deployment Complete

The engine uploads the Compose file and starts the single `station` service under its own project name. Inside the container the inspection runtime keeps its internal 18848 semantics and the setup page keeps 18850; only the published host port is configurable.

The container loads both frozen TensorRT engines and verifies the classifier model binding before it reports healthy. If any of them fails to load, the station stays unhealthy and says so — it never falls back to a CPU or PyTorch path and calls itself ready.

A missing camera is not a deployment failure. The station starts and shows one of these states:

| Station state | Meaning |
|---|---|
| Camera missing | No RTSP source is configured yet |
| Camera offline | A source is configured but no fresh frame arrives |
| Awaiting empty-bench calibration | Frames arrive, the empty-bench snapshot is still to be taken |
| Operational | Calibration is stored and fresh frames are being inspected |

### Troubleshooting

| Issue | Solution |
|-------|----------|
| `docker compose` not found | Install the Compose v2 plugin on the station, then redeploy |
| NVIDIA runtime missing | Register the NVIDIA container runtime with Docker on the station, restart Docker, then redeploy |
| Station never reports ready | Read the preflight output with `docker compose -p soarm_screw_inspection logs --tail 80 station` |
| Port already in use | Change the operator dashboard port in this step and redeploy |
| Deployment fails after the service switch | The previous containers are untouched because this deployment uses its own Compose project; stop it with `docker compose -p soarm_screw_inspection down` and retry |

## Step 2: Open the operator dashboard {#verify_dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

Open the operator dashboard on the station. The address is filled in from Step 1 (default port 18849); confirm the page loads and shows the station state.

### Deployment Complete

1. Open the displayed station URL. The dashboard shows the station state, the latest verdict and the review queue.
2. Configure the camera on the station's local setup page. From your computer run `ssh -L 18850:127.0.0.1:18850 <user>@<station-ip>` and open `http://127.0.0.1:18850/`.
3. Enter the RTSP address on the setup page and save. Credentials are stored on the station with mode `0600`; they never appear in a URL, a query string, a log line, a Compose environment variable or any readback.
4. With the bench empty, take the empty-bench snapshot on the same page. The default crop pipeline keeps the original transform and dimensions of the release.
5. The dashboard moves to Operational only when a fresh frame and a stored calibration are both present.

The setup page only accepts requests from the same origin and the station's own host, and it is the only place that accepts or reconfigures the RTSP source and the empty-bench snapshot.

Confirming or releasing a verdict is refused while the station is stale, offline or unconfigured. The dashboard says which of the three it is instead of accepting the action.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Page does not load | Wait for Step 1 to finish, then refresh; confirm the browser reaches the station dashboard port directly |
| Setup page does not load | The page is bound to the station loopback interface only; open it through the SSH tunnel |
| Camera offline | Re-test the RTSP address on the setup page; the station reconnects on its own and never serves a stale frame |
| Awaiting empty-bench calibration | Take the empty-bench snapshot on the setup page with the bench empty |
| Confirm or release is refused | The station is stale, offline or unconfigured; resolve the state shown on the dashboard first |

#### Release status

The internal candidate has passed an isolated Jetson run with H.265 replay. Docker Hub publication awaits approval for the model and reference assets. Use the supplied image archive for offline installation.

To test a private or local candidate, override the image with `SOARM_IMAGE` and start the stack with `--pull never` when the image is already present on the station:

```bash
SOARM_IMAGE=soarm-screw-inspection:0.1.0-rc1-r36.4.3 \
  docker compose -p soarm_screw_inspection -f docker-compose.yml up -d --pull never
```

#### Documentation

- [Industrial screw inspection on Jetson](https://wiki.seeedstudio.com/jetson/industrial-screw-inspection/)
