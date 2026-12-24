## Preset: A. reCamera Pro at the Door {#a_ai_camera}

The reCamera Pro recognises faces, decides and drives the relay from its own GPIO. The server only enrols people, delivers the face library and unlocks remotely; the door keeps opening for enrolled faces while the network or the server is down.

- **Server:** A Linux server with Docker (no GPU needed) for the face library, management console and MQTT broker.
- **Peripherals:** A relay module with a dry contact into the door controller's unlock input.

## Step 1: Deploy the Face Library and Console {#p1_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

Starts the face library, MQTT broker and management console on one server.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- A Linux server with Docker and the compose plugin, reachable from the door devices. No GPU needed.
- **A face service**, needed when you enrol people; one is enough for all doors. Without it nobody can be enrolled. Choose one:
  - **On this server, the simplest:** tick **Run the face service on this server** in the form. Works on x86-64 and ARM64 servers and uses about 150 MB of memory.
  - **On another machine:** another server of yours, or a reComputer RK3588, RK3576, J30 or J40. Log in to it and start the service with the matching commands below, then set Face Service URL to `http://<host IP>:18080`.

  Another x86-64 or ARM64 server:

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip host (with Docker, Rockchip `rknpu2` 2.3.x and `rknn_toolkit_lite2` installed):

  ```bash
  SOC=rk3588   # use rk3576 on an RK3576 host
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson host (JetPack 6; the first start takes a few minutes):

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  Run `curl http://localhost:18080/health`; it is ready when the answer contains `"liveness":"loaded"`.
- To look at the console before setting one up, enter `demo` as Face Service URL. **People enrolled in demo mode cannot open a door.** Later, redeploy with a face service and click **Rebuild library** in the console.
- Server clock synchronised by NTP; door devices take their time from it.
- Ports 8080 (face library), 8088 (console) and 1883 (MQTT) free on the server.
- Set **Door Device** to reCamera Pro for this preset.
- The signing key and admin token are generated automatically; find them under "Auto-generated secrets" at the bottom of this step. Enter the admin token on the console's login page.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Face library sync latency, door relay timing, and failure modes, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#performance-and-measured-data).


| Issue | Solution |
|---|---|
| Face service does not answer, runs another model or has no liveness model | Check the service as the message says, and run `curl http://<host IP>:18080/health` on the server. |
| `The face service did not start` | Run `docker logs usa-face-service` on the server; the log names the cause. |
| `docker compose` not found | Install `docker-compose-plugin` on the server. |
| `NTP is not synchronised` warning | Run `sudo timedatectl set-ntp true` on the server. |
| Port 8080 in use | Change Face Library Port, and use the same port in later Face Library URLs. |
| Port 8088 in use | Free port 8088; the console pages in later steps open on it. |
| Face library answers 404 | Normal before the first enrolment. |
| Console does not come up | Run `docker logs usa-web` on the server. |

### Target {#p1_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

Deploy to a Linux server the door devices can reach.

### Target {#p1_facedb_local type=local config=devices/cloud_facedb.yaml}

Deploy to this computer. The door devices must be able to reach its IP.

## Step 2: Enrol People {#p1_register type=web_dashboard required=true config=devices/register_person.yaml}

Enrol each person with 3 to 8 photos in the console's Person Library.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The admin token from Step 1, to enter on the console's login page.
- 3 to 8 clear, front-facing photos per person.
- The face service from Step 1 is running.

### Deployment Complete

- **The face service only has to be online while you enrol people, add or replace photos, or rebuild the library.** You can switch it off afterwards; deleting people does not need it either.
- While the server is off, the reCamera Pro at the door still recognises people and opens on its own; people added or deleted take effect once it is back.

### Troubleshooting

| Issue | Solution |
|---|---|
| Enrolment refused: fewer than three images | Upload at least 3 photos. |
| Newly enrolled person is not recognised at the door | Check in Step 5 that the device runs the latest library version. If it does, add a few front-facing photos taken in the light at the door. |
| Rollback refused, naming a person | That person was deleted. Enrol or edit to publish a new version instead. |
| `model_tag` mismatch on the device | Door Device in Step 1 is wrong, or the console is still in demo mode. Correct it, redeploy Step 1 and click **Rebuild library**. |

## Step 3: Wire the Relay {#p1_wire type=manual required=true config=devices/p1_recamera_pro_wiring.yaml}

Connect the relay to the camera and the door controller.

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).

![reCamera Pro relay wiring](gallery/wiring-recamera-pro.svg)

1. With a multimeter, confirm which header pin is GPIO 130 and that it outputs 3.3 V.
2. Camera GPIO 130 → relay SIG, 3.3 V → VCC, GND → GND. To test first, connect an LED with a series resistor between GPIO 130 and GND instead.
3. Relay COM and NO to the door controller's unlock input (COM and NC for a fail-safe magnetic lock).

### Troubleshooting

| Issue | Solution |
|---|---|
| GPIO 130 is used by another program | Use a free GPIO and enter its number in the next step. |

## Step 4: Activate and Configure F1 Door Access {#p1_install type=recamera_pro_app required=true config=devices/p1_recamera_pro.yaml}

Starts F1 Door Access on the camera and writes the door settings; any other app running on the camera is stopped.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


Install F1 Door Access (0.2.0 or later) on the camera first:

1. Log in to the camera's web console and open the **App Center**.
2. Find **F1 Door Access**, choose **Install**, and wait for it to finish.

The server IP, port, match threshold and signing key are filled in from Step 1. Enter the door name, GPIO number, relay contact and the door state on power loss.

### Troubleshooting

| Issue | Solution |
|---|---|
| The app is reported as not installed | Install F1 Door Access from the App Center as described above. |
| `unknown parameter` | F1 Door Access is older than 0.2.0. Update it in the App Center and deploy again. |
| Activation times out | The first activation right after install is slow; retry once. |
| `npu.direct is busy` | Stop the other running app in the App Center, then deploy again. |
| The door opens once at power-up | The relay contact is set the wrong way; correct it and deploy again. |

