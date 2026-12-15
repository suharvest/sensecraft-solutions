## What This Capability Does

Move the leader arm by hand once and the reBot B601-DM follows along and saves the motion. After that you do not need the leader arm: open the web page on a phone, tablet, or laptop to replay a single motion, chain several motions into a loop, or let the arm start its own show automatically on boot.

Everything runs on a Linux host. Plug in power and USB, open the page, and start operating right away without writing code.

## What You Get

- Direct hands-on recording: plug in the leader arm, press `R` to record and `Space` to stop, preview the take immediately, or discard and redo it.
- One-click browser playback and playlists: trigger any saved motion from a browser, check multiple motions to chain them in order, and switch motions live without stopping the show.
- Unattended boot loop: pick the motions you want for a booth display and set a countdown; the arm begins looping as soon as it comes online, with a one-click cancel button.
- Clear E-Stop and park-to-rest: press `Esc` or the red header button to freeze the arm in place at any moment, and use the side drawer to home and relax the motors at the end of the day.

## Integration Scenarios

| Scenario | How It Works |
|---|---|
| Booth and exhibition demos | Record a few gestures ahead of time, bring only the follower arm to the booth, and let it loop on power-up while staff switch actions from a tablet. |
| Fast motion teaching | Plug in the leader arm and guide it through a trajectory by hand to build a reusable motion library in minutes. |
| Connecting your own apps | Read live 7-axis joint positions, trigger saved motions over HTTP, or release the USB connection cleanly when another program needs the arm. |

## Usage Notes

- Hardware: one reBot B601-DM arm (24 V power) and a Linux host with Docker, such as reComputer J40, reComputer J30, reComputer RK3588, reComputer RK3576, reComputer R11, or a generic Linux host. Connect the optional reBot Arm 102 (PiPER Mate) leader arm when you want to teleoperate or record new motions.
- Power first: switch on the 24 V supply before operating. If only USB is plugged in, the page stays offline and will not move the arm.
- Clear workspace: make sure the area around the arm is clear before starting playback, teleoperation, or homing.
- Program access: port 5000 serves the web console, live state JSON, 10 Hz WebSocket updates, and motion trigger endpoints.
