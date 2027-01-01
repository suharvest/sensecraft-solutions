## What This Reference Design Is

**Repetition counting and movement hints for exercise, running on reCamera Pro.**

The camera follows one person with 33 body landmarks and measures joint angles in real time.

It supports shoulder abduction, bicep curl, seated knee extension and squat, and gives hints such as shrugging, elbows moving outwards or leaning too far forward in a squat.

## Core Value

Repetitions, angles and hints are drawn over the live view, and can feed your own display over WebSocket or MQTT.

Pose analysis runs inside the camera. No cloud is needed and it works offline.

## Suitable Scenarios

- Fitness and exercise corners
- Community activity centers
- Home exercise

## Usage Notes

**Position:** Place the camera level, about 1 m high. Stand 2.5–3 m away with **head and feet in view**. Only one person is followed at a time.

**Limits:** Squat counting has been checked with videos, not with a person in front of the camera. Raising a hand while sitting close to the camera can be counted by mistake.

**One app at a time:** Deploying stops any other app running on the camera.

Movement hints are for exercise guidance only, not a medical diagnosis.