## Step 5: Check the Library Reached the Device {#p1_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

Check on the console's Devices page that the door device uses the version you just published.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The door device is powered on and online.
- At least one person enrolled.

### Troubleshooting

| Issue | Solution |
|---|---|
| `desired_version` behind the server's `current` | Wait 30 s and reload the page. |
| `active_version` behind `desired_version` | Read `last_error`. Usually the match threshold differs from Step 1; redeploy the device step with the same value. |
| `signature.verified` is `null` | Normal. Signature failures appear in `last_error`. |
| `clock.valid` is `false` | Normal on devices without NTP. |
| A person listed under `only_on_device` | Someone enrolled on the device directly; the next version overwrites it. |
| The page is empty | No device has reported yet. Check the door device is online. |

## Step 6: Verify the Door {#p1_verify type=manual required=true verify=true config=devices/p1_verify_preview.yaml}

Verify opening by face, refusing photos, opening offline, remote unlock and deleting people.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The relay connected to the door controller (or the GPIO test-LED circuit from Step 3) and at least one person enrolled in Step 2.
- The admin token from Step 1, to enter on the console's login page.

### Deployment Complete

1. An enrolled person stands in front of the camera: the relay clicks once and the event says `allowed`. The face has to move a little or blink.
2. Somebody who is not enrolled: the door stays closed and the event says `unknown_person`.
3. Hold up a printed photo of the enrolled person, then play their photo on a phone: neither opens the door. **If either does even once, do not put the door into service.**
4. Unplug the camera's network and try the face again: the door opens as usual. After plugging it back in, the openings made offline appear in the console and the relay does not click again.
5. On the console's Devices page, click **Unlock**: the relay clicks once (or the test LED pulses once if using Step 3's LED wiring) and the receipt shows `executed`.
6. Delete a person in the Person Library: after about 30 s the device activates the new library version without that person, and rolling back to a version that still contains them is refused.
7. Before real use: keep the camera and server on a controlled network, and put the console behind HTTPS.

### Troubleshooting

| Issue | Solution |
|---|---|
| A photo opens the door | Take the door out of service and check that F1 Door Access is 0.2.0 or later. |
| Receipt says `executed` but the relay does not click | Check the relay wiring and the pin set on the device. |
| Relay clicks twice per approach | Increase the debounce window on the device, then test again. |
| Audit verification fails | Keep the log file and check whether two processes write to it. |
| Events stop but the door still opens | The camera opens the door itself and does not need the server. Check that it reaches port 1883 on the server, and the door's MQTT password. |
| An enrolled person standing still is not let in | The event says `liveness_unknown`. Ask them to move their head or blink. |

## Preset: B. reCamera PoE {#a_recamera_poe}

A reCamera 2002 HQ PoE recognises faces, decides whether to unlock, and drives the relay from its own baseboard header. The unlock path does not go over the network.

- **Server:** A Linux server with Docker (no GPU needed) for the face library, management console and MQTT broker.
- **Camera:** reCamera 2002 HQ PoE, powered over PoE.
- **Peripherals:** A Grove Relay (SKU 103020005, SPST-NO, 3.3-5 V trigger) on baseboard header D1, with a dry contact into the door controller's unlock input. For a normally-closed controller input, use the Grove SPDT Relay 30A (SKU 103020012) instead.

## Step 1: Deploy the Face Library and Console {#p6_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

Starts the face library, MQTT broker and management console on one server.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- A Linux server with Docker and the compose plugin, reachable from the door devices. No GPU needed.
- **A face service**, needed when you enrol people; one is enough for all doors. Without it nobody can be enrolled. Choose one:
  - **On this server, the simplest:** tick **Run the face service on this server** in the form. Works on x86-64 and ARM64 servers and uses about 150 MB of memory.
  - **On another machine:** another server of yours, or a reComputer RK3588, RK3576, J30 or J40. Log in to it and start the service with the matching commands below, then set Face Service URL to `http://<host IP>:18080`.

  Another x86-64 or ARM64 server:

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip host (with Docker, Rockchip `rknpu2` 2.3.x and `rknn_toolkit_lite2` installed):

  ```bash
  SOC=rk3588   # use rk3576 on an RK3576 host
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson host (JetPack 6; the first start takes a few minutes):

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  Run `curl http://localhost:18080/health`; it is ready when the answer contains `"liveness":"loaded"`.
- To look at the console before setting one up, enter `demo` as Face Service URL. **People enrolled in demo mode cannot open a door.** Later, redeploy with a face service and click **Rebuild library** in the console.
- Server clock synchronised by NTP; door devices take their time from it.
- Ports 8080 (face library), 8088 (console) and 1883 (MQTT) free on the server.
- Set **Door Device** to standard reCamera, give the camera a device ID, and leave Device Control Endpoints at `[]`. The step creates MQTT accounts for the console and the camera.
- The signing key, admin token and MQTT passwords are generated automatically; find them under "Auto-generated secrets" at the bottom of this step. Enter the admin token on the console's login page.

### Troubleshooting

| Issue | Solution |
|---|---|
| Face service does not answer, runs another model or has no liveness model | Check the service as the message says, and run `curl http://<host IP>:18080/health` on the server. |
| `The face service did not start` | Run `docker logs usa-face-service` on the server; the log names the cause. |
| `docker compose` not found | Install `docker-compose-plugin` on the server. |
| `NTP is not synchronised` warning | Run `sudo timedatectl set-ntp true` on the server. |
| Port 8080 in use | Change Face Library Port, and use the same port in later Face Library URLs. |
| Port 8088 in use | Free port 8088; the console pages in later steps open on it. |
| Face library answers 404 | Normal before the first enrolment. |
| Console does not come up | Run `docker logs usa-web` on the server. |

### Target {#p6_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

Deploy to a Linux server the door devices can reach.

### Target {#p6_facedb_local type=local config=devices/cloud_facedb.yaml}

Deploy to this computer. The door devices must be able to reach its IP.

## Step 2: Enrol People {#p6_register type=web_dashboard required=true config=devices/register_person.yaml}

