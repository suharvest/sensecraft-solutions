## What this solution does for you

Knowing how many free spaces a car park has usually means burying induction loops in every lane or fitting counters to the barriers. This solution uses the IP camera already at the entrance: after deployment you drag a counting line across the picture in a web page, every vehicle that crosses it is counted as in or out, and the number of vehicles inside and the free spaces are sent to your system as they change.

## Key benefits

| Benefit | Details |
|---------|---------|
| Uses your existing camera | Connects to the RTSP IP camera already at the entrance; no loops to bury, no barrier changes |
| In and out counted separately | Each crossing is classed as entering or leaving, so a two-way lane is counted per direction |
| Free spaces updated live | Vehicles inside and free spaces are published after every crossing, ready for a free-space sign or a parking system |
| Processed on site | The video is analysed on the device next to the entrance; only the counts leave it |
| Vehicle types | Every crossing record carries the type (car, bus, truck, motorcycle); most motorcycles are not counted, see the measured results below |

## Use cases

| Scenario | How it works |
|----------|--------------|
| Shopping mall or office car park | The entrance sign shows "37 spaces free" and updates as vehicles come and go |
| Campus or factory gate | Daily in/out totals, with trucks and cars counted separately |
| Car park full alert | When free spaces reach 0, the parking system receives the message and switches to "Full" |
| Several entrances | One set per entrance; your system adds them up by site ID |

## What you get after deployment

Each time a vehicle crosses the counting line, the device sends two messages to your MQTT server:

- **Crossing record** (topic `<site ID>/parking/<entrance ID>/crossing`): direction (in / out), vehicle type, confidence, and vehicles inside and free spaces after the crossing.
- **Car park status** (topic `<site ID>/parking/<entrance ID>/occupancy`): vehicles inside, total spaces, free spaces, and today's in and out totals.

Your parking management system, free-space sign or Home Assistant subscribes to these two topics to use the data.

## Usage Notes

### Core hardware

| Device | Purpose | Required |
|--------|---------|----------|
| reComputer J30 / J40 (Jetson Orin Nano / Orin NX, JetPack 6.2) | Analyses the camera picture and counts; needs JetPack 6.2 | Pick one |
| reComputer RK3588 Series | Analyses the camera picture and counts | Pick one |
| reComputer RK3576 Series | Analyses the camera picture and counts | Pick one |
| reCamera Pro / reCamera 2002 | All-in-one AI camera running `parking_counting_v1` directly on-camera (`ai_camera` preset, no separate box) | Alternative (`ai_camera`) |
| Entrance IP camera | RTSP stream (H.264 or H.265), fixed view of the lane (`ip_camera_box` preset) | ✓ Required (`ip_camera_box`) |
| MQTT server | Receives the counts; an existing site server or a Mosquitto install | ✓ Required |

### Installation advice

- **Lighting**: light the lane at night so that the whole vehicle is visible, not only its headlights.
- **Camera position**: fix the camera so that whole vehicles are in the picture, and mount it high enough that vehicles hide each other less.
- **Counting line**: draw it across the whole lane, away from the picture edge, parked vehicles and the spot where vehicles queue for the barrier.
- **Motorcycles**: where motorcycles must be counted, do not rely on this solution alone.

### Network requirements

- The counting device, the camera and the MQTT server must be on the same LAN or able to reach each other
- The first deployment downloads the app (about 0.5–0.7 GB) and the vehicle model; after that it runs without internet
- One device handles one camera, i.e. one entrance

## Deployment Comparison

| | reComputer J30 / J40 (Jetson Orin Nano / Orin NX) | reComputer RK3588 Series | reComputer RK3576 Series |
|---|---|---|---|
| Measured processing rate | Orin Nano: 30 frames per second (640×360 input at 30 fps); Orin NX: 30 frames per second (1280×720 input at 30 fps) | About 3 frames per second (1280×720 input at 5 fps) | 30 frames per second (1280×720 input at 30 fps) |
| Analysis time per frame | Orin Nano: about 3.6 ms; Orin NX: about 3.2 ms | About 18 ms | About 17 ms |
| Suited to | Entrances where vehicles drive through at normal speed | Barrier entrances where vehicles slow down or stop for the barrier | Entrances where vehicles drive through at normal speed |
| System requirements | Jetson Orin Nano or Orin NX module, JetPack 6.2 | The deploy step checks the board's NPU runtime and video decoding libraries and tells you what to install if any are missing | Same as RK3588 |

RK3588 processes about 3 frames per second, so a vehicle needs to be in view for about 1 second or longer as it crosses the line to be counted reliably.

### Measured counting results

Tested on 10 public road videos with 310 line crossings, each marked by hand, at detection threshold 0.35 (the default). The footage shows motorways, streets and junctions; **no real barrier entrance has been tested**.

| Footage | Crossings | Jetson Orin NX: correct / extra / missed | RK3576: correct / extra / missed |
|---|---|---|---|
| Daytime motorways, street and junctions (5 clips) | 157 | 142 / 6 / 15 | 145 / 4 / 12 |
| Motorways at dusk and at night (2 clips) | 103 | 50 / 0 / 53 | 37 / 0 / 66 |
| City streets at night with street lighting (2 clips) | 32 | 27 / 3 / 5 | 24 / 4 / 8 |
| Street with mostly motorcycles (1 clip) | 18 | 3 / 0 / 15 | 3 / 0 / 15 |
| **Total** | **310** | **222 / 9 / 88** | **209 / 8 / 101** |

- **Daytime**: 15 of 157 crossings were missed on Orin NX and 12 on RK3576.
- **Motorways at dusk and at night**: 53 of 103 crossings were missed on Orin NX and 66 on RK3576.
- **Motorcycles** are mostly not counted: 16 of the 18 crossings in that clip were motorcycles, and both devices missed 15.
- **Extra counts** mostly occur when vehicles hide each other.
- Missed and extra counts add up in "vehicles inside" and "free spaces"; you can set the real number at any time on the counting line page.

For standalone single-lane installations without an external compute host, the **Smart AI Camera (`ai_camera`)** preset runs the same `parking.crossing/1` and `parking.occupancy/1` MQTT contract directly on **reCamera Pro** (`vision-generic` 0.1.1) or **reCamera 2002** (`vision-edge` 0.2.0) using normalized line coordinates (`line_cross`). Hardware end-to-end verification on reCamera Pro and reCamera 2002 is pending.

## Source Code

Edge AI box: [edge-parking-vision](https://github.com/suharvest/edge-parking-vision) · reCamera Pro: [vision-generic](https://github.com/Seeed-Studio/recamera-pro-ext-api/tree/main/apps/vision-generic) · reCamera 2002: [vision-edge](https://github.com/suharvest/sscma-example-sg200x/tree/main/solutions/vision-edge)
