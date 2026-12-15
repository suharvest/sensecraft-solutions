## What This Capability Does

This technical demonstration turns a **reBot B601-DM** 7-axis robotic arm into a plug-and-play physical teleoperation, motion recording, and show-loop playback station that runs on any Linux host with Docker — no camera, no URDF setup, and no hand-eye calibration required.

Unlike camera-first grasping stacks, the service boots cleanly into an **offline → standby** state machine even before USB cables are attached. As soon as the follower arm powers on and answers real CAN motor status queries, the workbench comes online in **standby** (holding its measured pose to prevent sudden jumps). From there, operators or upstream systems can immediately run recorded motions, loop multi-action playlists on a booth display, or hot-plug an optional **reBot Arm 102 (PiPER Mate)** leader arm to unlock 30 Hz physical master-slave teleoperation and recording.

When the same physical arm needs to be shared with heavier vision or voice demos (such as RGB-D grasping or hand-eye calibration), a declarative **external-mode handoff** safely homes the arm, verifies all 6 arm joints before disabling torque, closes the serial ports, launches the external workload, and reclaims the arm only after the external service is confirmed stopped.

## Core Value

- **Zero-calibration, follower-only playback** — Run single actions, loops, or ordered multi-action playlists with only the follower arm connected; no leader arm is required for booth or unattended demonstrations.
- **Hot-plug master-slave teleoperation & recording** — Plug in the optional CH340 leader arm at any time to unlock 30 Hz joint-space following and recording; unplugging the leader during playback causes zero interruption.
- **Full-mode physical safety gate** — Every motion mode passes through 7-axis soft limits, velocity slew capping, spike auto-pause, and non-finite joint rejection. Emergency stop (`Esc` or the header E-Stop control) locks the arm in place until explicitly cleared.
- **Exhibition-ready web workbench** — Provides live degree/radian telemetry with soft-limit proximity alerts, leader-follower alignment delta preview, keyboard shortcuts (`Esc` / `Space` / `R` / `T`), post-record quick review, and a slide-over device drawer for maintenance and boot auto-play configuration.
- **Safe serial handoff for multi-demo hosts** — Exposes both an atomic `release` / `claim` API and a server-side external-mode plugin contract (`webhook` or native `command`) so multiple robotics demos can share one physical arm without port races.

## Integration Scenarios

| Scenario | How to Use It |
|---|---|
| **Exhibition & booth show-loop** | Record a sequence of gestures with the leader arm, unplug the leader, and configure unattended cold-boot looping with countdown and one-click action switching. |
| **Shared physical arm across multiple demos** | Keep this workbench as the default standby/teleop layer, then hand off serial ownership via webhook or REST API when launching voice grasping or calibration demos. |
| **Upstream automation & telemetry consumers** | Subscribe to the 10 Hz WebSocket state stream or poll the state JSON to build digital twins, safety monitors, or scripted show controllers. |
| **Offline UI & API integration testing** | Enable software mock mode (`REBOT_MOCK=1`) on any Linux host to develop downstream integrations before connecting physical hardware. |

## Output Interfaces & Usage Notes

### Delivered Capabilities & Interfaces

- **Interactive Web Console (`GET http://<host>:5000/`)** — Responsive browser interface for desktop, tablet, and mobile control of teleop, recording, queued playback, device maintenance, and E-Stop.
- **Live Arm State JSON (`GET http://<host>:5000/api/state`)** — Structured snapshot of controller mode, USB port status, torque state, safety gate, playback progress and loop count, and 7-axis joint positions.
- **10 Hz Real-Time State Stream (`WS ws://<host>:5000/ws`)** — Continuous state feed for multi-browser synchronization and external monitoring clients.
- **Action Playback & Hardware Handoff API (`GET /api/actions`, `POST /api/actions/{id}/play`, `POST /api/hardware/release`)** — Programmatic triggers for motion replay and safe serial port handoff.

### Usage Notes

- **Hardware scope**: Designed specifically for **reBot B601-DM** (Damiao motors over HDSC CDC / CH343 USB-CAN) and the optional **reBot Arm 102 / PiPER Mate** leader arm (CH340 UART).
- **24 V power check before online**: If only the USB bridge is plugged in while 24 V motor power is off, the service intentionally stays in `offline` rather than commanding a blind zero-pose snap.
- **Supported Linux hosts**: Runs via Docker on **reComputer J40**, **reComputer J30**, **reComputer RK3588**, **reComputer RK3576**, **reComputer R11**, or any generic x86_64 / ARM64 Linux host with USB access.
- **On-site supervision**: Always keep the physical workspace clear before triggering playback, teleoperation, homing, or motor recovery.