Enrol each person with 3 to 8 photos in the console's Person Library.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The admin token from Step 1, to enter on the console's login page.
- 3 to 8 clear, front-facing photos per person.
- The face service from Step 1 is running.

### Deployment Complete

- **The face service only has to be online while you enrol people, add or replace photos, or rebuild the library.** You can switch it off afterwards; deleting people does not need it either.
- The reCamera at the door computes features from the photos it receives and recognises people on its own, even with the face service and console stopped.
- While the console is down the door keeps its current library; people added or deleted take effect once it is back.

### Troubleshooting

| Issue | Solution |
|---|---|
| Enrolment refused: fewer than three images | Upload at least 3 photos. |
| Door still refuses a newly enrolled person | Wait 30 s for the device to fetch the new version, then try again. |
| Rollback refused, naming a person | That person was deleted. Enrol or edit to publish a new version instead. |
| `model_tag` mismatch on the device | Door Device in Step 1 is wrong, or the console is still in demo mode. Correct it, redeploy Step 1 and click **Rebuild library**. |

## Step 3: Install F1 Access on the Camera {#p6_install type=recamera_cpp required=true config=devices/p6_recamera_poe.yaml}

Installs the door access app on the reCamera PoE and writes its face library settings.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The camera on USB-C (IP `192.168.42.1`) or on your network, and the `recamera` SSH password.
- The camera can reach `http://<server IP>:8080`.
- About 20 MB free on `/userdata`.
- Parts: a Grove Relay (SKU 103020005), its 4-wire Grove cable, jumper wires (the header is not a Grove socket, so the far end of the cable breaks out into single wires), a 3.3-5 V supply, and a multimeter.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


![reCamera 2002 HQ PoE relay wiring](gallery/wiring-recamera-2002-poe.svg)

