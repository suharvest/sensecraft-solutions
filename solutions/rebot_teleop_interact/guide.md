## Preset: Physical Teleop & Motion Demo {#default}

Deploy the browser teleop and motion replay workbench on a Linux host so you can record, replay, and loop motions on a reBot B601-DM right after plugging in the cables.

| Device | Purpose |
|---|---|
| reBot B601-DM | Follower arm; replays and loops saved motions once powered and connected via USB |
| reBot Arm 102 / PiPER Mate (Optional) | Leader arm; unlocks live hands-on teleoperation and motion recording |
| Linux Host (reComputer J40 / J30 / RK3588 / RK3576 / R11 or generic Linux) | Runs the workbench service and serves the browser console |

## Step 1: Deploy Teleop Service {#teleop_service type=docker_deploy required=true config=devices/teleop_service.yaml}

Start the robot arm workbench service on port 5000 of your Linux host.

### Prerequisites

- Docker installed on the target Linux host with at least 2 GB of free disk space.
- Internet access on first deploy to download base layers and build the service.

### Wiring

1. Connect the 24 V power supply to the reBot B601-DM and clear the workspace around the arm.
2. Plug the follower arm USB cable into the Linux host.
3. If you want live teleoperation or recording, power on the reBot Arm 102 / PiPER Mate leader arm and plug its USB cable into the host as well.

> You can skip the leader arm when only replaying motions, and plug it in later at any time.

### Target {#local type=local config=devices/teleop_service.yaml}

### Target {#edge_host type=remote device_name="Linux Host" config=devices/teleop_service.yaml default=true}

### Troubleshooting

| Issue | Action |
|---|---|
| Page stays on "Waiting for follower" | Check that 24 V power is switched on and the USB cable is firmly plugged in. USB alone will not bring the arm online. |
| Teleop button stays disabled with leader plugged in | Wait 2 seconds or check `docker logs rebot-teleop-interact` to confirm the host sees the leader USB device. |
| Port 5000 already in use | Change the **Web Console Port** input in Step 1 (for example to `5050`) and redeploy. |

## Step 2: Open Workbench {#verify_workbench type=web_dashboard verify=true required=true config=devices/verify_workbench.yaml}

Open the web workbench, confirm the arm shows "Standby", and test recording or playback.

### What to check

1. The top status pill reads **Standby** and the follower indicator is green.
2. The left panel shows live angles for all 7 axes and switches cleanly between degrees (`°`) and radians (`rad`).
3. If the leader arm is attached, press `R` to record a short movement, press `Space` to stop, and click preview in the top bar.
4. Open **Device & Settings** in the top right to configure boot auto-play, home and relax the motors, or release the USB connection.

### Troubleshooting

| Issue | Action |
|---|---|
| Page does not load | Run `docker ps` on the host to verify `rebot-teleop-interact` is running and port 5000 is reachable. |
| Arm stops in "E-Stop Locked" | Check that the workspace is clear, then click unlock to return to standby. |
| Another program says the USB port is busy | Open **Device & Settings** and click **Release Hardware Serial**, then reclaim it when finished. |

### Deployment Complete

Your reBot B601-DM workbench is ready. You can record new motions, chain saved motions into loops, or enable boot auto-play for unattended demos.

#### Keyboard Shortcuts

- `Esc`: emergency stop at any time
- `Space`: stop active playback, or stop and save recording
- `R`: start or stop recording (leader arm required)
- `T`: toggle master-slave teleoperation (leader arm required)

#### Program Access

Any program on the same LAN can query live state or release the USB link:

```bash
curl http://<host>:5000/api/state
curl http://<host>:5000/api/actions
curl -X POST http://<host>:5000/api/hardware/release
```

#### Links

- Source repository and advanced options: [rebot-teleop-interact](https://github.com/Love4yzp/rebot-teleop-interact)
