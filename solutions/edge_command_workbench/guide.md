## Preset: RK3576 Kev RKLLM {#rk3576_rkllm_remote}

This preset deploys the Kev RKLLM command router on an RK3576 device over SSH (supports up to 2,048 input tokens per request). Deployment automatically downloads and verifies the required model files and runtime library; no manual archive directory is needed.

## Step 1: Deploy Edge Command Router (Kev) {#deploy_rk3576_rkllm type=docker_deploy required=true config=devices/rk3576_rkllm_remote.yaml}

Deploys the local command router container with the Kev RKLLM backend on port `18768`. Model weights, tokenizer, and runtime files are downloaded and verified automatically during deployment.

### Prerequisites

- An RK3576 Linux device with Docker installed and SSH reachable on the same network.
- At least 3 GB of free disk space for the initial model and container setup.
- Internet access on first deployment to download the model and runtime files.

### Target {#rk3576_rkllm type=remote device_name="RK3576" config=devices/rk3576_rkllm_remote.yaml default=true}

Enter the device IP address and SSH credentials. Keep at least 3 GB free disk space. The optional `MODEL_SERVICES_JSON` field maps another model family to an existing HTTP service; the local Kev model remains the only model loaded by this container. `VOICE_SERVICE_URL` connects an existing compatible voice service and does not install ASR.

### Deployment Complete

Open `http://<device-ip>:18768`. Confirm `http://<device-ip>:18768/api/health` reports `model_ready: true`, `backend: "rkllm"`, and `model_id: "kev"`.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| The model is not ready | Wait for the initial model download and container startup to finish, confirm the target directory contains `model.rkllm`, `kev_head.npz`, `tokenizer/tokenizer.json`, and `runtime/librkllmrt.so`, then deploy again. |
| The health response has another backend or model ID | Check the deployment fields and confirm this preset uses `DECISION_BACKEND=rkllm` and `MODEL_ID=kev`. |

## Step 2: Open Edge Command Router (Kev) {#verify_rk3576_rkllm type=web_dashboard required=true config=devices/dashboard_rk3576_rkllm.yaml}

Open `http://<device-ip>:18768` and submit a request with candidate commands after `/api/health` reports `model_ready: true`.

### Deployment Complete

You can also test command routing directly via `curl`:

```bash
curl -sS -X POST http://<device-ip>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| The workbench page does not open | Confirm `http://<device-ip>:18768/api/health` is ready before opening the page. |
| A request is rejected with HTTP 422 | Shorten the input so it stays within this preset's 2,048-token request limit. |

## Preset: RK3588 Kev RKLLM {#rk3588_rkllm_remote}

This preset deploys the Kev RKLLM command router on an RK3588 device over SSH (supports up to 8,192 input tokens per request). Deployment automatically downloads and verifies the required model files and runtime library; no manual archive directory is needed.

## Step 1: Deploy Edge Command Router (Kev) {#deploy_rk3588_rkllm type=docker_deploy required=true config=devices/rk3588_rkllm_remote.yaml}

Deploys the local command router container with the Kev RKLLM backend on port `18768`. Model weights, tokenizer, and runtime files are downloaded and verified automatically during deployment.

### Prerequisites

- An RK3588 Linux device with Docker installed and SSH reachable on the same network.
- At least 3 GB of free disk space for the initial model and container setup.
- Internet access on first deployment to download the model and runtime files.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| The model is not ready | Wait for the initial model download and container startup to finish, check container logs, then inspect `/api/health` again. |
| A request is rejected before inference | Check the request size against the 8,192-token limit and the configured `MAX_OPTIONS`. |

### Target {#rk3588_rkllm type=remote device_name="RK3588" config=devices/rk3588_rkllm_remote.yaml default=true}

Enter the device IP address and SSH credentials. Optional remote model profiles (`MODEL_SERVICES_JSON`) and an existing voice service (`VOICE_SERVICE_URL`) can be configured through the deployment fields.