1. **Identify the header pins** ([vendor wiki](https://wiki.seeedstudio.com/reCamera_hq_poe_hardware_and_specs/)): **GND, GPIO488, GPIO487, TX, GPIO490, RX**. The three IO ports are D1 = GPIO490, CLK = GPIO487, SMD = GPIO488; this solution uses D1.
2. **The header has no supply pin**, so the relay's VCC comes from elsewhere - see "Powering the relay" below. A GPIO drives 3.3 V logic levels while the Grove Relay draws 100 mA, so the GPIO carries SIG only. This route needs no XIAO.
3. **The levels are undocumented.** Measure GPIO490's high level with a multimeter before connecting the relay.
4. **Connect three wires**, leaving the relay's NC wire unconnected: header GPIO490 → relay **SIG**, 5 V → **VCC**, header GND → **GND** (the supply's ground lands here too).
5. **Test with an LED first.** Put an LED with a series resistor between GPIO490 and GND, deploy, and check that it lights once for the configured pulse width. Then swap in the relay.
6. **Confirm one click per pulse.** If the relay does not click, go back to step 3 and re-check the level.
7. **Connect the door controller.** Relay **COM** and **NO** go to its unlock input; neither terminal carries any voltage of ours. A lock that opens on power loss needs a normally-closed contact, which the Grove Relay does not have — use the Grove SPDT Relay 30A (SKU 103020012) and wire COM and NC.
8. In the form, fill Actuator ID. Device ID, camera MQTT password, Face Library URL, Match Threshold and the signing key are carried over from Step 1; change the URL only if the camera reaches the server at a different address. Then deploy.

**Powering the relay.** Either works:

External 5 V - a 5 V USB charger, or the door side's existing 12 V stepped down to 5 V, with its ground tied to the header GND. Nothing on the board is touched.

Soldered to the board - the B3 PoE baseboard (v1.2) has 5 V and GND pads, marked in the photo below; solder two wires there. PoE power is limited (2 A fuse on the board, 1.2 A nominal on the main rail) and the relay's 100 mA fits in that headroom. Confirm both pads with a multimeter before soldering.

![5 V and GND pads on the reCamera B3 PoE baseboard](gallery/poe-5v-gnd-pads.jpg)

### Troubleshooting

| Issue | Solution |
|---|---|
| The stock face-recognition app is still on the camera | Remove `face-recognition` on the camera, then deploy again. |
| `agent.log` ends with `thresholds are not single-sourced` | Deploy this step again; do not hand-edit `/userdata/f1-access/face-recognition.conf`. |
| No library version ever activates | Check the camera reaches Face Library URL; if Match Threshold was changed away from the Step 1 value, set it back and deploy again. |
| The door opens once at start-up | The active level is wrong. Fix it before connecting the door controller. |
| The relay never clicks | Check D1 is on the header pin you wired, and that `[gpio] enabled = true` in `/userdata/f1-access/face-recognition.conf`. |
| `agent.log` shows `CONNACK refused` | The camera's MQTT account is missing or has another password. Redeploy Step 1, then this step. |
| The app does not start and mentions Home Assistant | Turn off the Home Assistant integration on this camera, then deploy again. |

## Step 4: Check the Library Reached the Device {#p6_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

Check on the console's Devices page that the door device uses the version you just published.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The camera is powered on and online.
- At least one person enrolled.

### Troubleshooting

| Issue | Solution |
|---|---|
| `desired_version` behind the server's `current` | Wait 30 s and reload the page. |
| `active_version` behind `desired_version` | Read `last_error`. Usually the match threshold differs from Step 1; redeploy the device step with the same value. |
| `signature.verified` is `null` | Normal. Signature failures appear in `last_error`. |
| `clock.valid` is `false` | Normal on devices without NTP. |
| A person listed under `only_on_device` | Someone enrolled on the device directly; the next version overwrites it. |
| The page is empty | Check the camera can reach the server on port 1883, and read `/userdata/f1-access/agent.log` on it. |

## Step 5: Verify the Door {#p6_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

Test the door: an enrolled person opens it, a photo does not, remote unlock works.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The door controller connected and at least one person enrolled.
- A printed photo of that person.
- The admin token from Step 1, to enter on the console's login page.

### Deployment Complete

1. Stand in front of the camera as an enrolled person: the relay clicks once and the console shows an allowed event.
2. Step back and forward right away: the console shows `debounced` and the relay does not click again.
3. Hold up the printed photo: the console shows `liveness_failed` and the relay does not click.
4. On the console's Devices page, click unlock: the relay clicks once and the receipt shows `executed`.
5. Delete a person: within 30 s the door no longer opens for them, and rolling back to a version that still contains them is refused.
6. Unplug the server and stand in front of the camera: the door still opens.
7. Before real use: the broker asks for accounts but does not encrypt. Keep the server and cameras on a network guests cannot join, and put the console behind HTTPS.

**More doors.** Each camera needs its own account. On the server, in the deployment's `assets/cloud` folder, run this with your own password (12 characters or more), then repeat Step 3 with it:

```bash
DOOR_MQTT_PASSWORD='<camera password>' sh broker/add-door.sh broker <device ID>
```

### Troubleshooting

| Issue | Solution |
|---|---|
| A photo opens the door | Take the door out of service and check the recognition service `/health` reports liveness `loaded`. |
| Receipt says `executed` but the relay does not click | Check the header D1 wiring and the relay's trigger level. |
| Relay clicks twice per approach | Increase the debounce window on the device, then test again. |
| Audit verification fails | Keep the log file and check whether two processes write to it. |
| No events in the console | Check the camera can reach the server on port 1883. |

## Preset: C. reCamera 2002 / 2002w {#a_recamera_std}

A reCamera 2002 or 2002w recognises faces and decides whether to unlock. The camera has no usable header, so the unlock goes over MQTT to a relay node.

- **Server:** A Linux server with Docker (no GPU needed) for the face library, management console and MQTT broker.
- **Camera:** reCamera 2002 or 2002w.
- **Relay node:** A XIAO ESP32-S3 with a Grove Relay, on 2.4 GHz Wi-Fi in the camera's network. It pairs with the camera directly; its dry contact goes into the door controller's unlock input. The door opens without the server.

## Step 1: Deploy the Face Library and Console {#p5_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

Starts the face library, MQTT broker and management console on one server.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- A Linux server with Docker and the compose plugin, reachable from the door devices. No GPU needed.
- **A face service**, needed when you enrol people; one is enough for all doors. Without it nobody can be enrolled. Choose one:
  - **On this server, the simplest:** tick **Run the face service on this server** in the form. Works on x86-64 and ARM64 servers and uses about 150 MB of memory.
  - **On another machine:** another server of yours, or a reComputer RK3588, RK3576, J30 or J40. Log in to it and start the service with the matching commands below, then set Face Service URL to `http://<host IP>:18080`.

  Another x86-64 or ARM64 server:

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip host (with Docker, Rockchip `rknpu2` 2.3.x and `rknn_toolkit_lite2` installed):

  ```bash
  SOC=rk3588   # use rk3576 on an RK3576 host
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson host (JetPack 6; the first start takes a few minutes):

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  Run `curl http://localhost:18080/health`; it is ready when the answer contains `"liveness":"loaded"`.
- To look at the console before setting one up, enter `demo` as Face Service URL. **People enrolled in demo mode cannot open a door.** Later, redeploy with a face service and click **Rebuild library** in the console.
- Server clock synchronised by NTP; door devices take their time from it.
- Ports 8080 (face library), 8088 (console) and 1883 (MQTT) free on the server.
- Set **Door Device** to standard reCamera, give the camera a device ID, and leave Device Control Endpoints at `[]`. The step creates MQTT accounts for the console and the camera.
- The signing key, admin token and MQTT passwords are generated automatically; find them under "Auto-generated secrets" at the bottom of this step. Enter the admin token on the console's login page.

### Troubleshooting

| Issue | Solution |
|---|---|
| Face service does not answer, runs another model or has no liveness model | Check the service as the message says, and run `curl http://<host IP>:18080/health` on the server. |
| `The face service did not start` | Run `docker logs usa-face-service` on the server; the log names the cause. |
| `docker compose` not found | Install `docker-compose-plugin` on the server. |
| `NTP is not synchronised` warning | Run `sudo timedatectl set-ntp true` on the server. |
| Port 8080 in use | Change Face Library Port, and use the same port in later Face Library URLs. |
| Port 8088 in use | Free port 8088; the console pages in later steps open on it. |
| Face library answers 404 | Normal before the first enrolment. |
| Console does not come up | Run `docker logs usa-web` on the server. |

### Target {#p5_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

Deploy to a Linux server the door devices can reach.

### Target {#p5_facedb_local type=local config=devices/cloud_facedb.yaml}

Deploy to this computer. The door devices must be able to reach its IP.

## Step 2: Enrol People {#p5_register type=web_dashboard required=true config=devices/register_person.yaml}

Enrol each person with 3 to 8 photos in the console's Person Library.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The admin token from Step 1, to enter on the console's login page.
- 3 to 8 clear, front-facing photos per person.
- The face service from Step 1 is running.

### Deployment Complete

- **The face service only has to be online while you enrol people, add or replace photos, or rebuild the library.** You can switch it off afterwards; deleting people does not need it either.
- The reCamera at the door computes features from the photos it receives and recognises people on its own, even with the face service and console stopped.
- While the console is down the door keeps its current library; people added or deleted take effect once it is back.

### Troubleshooting

| Issue | Solution |
|---|---|
| Enrolment refused: fewer than three images | Upload at least 3 photos. |
| Door still refuses a newly enrolled person | Wait 30 s for the device to fetch the new version, then try again. |
| Rollback refused, naming a person | That person was deleted. Enrol or edit to publish a new version instead. |
| `model_tag` mismatch on the device | Door Device in Step 1 is wrong, or the console is still in demo mode. Correct it, redeploy Step 1 and click **Rebuild library**. |

## Step 3: Install F1 Access on the Camera {#p5_install type=recamera_cpp required=true config=devices/p5_recamera_std.yaml}

Installs the door access app on the reCamera and writes its face library settings.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The camera on USB-C (IP `192.168.42.1`) or on your network, and the `recamera` SSH password.
- The camera can reach `http://<server IP>:8080`.
- About 20 MB free on `/userdata`.
- Device ID, camera MQTT password, Face Library URL, Match Threshold and the signing key are carried over from Step 1. Change the URL only if the camera reaches the server at a different address.
- Choose a Relay ID. The pairing key is generated; you need both in Step 4.

### Troubleshooting

| Issue | Solution |
|---|---|
| The stock face-recognition app is still on the camera | Remove `face-recognition` on the camera, then deploy again. |
| `agent.log` ends with `thresholds are not single-sourced` | Deploy this step again; do not hand-edit `/userdata/f1-access/face-recognition.conf`. |
| No library version ever activates | Check the camera reaches Face Library URL; if Match Threshold was changed away from the Step 1 value, set it back and deploy again. |
| `agent.log` shows `CONNACK refused` | The camera's MQTT account is missing or has another password. Redeploy Step 1, then this step. |
| `agent.log` shows `gpio.enabled = true` | The camera was set up for a directly wired relay before. Deploy this step again. |
| The app does not start and mentions Home Assistant | Turn off the Home Assistant integration on this camera, then deploy again. |

## Step 4: Flash and Set Up the Relay Node {#p5_relay type=esp32_usb required=true config=devices/p5_relay_node.yaml}

Writes the relay firmware to a XIAO ESP32-S3, then pairs it with the camera.

### Prerequisites

- XIAO ESP32-S3 with its antenna attached, a Grove Relay, and a USB-C data cable.
- 2.4 GHz Wi-Fi name and password at the door.
- From Step 3: Relay ID and pairing key.
- The node and the camera are in the same network, not separated by a guest network or client isolation.

### Wiring

![XIAO ESP32-S3 relay wiring](gallery/wiring-xiao-relay.svg)

1. Leave the door controller disconnected for now. Wire XIAO D0 (GPIO1) → relay SIG, 3V3 → VCC, GND → GND.
2. Connect the XIAO to this computer over USB-C and deploy.

### Deployment Complete

1. The LED on the XIAO blinks. On a phone, join the Wi-Fi `relay-setup-XXXX`, password `relay-setup`, and open `http://192.168.4.1`.
2. Fill in Wi-Fi name and password, Relay ID and pairing key. Leave the camera address empty. Save.
3. The node restarts and finds the camera by itself, also after the camera's address changes. **The LED stays on once it is connected.**
4. After Step 6 has shown one click per unlock, connect relay COM and NO to the door controller's unlock input. A lock that opens on power loss needs COM and NC, which the Grove Relay does not have; use a Grove - SPDT Relay 30A.

To change the settings later, hold the BOOT button for 5 seconds. The relay does not act in setup mode.

### Troubleshooting

| Issue | Solution |
|---|---|
| The board is not found | Hold BOOT, press RESET, release BOOT, then deploy again. |
| No `relay-setup-XXXX` Wi-Fi | The node already has settings. Hold BOOT for 5 seconds. |
| LED does not stay on after saving | Check Wi-Fi name and password, and that Relay ID and pairing key are the ones from Step 3. If they are right, the network blocks discovery (mDNS): reserve a fixed address for the camera in the router's DHCP settings, using the MAC address on its label, and enter that address on the setup page. |
| `192.168.4.1` does not open | Turn off mobile data on the phone and stay on the `relay-setup` Wi-Fi. |

## Step 5: Check the Library Reached the Device {#p5_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

Check on the console's Devices page that the door device uses the version you just published.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The camera is powered on and online.
- At least one person enrolled.

### Troubleshooting

| Issue | Solution |
|---|---|
| `desired_version` behind the server's `current` | Wait 30 s and reload the page. |
| `active_version` behind `desired_version` | Read `last_error`. Usually the match threshold differs from Step 1; redeploy the device step with the same value. |
| `signature.verified` is `null` | Normal. Signature failures appear in `last_error`. |
| `clock.valid` is `false` | Normal on devices without NTP. |
| A person listed under `only_on_device` | Someone enrolled on the device directly; the next version overwrites it. |
| The page is empty | Check the camera can reach the server on port 1883, and read `/userdata/f1-access/agent.log` on it. |

## Step 6: Verify the Door {#p5_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

Test the door: an enrolled person opens it, a photo does not, remote unlock works.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The relay node's LED is on and at least one person is enrolled.
- A printed photo of that person.
- The admin token from Step 1, to enter on the console's login page.

### Deployment Complete

1. Stand in front of the camera as an enrolled person: the relay clicks once and the console shows an allowed event.
2. Step back and forward right away: the console shows `debounced` and the relay does not click again.
3. Hold up the printed photo: the console shows `liveness_failed` and the relay does not click.
4. On the console's Devices page, click unlock: the relay clicks once and the receipt shows `executed`.
5. Delete a person: within 30 s the door no longer opens for them, and rolling back to a version that still contains them is refused.
6. Disconnect the server and stand in front of the camera: the door still opens. Remote unlock needs the server.
7. Unplug the relay node: the console shows the relay as offline within 20 s, and unlock ends in `failed`. Plug it back in: the relay does not click by itself.
8. Before real use: the broker asks for accounts but does not encrypt. Keep the server, cameras and relay nodes on a network guests cannot join, and put the console behind HTTPS.

**More doors.** Each camera needs its own account. On the server, in the deployment's `assets/cloud` folder, run this with your own password (12 characters or more), then repeat Steps 3 and 4 with it and a new Relay ID:

```bash
DOOR_MQTT_PASSWORD='<camera password>' sh broker/add-door.sh broker <device ID>
```

### Troubleshooting

| Issue | Solution |
|---|---|
| A photo opens the door | Take the door out of service and check the recognition service `/health` reports liveness `loaded`. |
| Receipt says `executed` but the relay does not click | Check SIG is on D0 (GPIO1) and the relay has power. `executed` means the node switched its output; it does not sense the contact or the door. |
| Receipt says `failed`, opening not confirmed | Read the detail. `relay node is offline`: check its power and Wi-Fi. `no answer`: the door may have opened; look before you click again. Nothing is sent again automatically. |
| Remote unlock is refused with `ISSUED_AT_FUTURE` or `TTL_EXPIRED` | The camera has not taken the time from the server yet, or the server clock is wrong. Check the camera reaches Face Library URL. |
| Relay clicks twice per approach | Increase `debounce_s` in `/userdata/f1-access/face-recognition.conf`, then test again. |
| Audit verification fails | Keep the log file and check whether two processes write to it. |
| No events in the console | Check the camera can reach the server on port 1883. |

## Preset: D. AI Host + Existing Cameras {#b_ai_host}

The AI host pulls the stream from the existing RTSP camera at the door, recognises faces and decides whether to unlock.

- **Server:** A Linux server with Docker (no GPU needed) for the face library, management console and MQTT broker.
- **Camera:** The existing RTSP camera at the door.
- **Peripherals:** A relay module with a dry contact into the door controller's unlock input.

## Step 1: Deploy the Face Library and Console {#p2_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

Starts the face library, MQTT broker and management console on one server.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- A Linux server with Docker and the compose plugin, reachable from the door devices. No GPU needed.
- Server clock synchronised by NTP; door devices take their time from it.
- Ports 8080 (face library), 8088 (console) and 1883 (MQTT) free on the server.
- Set **Door Device** to AI host for this preset.
- Leave **Run the face service on this server** off and set **Face Service URL** to the door host: `http://<door host IP>:18080`. The host can be deployed later, in Step 3.
- The signing key and admin token are generated automatically; find them under "Auto-generated secrets" at the bottom of this step. Enter the admin token on the console's login page.

### Troubleshooting

| Issue | Solution |
|---|---|
| `docker compose` not found | Install `docker-compose-plugin` on the server. |
| `NTP is not synchronised` warning | Run `sudo timedatectl set-ntp true` on the server. |
| Port 8080 in use | Change Face Library Port, and use the same port in later Face Library URLs. |
| Port 8088 in use | Free port 8088; the console pages in later steps open on it. |
| Face library answers 404 | Normal before the first enrolment. |
| Console does not come up | Run `docker logs usa-web` on the server. |

### Target {#p2_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

Deploy to a Linux server the door devices can reach.

### Target {#p2_facedb_local type=local config=devices/cloud_facedb.yaml}

Deploy to this computer. The door devices must be able to reach its IP.

## Step 2: Enrol People {#p2_register type=web_dashboard required=true config=devices/register_person.yaml}

Enrol each person with 3 to 8 photos in the console's Person Library.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The admin token from Step 1, to enter on the console's login page.
- 3 to 8 clear, front-facing photos per person.
- The face service is online. Step 3 installs it on the door host, so **on first use complete Step 3 first, then come back to enrol**.

### Troubleshooting

| Issue | Solution |
|---|---|
| Enrolment refused: fewer than three images | Upload at least 3 photos. |
| Door still refuses a newly enrolled person | Wait 30 seconds and try again. A newly installed door can take up to 5 minutes to fetch its first library; run `docker restart usa-access-node` to fetch it at once. |
| Rollback refused, naming a person | That person was deleted. Enrol or edit to publish a new version instead. |
| `model_tag` mismatch on the device | Door Device in Step 1 is wrong, or the console is still in demo mode. Correct it, redeploy Step 1 and click **Rebuild library**. |

## Step 3: Deploy the Access Node (Direct Relay Wiring) {#p2_deploy type=docker_deploy required=false config=devices/p2_j20.yaml}

Starts recognition and the access node on the host when the relay is wired directly to the host. Skip this step and use Step 4 if unlocks go over MQTT to a separate relay node.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- Docker and the compose plugin on the host.
- The camera's RTSP URL, tested from the host itself.
- Access to `sensecraft-statics.seeed.cc` to download about 18 MB of model files.
- At least 15 GB free disk. The first start builds the model engines on the host and takes a few minutes.
- The door lock type: opens on power loss (fail-safe) or stays locked (fail-secure).

### Deployment Complete

**Everyone enrolled can enter through this door by default, at any time.** After you delete a person in the console, the door stops opening for them within about 30 seconds.

To disable a person or limit the hours, edit the `policy` section of `access-node.json` on the host, then run `docker restart usa-access-node`:

| Goal | Write in `policy` |
|---|---|
| Disable one person | `"persons": [{"person_id": "p_alice", "enabled": false}]` |
| Block one person | `"blocklist": ["p_alice"]` |
| Open 08:00 to 22:00 every day | `"schedule": [{"days": [0, 1, 2, 3, 4, 5, 6], "start": "08:00", "end": "22:00"}]` |
| Night shift, Friday 22:00 to Saturday 06:00 | `"schedule": [{"days": [4], "start": "22:00", "end": "06:00"}]` |

- The file is on the host in `unmanned-store-access/p2_j20/config/` (Jetson), `unmanned-store-access-rk3588/p2_rk3588/config/` or `unmanned-store-access-rk3576/p2_rk3576/config/`.
- In `days`, 0 is Monday and 6 is Sunday. Hours that run past midnight belong to the day they start on.
- Hours follow `timezone`. `timezone in effect` in the deployment log shows the one being used.
- The rules apply to this door only; set them on every door. Redeploying keeps them.

**Match Threshold** is 0.40 by default: the lowest similarity accepted as the same person. A higher value refuses enrolled people more often; a lower value makes a wrong match more likely.

**Test on site before going live**: try enrolled people and people who are not enrolled, then a printed photo and a phone screen showing an enrolled person. If either opens the door, do not put it into service.

**Upgrading from an earlier version**: redeploy Step 1 and this step. The face library and the people in it are kept.

- A door that had access hours but no timezone still reads them as UTC, and the deployment log says so. Check that the hours are written in local time, then fill in Timezone and redeploy.
- Jetson uses a new detection model. If the console says the face library was built with a different model, click **Rebuild library** to recompute it from the stored enrolment photos. People without photos have to be enrolled again.
- **Until the rebuild is done, people cannot be enrolled, renamed or deleted.** To keep someone out in the meantime, add them to `blocklist` on every door.

### Troubleshooting

| Issue | Solution |
|---|---|
| `access-node` restarts and the log shows `config error:` | Run `docker compose exec access-node access-node check-config` to see the rejected field. |
| `access-node` stays `unhealthy` | Run `docker compose exec access-node access-node healthcheck` to see which part is down. |
| `LIVENESS IS NOT LOADED` | Check the model download finished, then deploy again. |
| RTSP plays on your laptop but not on the host | Check the host's route to the camera and the RTSP credentials. |
| Plaintext library URL refused | Deploy Step 1 first so the signing key exists, then deploy this step again. |
| The door opens once at start-up | Active Level is inverted. Change it before connecting the door controller. |

### Target {#p2_j30 type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/p2_j20.yaml default=true}

The relay connects to the 40-pin header (JetPack 6 / Tegra 5.15). Set **GPIO Interface = libgpiod**, **GPIO Chip = gpiochip0**, and a free line offset from the header table (e.g. pin 31 = line `106`). For industrial carrier boxes exposing opto-isolated DO over `/sys/class/gpio`, set **GPIO Interface = sysfs** and enter the measured DO sysfs number.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


![AI host relay wiring](gallery/wiring-host-relay.svg)

1. Run `gpioinfo` on the host and pick a free 40-pin header line (e.g. pin 31 = `gpiochip0` line `106`).
2. Wire pin 31 (line 106) → relay SIG, pin 1 (3V3) → VCC, pin 6 (GND) → GND. To test first, connect an LED with a resistor between pin 31 and GND instead.
3. Connect relay COM and NO to the door controller's unlock input (use COM and NC for a lock that opens on power loss).
4. In the form, set GPIO Interface `libgpiod`, GPIO Chip `gpiochip0`, GPIO Line Offset `106`, Active Level, Relay Contact and Fail Mode.

### Troubleshooting

| Issue | Solution |
|---|---|
| `/dev/gpiochip0 does not exist on this box` | Run `gpioinfo` and enter the chip name it lists. |
| `gpio N is ALREADY EXPORTED` | Another program uses that output. Choose another DO or stop that program. |

### Target {#p2_jetson type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/p2_j20.yaml}

The relay connects to the 40-pin header. Set **GPIO Interface = libgpiod**, **GPIO Chip = gpiochip0**, and the line offset from this table:

| Header pin | Name | `gpiochip0` line |
|---|---|---|
| 7  | GPIO09    | 144 |
| 11 | UART1_RTS | 112 |
| 12 | I2S0_SCLK | 50  |
| 13 | SPI1_SCK  | 122 |
| 15 | GPIO12    | 85  |
| 16 | SPI1_CS1  | 126 |
| 18 | SPI1_CS0  | 125 |
| 22 | SPI1_MISO | 123 |
| 29 | GPIO01    | 105 |
| 31 | GPIO11    | 106 |
| 32 | GPIO07    | 41  |
| 33 | GPIO13    | 43  |
| 35 | I2S0_FS   | 53  |
| 36 | UART1_CTS | 113 |
| 37 | SPI1_MOSI | 124 |
| 38 | I2S0_SDIN | 52  |
| 40 | I2S0_SDOUT| 51  |

Pins 1/17 are 3V3, 2/4 are 5V, and 6/9/14/20/25/30/34/39 are GND.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


![AI host relay wiring](gallery/wiring-host-relay.svg)

1. Run `gpioinfo` on the host and pick a line from the table that is not marked `[used]`.
2. Wire pin 31 (line 106) → relay SIG, pin 1 (3V3) → VCC, pin 6 (GND) → GND. To test first, connect an LED with a resistor between pin 31 and GND instead.
3. Connect relay COM and NO to the door controller's unlock input (use COM and NC for a lock that opens on power loss).
4. In the form, set GPIO Interface `libgpiod`, GPIO Chip `gpiochip0`, GPIO Line Offset `106`, Active Level, Relay Contact and Fail Mode.

### Troubleshooting

| Issue | Solution |
|---|---|
| `/dev/gpiochip0 does not exist on this box` | Run `gpioinfo` and enter the chip name it lists. |

### Target {#p2_rk3588 type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/p2_rk3588.yaml}

Deploys the RKNN FP16 face recognition stack and `access-node` on a reComputer RK3588 (6 TOPS NPU). Requires Docker, Rockchip `rknpu2` (2.3.x), and `rknn_toolkit_lite2` under system Python 3, plus internet access for the pinned container image and RK3588 `.rknn` weights (for offline boards, see Troubleshooting).

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).

