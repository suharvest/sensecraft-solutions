## Preset: Physical Teleop & Motion Demo {#default}

Deploy the lightweight browser workbench on a Linux host for physical teleoperation, motion recording, and looped playback on reBot B601-DM.

| Device | Role |
|---|---|
| reBot B601-DM | 7-axis follower arm (24 V DC + USB-CAN) for executing built-in and recorded motions |
| Star Arm 102 / reBot Arm 102 | Physical leader arm (CH340 USB) for hands-on live teleoperation and motion recording |
| Linux Host (reComputer J40 / reComputer RK3588 / generic Linux) | Runs the single-container workbench and serves the LAN browser UI |

## Step 1: Deploy Teleop Service {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

Start the single-container arm workbench on your Linux host, serving the web UI and local APIs on port 5000.

### Prerequisites

- Docker and Docker Compose v2 installed on the target Linux host with at least 2 GB of free disk space.
- Internet access on first deployment to pull the prebuilt container image.
- Default SSH credentials for your host (for reComputer hosts, default username is `recomputer` or `seeed` depending on the OS image).

### Wiring

1. Clear the workspace around the arm and connect the 24 V DC power supply (with an accessible physical E-Stop switch) to the reBot B601-DM.
2. Plug the follower arm USB-CAN cable into the Linux host.
3. Power on the Star Arm 102 leader arm and connect its USB cable to the host for live teleoperation and custom motion recording.

> If you unplug Star Arm 102 temporarily during unattended playback, the follower arm continues to replay built-in and saved motions and auto-detects the leader again once reconnected.

### Target {#local type=local config=devices/teleop_service.yaml}

Deploy directly on this Linux host.

### Target {#edge_host type=remote device_name="Linux Host" config=devices/teleop_service.yaml default=true}

Deploy over SSH to a remote Linux host.

### Troubleshooting

| Issue | Action |
|---|---|
| Page stays waiting for the follower arm | Verify the 24 V power switch is on and the USB cable is firmly seated. USB alone will not bring the arm online. |
| Teleop controls stay disabled with Star Arm 102 plugged in | Wait 2 seconds for auto-detection, or run `cd ~/rebot-teleop-interact && docker compose logs` to confirm the host detected the leader serial port. |
| Port 5000 is already in use | Change **Web Console Port** in Step 1 (for example to `5050`) and redeploy. |

## Step 2: Open Workbench {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

Open the browser console, confirm the arm enters Standby, and run a quick functional check.

### What to check

1. The top status pill shows **Standby** and the follower indicator is green.
2. The telemetry panel streams live angles for all 7 axes and switches cleanly between degrees (`°`) and radians (`rad`).
3. Play one built-in safe action (such as `wave` or `nod`) with the workspace clear, or press `R` with Star Arm 102 connected to record a short clip and press `Space` to stop.
4. Open **Device & Settings** to review boot auto-play ordering, park-to-rest homing, and hardware port handoff.

### Troubleshooting

| Issue | Action |
|---|---|
| Console page does not load | Run `docker ps` on the host to verify `rebot-teleop-interact` is running and port 5000 is reachable. |
| Arm is locked in E-Stop | Confirm the area around the arm is clear, then confirm safety in the console to return to Standby. |
| Another program reports the USB port is busy | Open **Device & Settings**, release the hardware serial port, and reclaim it once the external task finishes. |

### Deployment Complete

Your reBot B601-DM workbench is ready. Replay built-in motions, record new trajectories with Star Arm 102, or enable unattended boot auto-play.

#### Keyboard Shortcuts

| Key | Action |
|---|---|
| `Esc` | Trigger emergency stop and lock the arm in place immediately |
| `Space` | Stop active playback, or stop and save the current recording |
| `R` | Start or stop motion recording (Star Arm 102 required) |
| `T` | Start or stop live master-slave teleoperation (Star Arm 102 required) |

## Preset: Voice Control with reSpeaker {#voice_respeaker}

Deploy the arm workbench alongside local bilingual streaming ASR/TTS and the deterministic showroom voice director using a reSpeaker XVF3800 or reSpeaker Flex microphone array.

| Device | Role |
|---|---|
| reBot B601-DM | 7-axis follower arm executing built-in and recorded motions |
| Star Arm 102 / reBot Arm 102 | Physical leader arm for hands-on teaching and recording custom motions |
| reSpeaker XVF3800 or reSpeaker Flex + Speaker | Far-field hardware-AEC microphone array and speaker for voice commands and replies |
| reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) | Runs the arm console, local speech engine, and voice director on one box |

## Step 1: Deploy Voice & Arm Stack {#deploy_voice_respeaker type=docker_deploy required=true config=devices/voice_respeaker_j40.yaml}