### Deployment Complete

Open `http://<device-ip>:18768` and confirm `http://<device-ip>:18768/api/health` reports `model_ready: true` before sending a decision request.

## Step 2: Open Edge Command Router (Kev) {#verify_rk3588_rkllm type=web_dashboard required=true config=devices/dashboard_rk3588_rkllm.yaml}

Open `http://<device-ip>:18768` and submit a request with candidate commands after `/api/health` reports `model_ready: true`.

### Deployment Complete

You can also test command routing directly via `curl`:

```bash
curl -sS -X POST http://<device-ip>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

For optional voice input, browser microphone recording requires HTTPS or `localhost` plus microphone permission. Plain remote HTTP pages support text decisions only. `VOICE_SERVICE_URL` connects an existing compatible `/asr/stream` service and does not install ASR.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Service fails to become healthy | Check available disk space and network connectivity on the device, then re-run Step 1 so model and image files are verified again. |
| Voice requests fail | Leave `VOICE_SERVICE_URL` empty for text-only routing, or provide an existing compatible `/asr/stream` service reachable from the device. |

## Preset: RK3576 Laya/RKNN (0.1.0) {#rk3576_remote}

Deploy the local command workbench to one RK3576 Linux device over SSH. This preset is for RK3576 only; Jetson and RK3588 are not included in this package.
## Step 1: Deploy the Workbench {#deploy type=docker_deploy required=true config=devices/rk3576_remote.yaml}

The deployment prepares the application container, RKNN model, and tokenizer, then starts the one-container web workbench on port 18768. The target must already have Docker and the RKNN runtime library.

### Target {#rk3576 type=remote device_name="RK3576" config=devices/rk3576_remote.yaml default=true}

The deployment uses `/home/<username>/edge-command-workbench` on the target. Before deployment, keep at least 4 GB free, install Docker and `/usr/lib/librknnrt.so`, and verify the RK3576 NPU device nodes `/dev/dri/card1` and `/dev/dri/renderD129` are available.

Enter the target IP or hostname, SSH username, and SSH password. An existing compatible local voice service URL is optional. Leave it blank when voice is not needed, then click **Deploy**.

### Wiring

1. Power the RK3576 and connect it to the same network as the computer running SenseCraft Solution.
2. Connect the device's network interface and keep the physical connections stable during deployment.

### Deployment Complete

Open the verification page at `http://<device-ip>:18768`. The page is served by the deployed application. A browser can use HTTP when opened from localhost or the local network; browser microphone access for an optional voice service requires HTTPS or localhost.

#### Optional voice service

Set `VOICE_SERVICE_URL` only when a compatible local voice service already exists on the target. This solution does not automatically install a voice service.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Image archive or tokenizer verification failed | Re-run Step 1 with network access so the model and image archives are downloaded and verified again. |
| Docker image tag is missing after load | Confirm the device is RK3576 arm64 and re-run Step 1 to reload the image archive. |
| RKNN library error | Check `/usr/lib/librknnrt.so` on the target and verify it is readable by Docker. |
| Port 18768 is busy | Stop the service using port 18768 on the device, then retry deployment. |
| Dashboard does not open | Check the target IP and confirm `docker compose ps` reports the workbench container as healthy. |

## Step 2: Open the Workbench {#verify type=web_dashboard required=true config=devices/dashboard.yaml}

Open the deployed web workbench and submit a request with candidate commands. A healthy page and a JSON decision response verify that the container, model, tokenizer, and RKNN backend are reachable.

### Deployment Complete

#### HTTP check

Open `http://<device-ip>:18768/api/health` and confirm the service reports healthy, or test `POST /api/decide` directly:

```bash
curl -sS -X POST http://<device-ip>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Health check is not ready | Wait for the model to load, then inspect `docker logs edge-command-workbench`. |
| Voice button is unavailable | Leave voice disabled or provide an existing compatible `VOICE_SERVICE_URL`; this preset does not install ASR. |
