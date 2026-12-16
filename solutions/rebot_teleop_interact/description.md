## Overview

This solution provides a ready-to-run browser console for physical teleoperation, motion recording, and looped exhibition playback on the reBot B601-DM robotic arm. Connect power and USB to a Linux host, open the page on a phone, tablet, or laptop, and start operating right away without writing code.

When paired with a physical leader arm, guiding the leader by hand drives the follower arm in real time and saves trajectories to the motion library. After recording, the leader arm is no longer needed. Operators can replay single motions, chain multiple clips into a loop, or enable unattended boot auto-play straight from the browser.

### Interactive Walkthrough

The standby workbench brings 7-axis joint angles, leader-follower alignment delta, teleop controls, and the motion library into one screen. Checking multiple actions builds a playlist queue with total runtime and one-click single or looped playback.

![Standby workbench with 7-axis joint telemetry, leader-follower delta preview, and chained playlist queue](gallery/workbench-standby.png)

During playback, the main stage highlights the active step, elapsed time, and live loop count. Booth staff can tap any clip in the quick-switch bar at the bottom to transition smoothly to the next gesture without stopping first.

![Looped sequence playback with live step indicators, loop counter, and quick action switching](gallery/workbench-playback.png)

The slide-over **Device & Settings** drawer keeps routine maintenance and exhibition setup out of the way until needed. Operators can park and relax the arm at the end of the day, reorder boot auto-play clips with a custom start countdown, and test the full sequence in one click.

![Device and settings drawer with boot auto-play ordering, park-to-rest homing, and safety controls](gallery/workbench-drawer.png)

## Key Benefits

### Hands-On Teaching in Minutes

Attach the optional reBot Arm 102 (PiPER Mate) leader arm, press `T` to enter live following, or press `R` to record and `Space` to finish. Large angle differences between leader and follower align smoothly before motion starts, and every new take can be previewed immediately or discarded on the spot.

### Follower-Only Booth Loops from Any Browser

At an exhibition or showroom, only the follower arm and edge host need to be on site. Configure an ordered boot auto-play list with a startup countdown so the arm begins looping automatically after power-up. Any phone, tablet, or laptop on the same network stays in sync for live status monitoring and quick action switching.

### Always-Visible E-Stop and Built-In Guardrails

A red E-Stop button stays pinned to the top bar alongside the `Esc` shortcut to lock the arm in place at any moment. Seven-axis soft limits and sudden-jump protection remain active across all motion modes, and one-click slow homing relaxes the motors cleanly when wrapping up.

### Open Local Interfaces for Custom Integration

Port 5000 serves the web console alongside live JSON state queries, a 10 Hz WebSocket stream, and action trigger endpoints. When another application needs direct access to the arm, operators or scripts can release the hardware connection cleanly and reclaim it afterward.

## Typical Scenarios

| Scenario | How It Works |
|---|---|
| Trade shows and showrooms | Record greetings, nods, and hand-off motions ahead of time, enable boot auto-play, and bring only the follower arm on site while staff switch gestures from a tablet. |
| Education and rapid motion teaching | Guide the leader arm by hand to capture reusable motion clips in minutes while viewing live 7-axis joint angles and limit margins on screen. |
| Custom robotics integration | Poll live joint positions, trigger saved sequences over HTTP or WebSocket, and hand off control cleanly to external robotics workflows on the same host. |

## Usage Notes

| Item | Details |
|---|---|
| Hardware requirements | One reBot B601-DM follower arm (24 V DC power) and a Linux host with Docker, including reComputer J40, reComputer J30, reComputer RK3588, reComputer RK3576, reComputer R11, or a generic Linux host. Add the optional reBot Arm 102 (PiPER Mate) leader arm for live teleoperation and motion recording. |
| Power sequence | Turn on the 24 V arm power supply before operating. If only USB is connected without main power, the console stays offline and will not move the arm. |
| Workspace safety | Keep people and obstacles clear of the arm reach before starting teleoperation, playback, or homing, and keep E-Stop within reach. |
| Ports and APIs | Port 5000 serves the browser workbench, live state JSON, 10 Hz WebSocket updates, and motion trigger endpoints by default, and can be changed during deployment. |
