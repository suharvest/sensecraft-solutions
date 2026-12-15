## Preset: Physical Teleop & Motion Demo {#default}

Deploy the browser teleoperation and motion playback workbench on a Linux host. Connect power and USB, open the console, and start recording, chaining, and looping motions on your reBot B601-DM right away.

| Device | Purpose |
|---|---|
| reBot B601-DM | Follower arm for replaying and looping saved motions once powered and connected via USB |
| reBot Arm 102 / PiPER Mate (Optional) | Physical leader arm that unlocks live hands-on teleoperation and motion recording |
| Linux Host (reComputer J40 / J30 / RK3588 / RK3576 / R11 or generic Linux) | Runs the workbench service and serves the browser console across your LAN |

## Step 1: Deploy Teleop Service {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

Start the robot arm console container on your target Linux host, serving the web UI and local APIs on port 5000 by default.

### Prerequisites

- Docker installed on the target Linux host with at least 2 GB of free disk space.
- Internet access on first deployment to pull base layers and build the service.

### Wiring

1. Clear the workspace around the arm and connect the 24 V DC power supply to the reBot B601-DM.
2. Plug the follower arm USB cable into the Linux host.
3. If you want live teleoperation or motion recording, power on the reBot Arm 102 / PiPER Mate leader arm and plug its USB cable into the host as well.

> You can skip the leader arm when only replaying motions, and plug it in later at any time for automatic detection.

### Target {#local type=local config=devices/teleop_service.yaml}

### Target {#edge_host type=remote device_name="Linux Host" config=devices/teleop_service.yaml default=true}

### Troubleshooting

| Issue | Action |
|---|---|
| Page stays waiting for the follower arm | Verify the 24 V power switch is on and the USB cable is firmly seated. USB alone will not bring the arm online. |
| Teleop controls stay disabled with leader plugged in | Wait 2 seconds for auto-detection, or run `docker logs rebot-teleop-interact` to verify the host detected the leader serial port. |
| Port 5000 is already in use | Change the **Web Console Port** setting in Step 1 (for example to `5050`) and redeploy. |

## Step 2: Open Workbench {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

Open the browser console, confirm the arm enters **Standby**, and run a quick check.

### What to check

1. The top status pill shows **Standby** and the follower indicator is green.
2. The left telemetry panel streams live angles for all 7 axes and toggles cleanly between degrees (`°`) and radians (`rad`).
3. If the leader arm is attached, press `R` to record a short motion, press `Space` to stop, and preview the take from the top bar.
4. Open **Device & Settings** in the top right to review boot auto-play ordering, one-click park-to-rest homing, and hardware port handoff.

### Troubleshooting

| Issue | Action |
|---|---|
| Console page does not load | Run `docker ps` on the host to verify `rebot-teleop-interact` is running and port 5000 is open in the firewall. |
| Arm is locked in E-Stop | Confirm the area around the arm is clear, then confirm safety in the console to return to standby. |
| Another program reports the USB port is busy | Open **Device & Settings** and release the hardware serial port, then reclaim it once the external task finishes. |

### Deployment Complete

Your reBot B601-DM workbench is ready. Record new motions by hand, chain clips into continuous loops, or configure unattended boot auto-play for exhibitions.

#### Keyboard Shortcuts

| Key | Action |
|---|---|
| `Esc` | Trigger emergency stop and lock the arm in place immediately |
| `Space` | Stop active playback, or stop and save the current recording |
| `R` | Start or stop motion recording (leader arm required) |
| `T` | Start or stop live master-slave teleoperation (leader arm required) |

#### Local API Examples

Any application on the same network can query live state, list saved motions, or request hardware release:

```bash
curl http://<host>:5000/api/state
curl http://<host>:5000/api/actions
curl -X POST http://<host>:5000/api/hardware/release
```

#### Links

- Source repository and advanced configuration: [rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
