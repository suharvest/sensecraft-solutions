## Preset: Physical Teleop & Motion Demo {#default}

Deploy the lightweight browser workbench on a Linux host for physical teleoperation, motion recording, and looped playback on reBot B601-DM.

| Device | Role |
|---|---|
| reBot B601-DM | 7-axis follower arm (24 V DC + USB-CAN) for executing built-in and recorded motions |
| Star Arm 102 / reBot Arm 102 (Optional) | Physical leader arm (CH340 USB) that unlocks hands-on teleoperation and recording |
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
3. If you want live teleoperation or motion recording, power on the Star Arm 102 leader arm and plug its USB cable into the host as well.

> You can skip Star Arm 102 when only replaying built-in or saved motions, and plug it in later at any time for automatic detection.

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
| reSpeaker XVF3800 or reSpeaker Flex + Speaker | Far-field hardware-AEC microphone array and speaker for voice commands and replies |
| Star Arm 102 / reBot Arm 102 (Optional) | Optional physical leader arm for recording custom motions |
| reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) | Runs the arm console, local speech engine, and voice director on one box |

## Step 1: Deploy Voice & Arm Stack {#deploy_voice_respeaker type=docker_deploy required=true config=devices/voice_respeaker_j40.yaml}

Start the arm console, local speech service, and voice director on reComputer J40 or reComputer RK3588.

### Prerequisites

- Docker and Docker Compose v2 installed with at least 10 GB free disk space (first boot downloads ~3–4 GB of local speech models; takes ~10–15 minutes).
- **reComputer J40**: requires **JetPack 6.2 (L4T R36)** and `nvidia-container-toolkit`.
- **reComputer RK3588**: requires 16 GB RAM and the RKNN NPU driver (`/dev/rknpu`).
- Users in mainland China can keep the default `HF_ENDPOINT=https://hf-mirror.com` mirror; users outside China can set `https://huggingface.co`.
- Replace the default tokens (`REBOT_TRIGGER_TOKEN`, `REBOT_ADMIN_TOKEN`, `OVS_CONTROL_API_KEY`) with random strings when deploying on a shared LAN.

### Wiring

1. Wire an accessible physical 24 V emergency stop switch in series with the reBot B601-DM power supply and clear the workspace.
2. Connect the reBot B601-DM USB-CAN cable to the edge host (pinning `/dev/serial/by-id/...` is recommended).
3. Connect the reSpeaker XVF3800 or reSpeaker Flex USB microphone array and a speaker to the same host (plug the speaker into reSpeaker's 3.5 mm output when available so hardware AEC receives the playback reference).
4. Optionally connect Star Arm 102 only when recording new motions.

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

Open the arm console, confirm built-in motions are loaded, and test voice wake, trigger, and stop with E-Stop in reach.

### What to check

1. Confirm the console at `http://<device-ip>:5000` shows **Standby** and lists the five built-in safe actions (`wave`, `nod`, `dance`, `clap`, `lift`).
2. Wait until all three containers (`rebot-teleop-interact`, `rebot-showroom-speech`, `rebot-showroom-director`) report healthy (`docker ps` on the host).
3. With the workspace clear and physical E-Stop at hand, say **`Hello robot`** (or your configured secondary wake word), wait for the confirmation chime, then say **`wave`**.
4. During a longer action such as **`dance`**, say **`stop`** and verify the arm halts and holds position immediately.

### Troubleshooting

| Issue | Action |
|---|---|
| Spoken command is recognized but the arm does not move | Confirm the opening line in the workbench does not contain any trigger or stop word, and wait 10 seconds for automatic catalog sync. |
| Want to record a new voice-triggered motion | Switch **Star Arm 102 Leader Mode** to Auto-detect, record the action in the workbench, assign a unique `key` and trigger phrases, then switch leader mode back to Disabled for exhibition. |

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
| Reachy Mini Lite | Wired USB desktop robot providing built-in XVF3800 audio and synchronized head/antenna motions |
| reSpeaker XVF3800 or reSpeaker Flex (Optional) | Optional external AEC mic + speaker when keeping Reachy's camera/media pipeline active |
| Star Arm 102 / reBot Arm 102 (Optional) | Optional physical leader arm for recording custom motions |
| reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) | Runs the arm console, speech service, Reachy daemon, and voice director on one box |

