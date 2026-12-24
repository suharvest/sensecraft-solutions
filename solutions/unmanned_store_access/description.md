## What it does

A camera at the door recognises a face. Only when the liveness check passes, the person is inside their allowed schedule and not on the blocklist does it send a relay pulse to open the door. Recognition and the decision run locally, so the door still opens when the network is down.

## What you get

- **Opens the door offline**: library updates, event reports and remote unlock use the network; opening the door does not.
- **Liveness check**: lowers the risk of somebody using a photo or video. It does not remove it; for high-security doors add a PIN or a card. The service refuses to start if the liveness model is not loaded.
- **Face library managed in the cloud**: add or remove people once and it reaches every door device; a removed person cannot come back through a rollback.
- **Remote unlock**: unlock from the console or over MQTT; a repeated command does not open the door twice. Preset C also accepts hold-open for a set time and close.
- **Access records**: the console lists the allow and deny decisions each door reports. Openings made while the network was down are added when it is back. On an AI host, identical refusals of one person during one visit count as one record.

## Where it fits

- Staff entrances, stock rooms and back doors of unmanned or lightly staffed stores
- Shared offices where the roster changes often
- Equipment rooms and cabinets that need a record of who entered
- Sites that already have RTSP cameras at the door and do not want to replace them

Not for doors where admitting the wrong person causes a safety incident. This is not a certified security product.

## Measured results

| Metric | Result |
|---|---|
| Face to door-open signal | **about 0.6 s**, nearly unchanged from 10 to 1 000 people in the library |
| Registered person | **door opened in 24 of 24 runs** |
| Stranger | **0 false opens in 40 runs** |
| Adding a person (reCamera 2002 HQ PoE) | **median 331 ms**, tested up to 21 people in the library |

Face-to-door-open and registered/stranger rows tested on reCamera Pro; the open time
excludes the mechanical action of the relay and lock. The person-adding row was tested on
reCamera 2002 HQ PoE (reCamera OS 0.2.4, 2026-09-16); timing did not grow with library size
over the tested range.

> 📖 **Engineering Reference:** Full architecture internals, measured benchmarks, and failure modes are documented in the [Engineering Wiki · Unmanned Store Face Access](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/).

## Output Interfaces

| Interface | Content |
|---|---|
| MQTT "access/v1/events" | Allow and deny decisions, with the reason |
| MQTT "access/v1/status/{device_id}" | Device online status and heartbeat |
| MQTT "access/v1/commands/{door_id}" | Remote unlock; hold-open and close on preset C only |
| HTTP "/api/…" | Console API: people, devices, events |

## Three presets

| | A. reCamera Pro at the door | B. reCamera PoE | C. AI host + existing cameras |
|---|---|---|---|
| Device | reCamera Pro | reCamera 2002 HQ PoE | reComputer J30 / J40 / RK3588 / RK3576 |
| Camera | Built into the device | Built into the device | RTSP cameras already at the door |
| Where the relay sits | On the device's own GPIO | On baseboard header D1 (sysfs GPIO 490) | On the host's own output |
| Does the unlock path go over the network | No | No | Not when the relay is wired to the host |

**Choose B**: there is no camera at the door yet. Enrolling people also needs a face service, which can run on your own server.
**Choose C**: the door already has a camera. Each host serves one camera and one door.
**Preset A is a preview and cannot be deployed yet.**

## Usage Notes

- **This solution only outputs a relay dry contact** to the door controller's input. The lock and its power supply belong to the door-control installer; do not drive a lock from a device pin.
- **Wiring order: first an LED to confirm the signal, then the relay, then the lock.**
- Active level, pulse width, NO/NC contact and power-loss state have no defaults and must be configured on site.
- **Preset C: everyone enrolled can enter by default.** Step 3 of the deployment guide shows how to disable a person or limit the hours.
- The match threshold is the lowest similarity accepted as the same person, 0.40 by default. Before going live, test on site with real people and real recaptures (printed photo, phone screen), then adjust it.
- The bundled MQTT broker gives every device an account of its own but does not encrypt. Keep the server and the door devices on a controlled network.
- **Deleting a person also removes the earlier library versions that contain them** from the server; those versions can no longer be rolled back to. Host backups and volume snapshots are not touched.
- On reComputer RK3588 / RK3576 hosts, keep **Door Device = AI host** in Step 1 so the cloud face library signs `MODEL_TAG=insightface:scrfd500m+mbf512@onnx-fp32`, matching the on-box SCRFD-500M + ArcFace MBF512 + MiniFASNet FP16 RKNN models.
- Cloud enrolment for the reCamera Pro does not produce a usable library yet.
- **Preset B needs a face service when you enrol people.** It can run on your own server together with the console, or on a separate reComputer RK3588, RK3576, J30 or J40; one serves all doors. It can be switched off afterwards; the doors keep recognising people.

## Licensing note

Code is Apache-2.0. **The face recognition model InsightFace buffalo_l is for non-commercial research only**, and this package does not ship its weights. Model licence: non-commercial (InsightFace buffalo_l). The solution deploys as-is; for commercial use, the recognition model can be replaced with a commercially licensed one and the face libraries rebuilt. Contact us. The liveness model Silent-Face-Anti-Spoofing is Apache-2.0 and may be used commercially.