![AI host relay wiring](gallery/wiring-host-relay.svg)

1. Run `gpioinfo` on the RK3588 host and select a free GPIO line (default **GPIO Interface = libgpiod**, **GPIO Chip = gpiochip0**).
2. Wire the selected GPIO line → relay SIG, 3.3 V → VCC, GND → GND. Test with an LED and series resistor before connecting the relay.
3. Connect relay COM and NO to the door controller's unlock input (COM and NC for a fail-safe magnetic lock).
4. Keep **Door Device** set to **AI host** in Step 1 so the signed face library carries `insightface:scrfd500m+mbf512@onnx-fp32`, then deploy.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so not found` or `rknnlite is not importable` | Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`, then redeploy. |
| `download failed` or `sha256 mismatch` | Confirm access to `sensecraft-statics.seeed.cc`, or pre-stage the verified RK3588 `.rknn` files in `models/` / supply `model_base_url`. |
| Offline / air-gapped image pull fails | Pre-load the container images pinned in `devices/p2_rk3588.yaml` or override `face_rec_api_image` / `access_node_image` to a private registry. |
| `model_tag mismatch` | Redeploy Step 1 with **Door Device = AI host** so `cloud_facedb` signs `insightface:scrfd500m+mbf512@onnx-fp32`. |

### Target {#p2_rk3576 type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/p2_rk3576.yaml}

