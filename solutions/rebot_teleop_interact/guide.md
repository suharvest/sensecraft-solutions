## Preset: Physical Teleop & Motion Workbench {#default}

Deploy the standby-first teleoperation, recording, looped playlist playback, and serial handoff workbench on a Linux host connected to a **reBot B601-DM**.

| Device | Purpose |
|---|---|
| reBot B601-DM | 7-axis follower robotic arm (6 joints + parallel gripper) over USB-CAN |
| reBot Arm 102 / PiPER Mate (Optional) | Physical UART leader arm over CH340 USB serial for live teleop and recording |
| Linux Host (reComputer J40 / J30 / RK3588 / RK3576 / R11 / generic Linux) | Runs the Docker container serving the web console, REST API, and 10 Hz WebSocket stream |

## Step 1: Deploy Teleop Workbench {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

Build and start the `rebot-teleop-interact` container with live USB serial pass-through on port 5000.

### Prerequisites

- Docker 20+ and Docker Compose v2 installed on the target Linux host, with at least 2 GB free disk space.
- Internet access on first deployment to fetch base container layers and build the frontend/backend from GitHub.
- Confirm host USB serial character device major numbers with `ls -l /dev/ttyUSB* /dev/ttyACM*` (defaults cover major `166` CDC ACM, `188` CH340, and `170` CH343).

### Wiring

1. Connect the **24 V DC power supply** to the **reBot B601-DM** follower arm and verify the workspace around the arm is clear.
2. Plug the follower arm's **USB-CAN adapter** into a USB port on the Linux host (typically `/dev/ttyACM0` or `/dev/ttyCH343USB0`).
3. *(Optional)* If you plan to use physical master-slave teleoperation or record new actions, power on the **reBot Arm 102 / PiPER Mate** leader arm and plug its CH340 USB cable into the host (typically `/dev/ttyUSB0`).

> You can skip the leader arm during exhibition playback — the workbench operates cleanly with only the follower arm connected, and supports hot-plugging the leader arm at any time.

### Target {#local type=local config=devices/teleop_service.yaml}

### Target {#edge_host type=remote device_name="Linux Host" config=devices/teleop_service.yaml default=true}

### Troubleshooting

| Symptom | Fix |
|---|---|
| Container stays `offline` after deploy | Confirm 24 V motor power is ON and the USB-CAN cable is seated. USB power alone intentionally keeps the arm offline to prevent unsafe zero-pose snaps. |
| Leader arm plugged in but teleop button stays disabled | Check `docker logs rebot-teleop-interact` for CH340 probe output and confirm host char major `188` is permitted. |
| Port `5000` already in use | Change the **Web Console Port** parameter in Step 1 (for example to `5050`) and redeploy. |

## Step 2: Open Teleop Workbench {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

Open the web workbench, confirm live 7-axis joint readings in `standby`, and verify E-Stop and playback response.

### What to check

1. The top status chip shows **Standby (`待机就绪`)** with the **Follower (`从臂`)** pill lit green (and **Leader (`主臂`)** lit if connected).
2. The left telemetry panel displays finite angle readings in degrees (`°`) for `J1`–`J6` and `GRIP`, and switches cleanly to `rad`.
3. Press **Device & Settings (`设备与设置`)** in the header to verify maintenance controls (home-disable, motor recovery, serial release, boot auto-play, and guarded safety toggle).
4. If the leader arm is connected, press `R` (or click **Start Recording**) to capture a short motion, press `Space` to stop, and test **Instant Preview** or **Discard** in the post-record review bar.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Page cannot be reached | Confirm the container is healthy with `docker ps --filter name=rebot-teleop-interact` and check firewall rules on port `5000`. |
| Arm locks in `paused` during motion | A joint jump or safety threshold tripped — inspect the error banner, verify workspace clearance, and click **Confirm Safe, Return to Standby** to unlock. |
| External program reports serial port busy | Open **Device & Settings** and click **Release Hardware Serial** (or configure `recordings/external_modes.json` for automatic handoff). |

### Deployment Complete

Your reBot B601-DM teleop and motion workbench is now online.

#### Keyboard Shortcuts

- `Esc` — Emergency stop (locks arm in place during any active motion or recovery)
- `Space` — Stop active playback, or stop and save active recording
- `R` — Start / stop recording (when leader and follower arms are both online)
- `T` — Toggle master-slave teleoperation (smoothly aligns before following)

#### Integrate with External Systems

Poll live arm state or trigger recorded actions from any client on the same LAN:

```bash
# Read current mode, safety status, playback loop count, and 7-axis joint angles
curl http://<host>:5000/api/state

# List recorded actions
curl http://<host>:5000/api/actions

# Release serial port safely (homes arm, verifies 6 joints, disables torque, closes USB)
curl -X POST http://<host>:5000/api/hardware/release
```

#### Next Steps

- Source repository and external-mode handoff contract: [rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
- To import existing LeRobot JSON recordings into the workbench, run `scripts/import_lerobot_recordings.py` from the repository.
