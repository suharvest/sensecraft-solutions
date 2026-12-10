# SO-ARM Screw Inspection

## What This Solution Does

A PoE camera and a Jetson check the 52 screw positions on a white SO-ARM during assembly inspection. Place the arm under the camera, inspect the first 26 holes, then turn the arm over to check the second side. The dashboard keeps the result from the first side.

## Core Value

The Jetson locates each hole, classifies a crop from the original frame, and waits for agreement across distinct frames. Unclear holes stay in the review queue so the operator can reposition the arm or inspect a close-up. The setup page shows the camera image while the operator captures the empty-bench reference.

## Use Cases

Bench-top inspection for small-batch SO-ARM assembly with a fixed camera position and an operator who can turn the arm by hand.

## Hardware Requirements

| Item | Requirement |
|---|---|
| Jetson | reComputer Industrial J4012 with Orin NX 16 GB |
| System | Ubuntu 22.04, ARM64, L4T 36.4.3, Docker Compose v2 and NVIDIA Container Runtime |
| Camera | One PoE camera with a 2560 × 1440 H.265 RTSP stream |
| Operator display | Browser access to the station, default port 18849 |

The internal candidate can be installed from the supplied archive. Public Docker Hub availability is pending release approval. [Seeed Studio Wiki](https://wiki.seeedstudio.com/jetson/industrial-screw-inspection/)