Start the arm console, local speech service, and voice director on reComputer J40 or reComputer RK3588.

### Prerequisites

- Docker and Docker Compose v2 installed with at least 10 GB free disk space for action-only mode (first boot downloads ~3–4 GB of local speech models; takes ~10–15 minutes). When enabling the optional J40 **Local AI Dialogue (`local-llm`, `Qwen3.5-4B` on `:8622`)**, reserve at least 20 GB free disk space and expect up to ~15 minutes for the first engine download (`mem_limit: 6g`, verified with ~2.9 GiB host headroom alongside speech, director, and arm services).
- **reComputer J40**: requires **JetPack 6.2 (L4T R36)** and `nvidia-container-toolkit`.
- **reComputer RK3588**: requires 16 GB RAM and the RKNN NPU driver (`/dev/rknpu`).
- Users in mainland China can keep the default `HF_ENDPOINT=https://hf-mirror.com` mirror; users outside China can set `https://huggingface.co`.
- Leave `REBOT_ADMIN_TOKEN` blank to set the `:5000` arm workbench admin password directly in your browser on first visit. Leave `OVS_CONTROL_API_KEY` blank for passwordless LAN access to the `:18000` voice console (set a key only if you want Bearer auth on `:18000` write APIs). Single-box pairing works out of the box and can be rotated or re-paired in the web UI anytime.

### Wiring

1. Wire an accessible physical 24 V emergency stop switch in series with the reBot B601-DM power supply and clear the workspace.
2. Connect the reBot B601-DM USB-CAN cable to the edge host (pinning `/dev/serial/by-id/...` is recommended).
3. Connect the reSpeaker XVF3800 or reSpeaker Flex USB microphone array and a speaker to the same host (plug the speaker into reSpeaker's 3.5 mm output when available so hardware AEC receives the playback reference).
4. Power on and connect the Star Arm 102 leader arm over USB (switch **Star Arm 102 Leader Mode** to Auto-detect when recording new motions, and switch back to Disabled during public demos to prevent accidental bumps).

### Target {#voice_respeaker_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/voice_respeaker_j40.yaml default=true}

Deploy over SSH to a reComputer J40 running JetPack 6.2.

### Target {#voice_respeaker_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/voice_respeaker_j40.yaml}

Deploy directly on this reComputer J40 running JetPack 6.2.

### Target {#voice_respeaker_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_respeaker_rk3588.yaml}

Deploy over SSH to a reComputer RK3588 (16 GB) with RKNN NPU acceleration.

### Target {#voice_respeaker_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_respeaker_rk3588.yaml}

Deploy directly on this reComputer RK3588 (16 GB).

### Troubleshooting

| Issue | Action |
|---|---|
| Speech container takes several minutes to become healthy | First boot downloads and caches ~3–4 GB of local speech models. Check progress with `cd ~/rebot-teleop-interact-voice && docker compose logs -f speech`. |
| Wake word or commands are not heard | Check the detected audio card with `arecord -l` and set **Microphone Audio Device** and **Speaker Audio Device** explicitly, then redeploy or run `cd ~/rebot-teleop-interact-voice && docker compose up -d director`. |
| NVIDIA runtime error on reComputer J40 | Confirm `head -n 1 /etc/nv_tegra_release` reports `R36` (JetPack 6.2) and install `nvidia-container-toolkit`. |
| `iptables -t raw: Table does not exist` when starting containers on reComputer J40 | Ubuntu 22.04 with `docker.io` 28+/29.x hits missing `iptable_raw` on Jetson L4T 5.15 kernels. Add `Environment="DOCKER_INSECURE_NO_IPTABLES_RAW=1"` in a systemd drop-in for `docker.service`, then run `sudo systemctl daemon-reload && sudo systemctl restart docker`. |
| NPU error on reComputer RK3588 | Confirm `/dev/rknpu` exists on the host before starting the stack. |

## Step 2: Verify Workbench & Voice Control {#verify_voice_respeaker type=web_dashboard verify=true required=true config=devices/verify_voice_respeaker.yaml}

Set the `:5000` arm admin password, open the passwordless `:18000` voice console, confirm built-in motions load, and test voice triggers.

### What to check

1. Open `http://<device-ip>:5000`, set your arm admin password on first visit, and confirm **Standby** with 5 built-in actions (`wave`, `nod`, `dance`, `clap`, `lift`).
2. Open `http://<device-ip>:18000` (passwordless on LAN by default) to confirm light/dark theme, zh/en switch, wake-word pill editor, speaker volume & sound-card selector, 3-tier noise presets (**Quiet / Normal / Noisy**), XVF3800 DOA lock, and optional **AI Dialogue** hot-config card. If J40 `local-llm` is enabled, wait until `curl -fsS http://127.0.0.1:8622/health` returns OK on the host before testing chat replies.
3. With the area clear and physical E-Stop at hand, say **`Hello robot`** then **`wave`**, watch live wake/ASR/routing events on `:18000`, and test **`stop`** mid-motion on **`dance`**.

### Troubleshooting

| Issue | Action |
|---|---|
| Spoken command is recognized but the arm does not move | Confirm the opening line in the workbench does not contain any trigger or stop word, and wait 10 seconds for automatic catalog sync. |
| Want to record a new voice-triggered motion | Switch **Star Arm 102 Leader Mode** to Auto-detect, record the action in the workbench, assign a unique `key` and trigger phrases, then switch leader mode back to Disabled for exhibition. |
| Forgot the `:5000` admin password (or rotating `:18000` API key) | Reset `:5000` without restarting: `docker exec rebot-teleop-interact python -m backend.auth_cli reset`, then refresh `:5000` to set a new password. Port `:18000` has no local browser password; if you set `OVS_CONTROL_API_KEY`, update it in your deploy config or `.env` and run `docker compose up -d director`. |
| Re-pairing or connecting a standalone / remote arm | On `:5000`, open **External Access** to generate an access code, then paste it into **Arm Pairing** on `:18000` to test and save—no CLI editing required. |

### Deployment Complete

Your voice-controlled reBot B601-DM showcase is ready. Keep the physical 24 V emergency stop accessible whenever visitors interact with the arm.

#### Built-In Safe Voice Commands

| Action Key | Default English Phrases | Default Opening Line |
|---|---|---|
| `wave` | `wave`, `say hello`, `wave hello` | `Nice to meet you!` |
| `nod` | `nod`, `take a bow` | `Right away!` |
| `dance` | `dance`, `dance for me` | `Watch me go!` |
| `clap` | `clap`, `applause`, `cheer up` | `Bravo!` |
| `lift` | `lift up`, `stretch`, `reach up` | `Here we go!` |

> Chinese action phrases are also preconfigured alongside the English phrases for bilingual booths.

## Preset: Voice & Motion Interaction with Reachy Mini {#voice_reachy}

Deploy the full interactive booth stack pairing reBot B601-DM with a wired Reachy Mini Lite so local bilingual voice commands drive the arm while Reachy looks toward the arm and responds expressively.

| Device | Role |
|---|---|
| reBot B601-DM | 7-axis follower arm executing built-in and recorded performances |
| Star Arm 102 / reBot Arm 102 | Physical leader arm for hands-on teaching and recording custom performances |
| Reachy Mini Lite | Wired USB desktop robot with built-in XVF3800 audio and synchronized head/antenna motions (no external reSpeaker needed) |
| reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) | Runs the arm console, speech service, Reachy daemon, and voice director on one box |