Deploys the RKNN FP16 face recognition stack and `access-node` on a reComputer RK3576 (6 TOPS NPU). Requires Docker, Rockchip `rknpu2` (2.3.x), and `rknn_toolkit_lite2` under system Python 3, plus internet access for the pinned container image and RK3576 `.rknn` weights (for offline boards, see Troubleshooting).

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).

![AI host relay wiring](gallery/wiring-host-relay.svg)

1. Run `gpioinfo` on the RK3576 host and select a free GPIO line (default **GPIO Interface = libgpiod**, **GPIO Chip = gpiochip0**).
2. Wire the selected GPIO line → relay SIG, 3.3 V → VCC, GND → GND. Test with an LED and series resistor before connecting the relay.
3. Connect relay COM and NO to the door controller's unlock input (COM and NC for a fail-safe magnetic lock).
4. Keep **Door Device** set to **AI host** in Step 1 so the signed face library carries `insightface:scrfd500m+mbf512@onnx-fp32`, then deploy.

### Troubleshooting

| Issue | Solution |
|---|---|
| `librknnrt.so not found` or `rknnlite is not importable` | Install Rockchip `rknpu2` runtime (2.3.x) and `rknn_toolkit_lite2` under system `python3`, then redeploy. |
| `download failed` or `sha256 mismatch` | Confirm access to `sensecraft-statics.seeed.cc`, or pre-stage the verified RK3576 `.rknn` files in `models/` / supply `model_base_url`. |
| Offline / air-gapped image pull fails | Pre-load the container images pinned in `devices/p2_rk3576.yaml` or override `face_rec_api_image` / `access_node_image` to a private registry. |
| `model_tag mismatch` | Redeploy Step 1 with **Door Device = AI host** so `cloud_facedb` signs `insightface:scrfd500m+mbf512@onnx-fp32`. |