## Step 1: Deploy Voice, Arm & Reachy Mini Stack {#deploy_voice_reachy type=docker_deploy required=true config=devices/voice_reachy_j40.yaml}

Start the arm workbench, local speech service, Reachy Mini daemon, and voice director on reComputer J40 or reComputer RK3588.

### Prerequisites

- Docker and Docker Compose v2 installed with at least 10 GB free disk space (first boot downloads ~3–4 GB of local speech models; takes ~10–15 minutes).
- **reComputer J40**: requires **JetPack 6.2 (L4T R36)** and `nvidia-container-toolkit`.
- **reComputer RK3588**: requires 16 GB RAM and `/dev/rknpu`.
- Place Reachy Mini Lite cleanly outside the reBot B601-DM reach envelope and measure the horizontal angle (`ARM_AZIMUTH_DEG`, positive = left of Reachy, negative = right).
- Keep the default `HF_ENDPOINT=https://hf-mirror.com` in mainland China, or change to `https://huggingface.co` outside China.

### Wiring

1. Wire an accessible physical 24 V emergency stop switch in series with the reBot B601-DM supply and clear the full motion envelope.
2. Connect the reBot B601-DM USB-CAN cable and the wired Reachy Mini Lite USB cable to the edge host, and record their stable `/dev/serial/by-id/...` paths to prevent serial port collisions.
3. For the simplest wiring, use Reachy Mini's built-in microphone and speaker (`Audio Wiring Mode = Use Reachy Mini built-in mic & speaker`, default). Only connect an external reSpeaker + speaker if you switch to external audio mode to keep Reachy's camera pipeline active.
4. Optionally connect Star Arm 102 only when recording new motions.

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
| Audio device busy on Reachy Mini | Confirm **Audio Wiring Mode** is set to built-in audio (`--no-media --no-nfc`) so `reachy-daemon` releases `Reachy Mini Audio` to the voice director. |
| Reachy Mini and follower arm grab the wrong serial port | Pin both **Follower Arm Serial Port** and **Reachy Mini Serial Port** to their `/dev/serial/by-id/...` paths and run `cd ~/rebot-teleop-interact-voice && docker compose up -d`. |
| Reachy turns the wrong direction during arm motion | Adjust **Arm Direction Relative to Reachy (deg)** (positive = left, negative = right) and apply with `cd ~/rebot-teleop-interact-voice && docker compose up -d director`. |
| `iptables -t raw: Table does not exist` when starting containers on reComputer J40 | Ubuntu 22.04 with `docker.io` 28+/29.x hits missing `iptable_raw` on Jetson L4T 5.15 kernels. Add `Environment="DOCKER_INSECURE_NO_IPTABLES_RAW=1"` in a systemd drop-in for `docker.service`, then run `sudo systemctl daemon-reload && sudo systemctl restart docker`. |

## Step 2: Verify Workbench, Voice & Reachy Mini {#verify_voice_reachy type=web_dashboard verify=true required=true config=devices/verify_voice_reachy.yaml}

Open the arm console, confirm all four services are healthy, and test a full voice-triggered arm and Reachy Mini interaction.

### What to check

1. Confirm `http://<device-ip>:5000` shows **Standby** with the five built-in motions loaded.
2. Confirm all four containers (`rebot-teleop-interact`, `rebot-showroom-speech`, `rebot-reachy-daemon`, `rebot-showroom-director`) report healthy (`docker ps` on the host).
3. With the workspace clear and physical E-Stop at hand, say **`Hello robot`** (or your configured secondary wake word), then say **`wave`** or **`dance`**.
4. Verify that the arm performs the motion smoothly, Reachy Mini turns toward the arm during execution and centers afterward, and saying **`stop`** halts the arm immediately.

### Troubleshooting

| Issue | Action |
|---|---|
| Reachy Mini stays idle while the arm moves | Check `cd ~/rebot-teleop-interact-voice && docker compose logs reachy-daemon` to verify the USB serial port and motor enable state. |
| Voice commands do not match after adding a custom motion | Ensure the new action's opening line contains no trigger or stop phrase and wait 10 seconds for catalog sync. |

### Deployment Complete

Your interactive reBot B601-DM and Reachy Mini Lite booth is ready. Use the web console on port 5000 to manage motions and voice phrases, and always keep the physical 24 V emergency stop within reach.