## Step 1: Deploy Voice, Arm & Reachy Mini Stack {#deploy_voice_reachy type=docker_deploy required=true config=devices/voice_reachy_j40.yaml}

Start the arm workbench, local speech service, Reachy Mini daemon, and voice director on reComputer J40 or reComputer RK3588.

### Prerequisites

- Docker and Docker Compose v2 installed with at least 10 GB free disk space for action-only mode (first boot downloads ~3–4 GB of local speech models; takes ~10–15 minutes). When enabling the optional J40 **Local AI Dialogue (`local-llm`, `Qwen3.5-4B` on `:8622`)**, reserve at least 20 GB free disk space and allow up to ~15 minutes for the first engine download (`mem_limit: 6g`).
- **reComputer J40**: requires **JetPack 6.2 (L4T R36)** and `nvidia-container-toolkit`.
- **reComputer RK3588**: requires 16 GB RAM and `/dev/rknpu`.
- Place Reachy Mini Lite cleanly outside the reBot B601-DM reach envelope and measure the horizontal angle (`ARM_AZIMUTH_DEG`, positive = left of Reachy, negative = right).
- Keep the default `HF_ENDPOINT=https://hf-mirror.com` in mainland China, or change to `https://huggingface.co` outside China.
- Leave `REBOT_ADMIN_TOKEN` blank to set the `:5000` arm workbench admin password in your browser on first visit. Leave `OVS_CONTROL_API_KEY` blank for passwordless LAN access to the `:18000` voice console (optional Bearer key only). Single-box pairing works out of the box and can be rotated or re-paired in the web UI anytime.

### Wiring