## Step 4: Deploy the Access Node (MQTT Relay Mode) {#p3_mqtt_relay type=docker_deploy required=false config=devices/p3_mqtt_relay.yaml}

Use this step instead of Step 3 when the AI host is away from the door or serves several doors over MQTT to a separate relay node (XIAO ESP32-S3 or reComputer R1000).

> **Not usable in this version:** the access node cannot send unlock commands to an MQTT relay yet, so neither a face nor remote unlock moves the relay. Wire the relay to the host and use Step 3.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- Docker and the compose plugin on the host.
- The MQTT broker (Step 1 server, port 1883) reachable from the host.
- The relay node running and connected to the broker, with a Relay ID unique on the site.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


![XIAO ESP32-S3 relay wiring](gallery/wiring-xiao-relay.svg)

1. XIAO ESP32-S3: wire the relay firmware's GPIO → relay SIG, 3V3 → VCC, GND → GND; confirm the GPIO with a multimeter before wiring.
2. reComputer R1000: wire the relay to the output behind the Modbus Point ID you enter in the form.
3. Connect relay COM and NO to the door controller's unlock input (use COM and NC for a lock that opens on power loss).
4. In the form, set Relay Backend, Relay ID, Relay Contact and Fail Mode.

### Troubleshooting

| Issue | Solution |
|---|---|
| `Cannot reach the MQTT broker` | Check the host can reach the server on port 1883. |
| `No retained state from relay` | The relay node has not connected to the broker. Check its network and Relay ID. |
| Unlock accepted, relay does not click | Subscribe to `access/v1/relay/<id>/state` and read `result` (`duplicate`, `expired` or `rejected`). |
| The door opens by itself after a power cut | Something publishes to `access/v1/relay/<id>/set` with retain on. Turn retain off. |
| Pulse width rejected | Use 500–5000 ms. |

### Target {#p3_mqtt_remote type=remote config=devices/p3_mqtt_relay.yaml default=true}

Deploy to the remote AI host; unlock commands go over MQTT to the relay node.

### Target {#p3_mqtt_local type=local config=devices/p3_mqtt_relay.yaml}

Deploy to this computer; unlock commands go over MQTT to the relay node.

## Step 5: Check the Library Reached the Device {#p2_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

Check on the console's Devices page that the door device uses the version you just published.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The door device is powered on and online.
- At least one person enrolled.

### Troubleshooting

| Issue | Solution |
|---|---|
| `desired_version` behind the server's `current` | Wait 30 s and reload the page. |
| `active_version` behind `desired_version` | Read `last_error`. Usually the match threshold differs from Step 1; redeploy the device step with the same value. |
| `signature.verified` is `null` | Normal. Signature failures appear in `last_error`. |
| `clock.valid` is `false` | Normal on devices without NTP. |
| A person listed under `only_on_device` | Someone enrolled on the device directly; the next version overwrites it. |
| The page is empty | No device has reported yet. Check the door device is online. |

## Step 6: Verify the Door {#p2_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

Test the door: an enrolled person opens it, a photo does not, remote unlock works.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/#how-to-deploy-on-site).


- The door controller connected and at least one person enrolled.
- A printed photo of that person.
- The admin token from Step 1, to enter on the console's login page.

### Deployment Complete

1. Stand in front of the camera as an enrolled person: the relay clicks once and the console shows an allowed event.
2. Step back and forward right away: the console shows `debounced` and the relay does not click again.
3. Hold up the printed photo: the console shows `liveness_failed` and the relay does not click.
4. On the console's Devices page, click unlock: the relay clicks once and the receipt shows `executed`.
5. Delete a person: within 30 s the door no longer opens for them, and rolling back to a version that still contains them is refused.
6. Before real use: switch the MQTT broker to TLS with per-device accounts, and put the console behind HTTPS.

### Troubleshooting

| Issue | Solution |
|---|---|
| A photo opens the door | Take the door out of service and check the recognition service `/health` reports liveness `loaded`. |
| Receipt says `executed` but the relay does not click | Check the relay wiring and the pin set on the device. |
| Relay clicks twice per approach | Increase the debounce window on the device, then test again. |
| Audit verification fails | Keep the log file and check whether two processes write to it. |
| Container restarts in a loop | Run `docker logs usa-access-node` to see the rejected setting. |

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/unmanned-store-face-access/)