1. Wire an accessible physical 24 V emergency stop switch in series with the reBot B601-DM supply and clear the full motion envelope.
2. Connect the reBot B601-DM USB-CAN cable and the wired Reachy Mini Lite USB cable to the edge host, and record their stable `/dev/serial/by-id/...` paths to prevent serial port collisions.
3. Voice capture and replies use Reachy Mini Lite's built-in XVF3800 microphone and speaker directly—no separate reSpeaker or external speaker is needed.
4. Power on and connect the Star Arm 102 leader arm over USB (switch **Star Arm 102 Leader Mode** to Auto-detect when recording new motions, and switch back to Disabled during public demos to prevent accidental bumps).

### Target {#voice_reachy_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/voice_reachy_j40.yaml default=true}

Deploy over SSH to a reComputer J40 running JetPack 6.2.

### Target {#voice_reachy_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/voice_reachy_j40.yaml}

Deploy directly on this reComputer J40 running JetPack 6.2.

### Target {#voice_reachy_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_reachy_rk3588.yaml}

Deploy over SSH to a reComputer RK3588 (16 GB) with RKNN NPU acceleration.

### Target {#voice_reachy_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/voice_reachy_rk3588.yaml}

Deploy directly on this reComputer RK3588 (16 GB).

### Troubleshooting

| Issue | Action |
|---|---|
| Audio device busy on Reachy Mini | Ensure no host process or host-installed `reachy-mini-daemon` is holding `Reachy Mini Audio`; this stack launches the container with `--no-media --no-nfc` automatically so the voice director owns the built-in audio card. |
| Reachy Mini and follower arm grab the wrong serial port | Pin both **Follower Arm Serial Port** and **Reachy Mini Serial Port** to their `/dev/serial/by-id/...` paths and run `cd ~/rebot-teleop-interact-voice && docker compose up -d`. |
| Reachy turns the wrong direction during arm motion | Adjust **Arm Direction Relative to Reachy (deg)** (positive = left, negative = right) and apply with `cd ~/rebot-teleop-interact-voice && docker compose up -d director`. |
| `iptables -t raw: Table does not exist` when starting containers on reComputer J40 | Ubuntu 22.04 with `docker.io` 28+/29.x hits missing `iptable_raw` on Jetson L4T 5.15 kernels. Add `Environment="DOCKER_INSECURE_NO_IPTABLES_RAW=1"` in a systemd drop-in for `docker.service`, then run `sudo systemctl daemon-reload && sudo systemctl restart docker`. |

## Step 2: Verify Workbench, Voice & Reachy Mini {#verify_voice_reachy type=web_dashboard verify=true required=true config=devices/verify_voice_reachy.yaml}

Set the `:5000` arm admin password, open the passwordless `:18000` voice console, and test a voice-triggered arm and Reachy Mini interaction.

### What to check

1. Open `http://<device-ip>:5000` (set arm admin password on first visit) and confirm **Standby** with 5 built-in actions and all core containers healthy (`docker ps`: 4 containers, or 5 with J40 `local-llm`).
2. Open `http://<device-ip>:18000` (passwordless on LAN by default) to confirm theme/language controls, wake-word pill editor, volume/sound-card switch, 3-tier noise presets, XVF3800 DOA lock, and optional **AI Dialogue** hot-config card. If J40 `local-llm` is enabled, wait until `curl -fsS http://127.0.0.1:8622/health` returns OK on the host before testing chat replies.
3. With the area clear and physical E-Stop at hand, say **`Hello robot`** then **`wave`** or **`dance`**, watch live status on `:18000`, confirm Reachy turns and centers, and verify **`stop`** halts immediately.

### Troubleshooting

| Issue | Action |
|---|---|
| Reachy Mini stays idle while the arm moves | Check `cd ~/rebot-teleop-interact-voice && docker compose logs reachy-daemon` to verify the USB serial port and motor enable state. |
| Voice commands do not match after adding a custom motion | Ensure the new action's opening line contains no trigger or stop phrase and wait 10 seconds for catalog sync. |
| Forgot the `:5000` admin password (or rotating `:18000` API key) | Reset `:5000` without restarting: `docker exec rebot-teleop-interact python -m backend.auth_cli reset`, then refresh `:5000` to set a new password. Port `:18000` has no local browser password; if you set `OVS_CONTROL_API_KEY`, update it in your deploy config or `.env` and run `docker compose up -d director`. |
| Re-pairing or connecting a standalone / remote arm | On `:5000`, open **External Access** to generate an access code, then paste it into **Arm Pairing** on `:18000` to test and save—no CLI editing required. |

### Deployment Complete

Your interactive reBot B601-DM and Reachy Mini Lite booth is ready. Use the web console on port 5000 to manage motions and voice phrases, and always keep the physical 24 V emergency stop within reach.
