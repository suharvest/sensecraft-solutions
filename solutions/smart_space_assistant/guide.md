## Preset: Voice Dialog & Agent {#voice_agent}

Experience low-latency streaming voice conversation with minimal hardware (one SenseCAP Watcher and a USB-C cable): connect Watcher to 2.4 GHz Wi-Fi, link to the SenseCraft AI platform via a 6-digit code, configure custom agent personalities, and start natural conversations.

- **Hardware:** SenseCAP Watcher, USB-C data cable; optional edge computer (e.g. reComputer R1100).
- **Network:** 2.4 GHz Wi-Fi.
- **Account:** [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/) (free registration) or [Xiaozhi App](https://github.com/78/xiaozhi-esp32).

## Step 1: Flash Xiaozhi Firmware {#voice_esp32 type=esp32_usb required=true config=devices/watcher_esp32.yaml}

Flash the Xiaozhi voice controller firmware onto Watcher.

### Prerequisites

**If you may ever go back to the original SenseCAP firmware, back up the factory data before you click the flash button.** Flashing erases the factory data stored in Watcher: its serial number, device ID (EUI) and keys. Xiaozhi firmware does not use this data, so you can skip the backup if you will stay on Xiaozhi. The original SenseCAP firmware needs it to connect to the SenseCraft cloud, and we have no way to recover it without a backup.

A Watcher that has been flashed with Xiaozhi before may have lost its factory data already. Checking the backup file, as shown below, tells you.

**Install esptool.** Install [Python](https://www.python.org/downloads/) 3.10 or later and open a terminal. On Windows:

`py -m pip install esptool`

On macOS or Linux:

`python3 -m venv ~/esptool-env && . ~/esptool-env/bin/activate && python -m pip install esptool`

In the commands below, type `py` instead of `python` on Windows.

**Find the port.** Connect Watcher over USB-C and list the serial ports. On Windows, use the port whose name contains **SERIAL-B**; on macOS or Linux, use the higher-numbered of the two Watcher ports.

`python -m serial.tools.list_ports -v`

**Back up.** Replace `PORT` with that port, for example `COM5` or `/dev/ttyACM1`.

`python -m esptool --chip esp32s3 --port PORT --baud 2000000 --no-stub read_flash 0x9000 204800 nvsfactory-watcher01.bin`

**Check the backup file.**

`python -c "d=open('nvsfactory-watcher01.bin','rb').read(); print('BLANK' if not d.strip(bytes([255])) else 'FACTORY DATA FOUND' if b'EUI_SK' in d else 'NO FACTORY DATA')"`

- `FACTORY DATA FOUND`: the backup is usable.
- `BLANK` (every byte is 0xFF) or `NO FACTORY DATA`: this Watcher has no factory data left to save.

**Store it safely.** Use a different file name for each Watcher. Do not share the files: they contain the device keys.

**To go back later,** flash the [original SenseCAP firmware](https://github.com/Seeed-Studio/OSHW-SenseCAP-Watcher/blob/main/Firmware/README.md), then write the backup to the same Watcher it came from:

`python -m esptool --chip esp32s3 --port PORT write_flash 0x9000 nvsfactory-watcher01.bin`

Official references: [backing up the factory data](https://wiki.seeedstudio.com/build_watcher_development_environment/), [writing it back](https://wiki.seeedstudio.com/sensecap_watcher_for_muse/).

### Wiring

![Connect Device](gallery/watcher.svg)

1. Connect Watcher to your computer via USB-C cable.
2. Select the SERIAL-B COM port (Windows) or the higher-numbered port (macOS/Linux).
3. Click the flash button to write the firmware.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Serial port not found | Use a data-capable USB-C cable (not charge-only) or another USB port |
| Wrong serial port selected (no response or immediate failure) | Select the other CH342 serial port in the list and retry |
| Flashing hangs or fails | Hold BOOT, press RESET once, release BOOT, then click flash again |

---

## Step 2: Connect Watcher & Get 6-Digit Code {#voice_network type=manual required=true}

1. Power on Watcher and connect to 2.4 GHz Wi-Fi via phone AP setup (Watcher-XXXX).
2. Once connected, Watcher restarts and displays a **6-digit pairing code** on screen.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Watcher-XXXX hotspot does not appear or Wi-Fi setup fails | Watcher supports 2.4 GHz Wi-Fi only; use a 2.4 GHz network and repeat the phone AP setup. |
| No 6-digit code on screen | The code is shown after Watcher joins Wi-Fi and restarts; wait for the restart to finish. |

---

## Step 3: Bind to SenseCraft AI & Start Voice Dialog {#voice_agent_setup type=manual required=true verify=true}

1. Log in to [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/device/local/37/).
2. In Models, find SenseCAP Watcher, select "Watcher Agent" -> "Bind Device", and enter the 6-digit code.
3. Click "Create" to build a new agent (e.g. Workstation Assistant or Receptionist), configuring system prompt and voice.
4. Say the wake word "Xiaozhi Xiaozhi" or speak directly to experience low-latency streaming conversation.
5. (Optional Workstation Link) In Agent Settings, scroll down to "MCP Setting" to get the WebSocket endpoint and connect business backends.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Binding code is rejected | Enter the 6-digit code currently shown on the Watcher screen, under Models -> SenseCAP Watcher -> Watcher Agent -> Bind Device. |
| No response to the wake word | Say "Xiaozhi Xiaozhi" clearly, or speak directly; check Watcher is online on 2.4 GHz Wi-Fi. |
| MCP endpoint not visible | Open Agent Settings and scroll down to "MCP Setting". |

---

## Preset: Proactive Vision Wake {#vision_wake}

Add "eyes" to voice conversation: camera-based proactive visual wake-up greets you upon seeing you and initiates voice conversation, while explaining and tuning key vision detection parameters (threshold, duration, cooldown interval, and mode) over voice.

### Prerequisites

- SenseCAP Watcher already flashed with Xiaozhi firmware, connected to 2.4 GHz Wi-Fi, and paired with SenseCraft AI / Xiaozhi platform (completed via Preset 1: Voice Dialog & Agent). Active voice interaction is required for spoken parameter tuning and proactive greetings.

## Step 1: Enable Face Detection and Experience Proactive Greeting {#vision_wake_intro type=manual required=true verify=true}

Enable face detection and walk up to Watcher to trigger the proactive greeting.

### Wiring

1. Confirm vision detection mode: say to Watcher "Enable face detection" or "Set vision mode to 1" (`self.vision.mode: 1`). Watcher confirms entering on-device person/face detection mode.
2. Place the configured Watcher on your desk at face height (distance ~0.5 to 1.5 m).
3. Walk up to Watcher and pause for longer than the validation duration (default 3 s):
   - When the camera detects a person present, Watcher switches expressions and greets you proactively (e.g. "Hello! Good to see you!"), entering conversation without requiring a wake word.

### Troubleshooting

| Symptom | Fix |
|---|---|
| No proactive greeting | Confirm vision mode 1 is active (say "Enable face detection"), stay in front of Watcher longer than the validation duration (default 3 s) at about 0.5-1.5 m. |
| Greeting stops after one conversation | A cooldown interval applies after a conversation ends; wait for it to elapse or shorten it in the next step. |

---

## Step 2: Voice Query & Parameter Adjustment {#vision_wake_params type=manual required=true}

During the conversation, ask Watcher about its vision settings:

| Say to Watcher | Effect |
|---|---|
| "Query vision parameters" | Reports threshold, duration and cooldown interval |
| "Set detection threshold to 80" | `threshold`, 0-100; higher values reduce false triggers |
| "Set duration to 2 seconds" | `duration`, 0-60 s of presence before detection is confirmed |
| "Set cooldown interval to 10 seconds" | `interval`, 0-60 s wait after a conversation before re-waking |
| "Switch to face detection mode" / "Turn off vision wake" | `mode`: 0=off, 1=person, 2=face recognition, 3=familiar mute |

### Troubleshooting

| Symptom | Fix |
|---|---|
| Value is not accepted | Ranges are `threshold` 0-100, `duration` 0-60 s, `interval` 0-60 s, `mode` 0-3. |
| Too many false greetings | Raise `threshold` or `duration`, or increase `interval`. |

---

## Preset: On-Device Face Recognition {#face_recognition}

Go from detecting "a person" to recognising "who they are": activate the Himax WE2 NPU to run SCRFD and MobileFaceNet on-device, recognise registered faces by name, and maintain a local database of up to 20 people in NVS.

### Prerequisites

- SenseCAP Watcher connected to computer via USB-C data cable.
- Watcher already flashed with Xiaozhi firmware, connected to 2.4 GHz Wi-Fi, and paired with SenseCraft AI / Xiaozhi platform (completed via Preset 1: Voice Dialog & Agent). Active voice dialog is required for named greeting responses and recognition queries.

## Step 1: Flash Himax WE2 AI Models {#face_himax type=himax_usb required=true config=devices/watcher_himax.yaml}

1. Connect Watcher and select the SERIAL-A port (the lower-numbered port on macOS/Linux, e.g. `ttyACM0`).
2. Flash Himax WE2 AI models (SCRFD 500M + MobileFaceNet 128D).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Port not found | Select the lower-numbered port (SERIAL-A, e.g. `ttyACM0`) with a data-capable USB-C cable; SERIAL-B is the ESP32-S3 port used in Step 2. |
| Flashing fails | Reconnect the USB-C cable and flash again. |

---

## Step 2: Connect ESP32 Main Controller {#face_esp32 type=esp32_usb required=true config=devices/watcher_esp32.yaml}

Face database embeddings are stored in ESP32-S3 local NVS flash:
1. Select the SERIAL-B port (the ESP32-S3 serial port).
2. If already flashed in stage 1, select the port to connect; if not, flash the Xiaozhi firmware.

### Prerequisites

**If you may ever go back to the original SenseCAP firmware, back up the factory data before you click the flash button.** Flashing erases the factory data stored in Watcher: its serial number, device ID (EUI) and keys. Xiaozhi firmware does not use this data, so you can skip the backup if you will stay on Xiaozhi. The original SenseCAP firmware needs it to connect to the SenseCraft cloud, and we have no way to recover it without a backup.

A Watcher that has been flashed with Xiaozhi before may have lost its factory data already. Checking the backup file, as shown below, tells you.

**Install esptool.** Install [Python](https://www.python.org/downloads/) 3.10 or later and open a terminal. On Windows:

`py -m pip install esptool`

On macOS or Linux:

`python3 -m venv ~/esptool-env && . ~/esptool-env/bin/activate && python -m pip install esptool`

In the commands below, type `py` instead of `python` on Windows.

**Find the port.** Connect Watcher over USB-C and list the serial ports. On Windows, use the port whose name contains **SERIAL-B**; on macOS or Linux, use the higher-numbered of the two Watcher ports.

`python -m serial.tools.list_ports -v`

**Back up.** Replace `PORT` with that port, for example `COM5` or `/dev/ttyACM1`.

`python -m esptool --chip esp32s3 --port PORT --baud 2000000 --no-stub read_flash 0x9000 204800 nvsfactory-watcher01.bin`

**Check the backup file.**

`python -c "d=open('nvsfactory-watcher01.bin','rb').read(); print('BLANK' if not d.strip(bytes([255])) else 'FACTORY DATA FOUND' if b'EUI_SK' in d else 'NO FACTORY DATA')"`

- `FACTORY DATA FOUND`: the backup is usable.
- `BLANK` (every byte is 0xFF) or `NO FACTORY DATA`: this Watcher has no factory data left to save.

**Store it safely.** Use a different file name for each Watcher. Do not share the files: they contain the device keys.

**To go back later,** flash the [original SenseCAP firmware](https://github.com/Seeed-Studio/OSHW-SenseCAP-Watcher/blob/main/Firmware/README.md), then write the backup to the same Watcher it came from:

`python -m esptool --chip esp32s3 --port PORT write_flash 0x9000 nvsfactory-watcher01.bin`

Official references: [backing up the factory data](https://wiki.seeedstudio.com/build_watcher_development_environment/), [writing it back](https://wiki.seeedstudio.com/sensecap_watcher_for_muse/).

### Troubleshooting

| Symptom | Fix |
|---|---|
| Port not found | Select the SERIAL-B port (ESP32-S3), not the Himax port used in Step 1. |
| Face database is not available | The database is stored in ESP32-S3 NVS; if the Xiaozhi firmware was not flashed earlier, flash it in this step first. |

---

## Step 3: Enrol Face Database {#face_enroll type=serial_camera config=devices/face_enroll.yaml required=true}

Connect via USB to manage the local face database:

1. Click **Connect** to start real-time camera preview (reads from Himax port).
2. Click **Enrol** in the Face Database panel (reads/writes NVS via ESP32 port) and enter a name.
3. Face the camera in good lighting for ~5 seconds to extract the 128D embedding.
4. Up to 20 faces stored in on-device NVS.

---

## Step 4: Switch to Face Recognition Mode & Greet {#face_demo type=manual required=true}

Disconnect the USB cable so Watcher runs standalone, then switch to recognition mode.

### Wiring


1. **Enable Recognition Mode**: Say to Watcher "Enable face recognition" or "Set vision mode to 2" (`self.vision.mode: 2`).
2. **Familiar Greeting:** When an enrolled person approaches, Watcher extracts features locally and greets them by name (e.g. "Hello, John!").
3. **Stranger Alert:** When an unrecognised person approaches, Watcher notes an unknown visitor.
4. **Voice Commands:**
   - "Who do you know?": lists enrolled names.
   - "Can you recognise me?": captures live frame and tests recognition.
   - "Enable familiar mode": mutes greetings for known faces (`mode: 3`); only alerts on strangers.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Watcher does not greet by name | Confirm recognition mode 2 is active (say "Enable face recognition") and the person was enrolled in Step 3. |
| Known people are not greeted | Familiar mode (`mode: 3`) mutes greetings for known faces; say "Enable face recognition" to restore mode 2. |

---

## Preset: reTerminal D1001 Touch Agent {#d1001_touch_agent}

Deploy a desktop voice agent on the reTerminal D1001 equipped with an ESP32-P4 processor and an 8-inch capacitive touch screen. Supports on-screen touch Wi-Fi configuration, proactive visual greeting via the onboard camera, and local HTTP notification card push.

- **Hardware:** reTerminal D1001, USB-C data cable, Type-C power supply (5V/3A recommended).
- **Network:** 2.4 GHz Wi-Fi.
- **Account:** [Xiaozhi Console](https://xiaozhi.me) or [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/) (free registration).

## Step 1: Flash D1001 Firmware {#d1001_flash type=esp32_usb required=true config=devices/d1001_esp32.yaml}

Flash the Xiaozhi voice and edge vision firmware onto the reTerminal D1001.

### Wiring and Flashing

1. Connect the reTerminal D1001 to your computer via USB-C cable.
2. Select the automatically detected serial port (ESP32-P4 native USB-Serial-JTAG: `/dev/cu.usbmodem*` on macOS, `/dev/ttyACM*` on Linux, USB JTAG/serial port on Windows).
3. Click the flash button to write the multi-partition firmware.

### Troubleshooting

| Symptom | Solution |
|---|---|
| Serial port not found | Ensure you are using a data-capable USB-C cable and direct USB port (avoid hubs) |
| Flashing interrupted or failed | Unplug and reconnect the USB-C cable, then retry flashing |

---

## Step 2: Touch Network Setup & Device Binding {#d1001_touch_setup type=manual required=true verify=true}

Configure Wi-Fi on the touch screen, bind the device, and test the greeting and card push.

### Wiring

1. **On-Screen Touch Wi-Fi Setup**: After flashing, the device restarts. On initial boot without network configuration, the system automatically displays the Wi-Fi list, or tap the network icon in the top-left corner of the screen to open it. Select your 2.4 GHz Wi-Fi network and enter the password using the on-screen soft keyboard to connect.
2. **Platform Access & Binding**: Once connected, the screen displays a **6-digit pairing code**. Log in to the [Xiaozhi Console](https://xiaozhi.me) or [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/), enter the 6-digit verification code under device management to complete binding, and start voice conversations.
3. **Visual Proactive Greeting & Card Push**:
   - **Mode 1 Edge Vision Greeting**: While the device is idle, the onboard camera detects human presence locally using the esp-dl face detection model and automatically triggers a proactive voice greeting to start a conversation. A cooldown period is included to avoid repeated interruptions within a short window.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Wi-Fi list is not displayed | Tap the network icon in the top-left corner of the screen; only 2.4 GHz networks can be used. |
| No 6-digit code shown | The code appears after the device joins Wi-Fi; enter it in the Xiaozhi Console or SenseCraft AI platform under device management. |
| Card push request fails | Use the IP shown in the top-left corner, port 8080, from a computer on the same LAN. |

### Deployment Complete

**Local card push**: Once the device connects to Wi-Fi, its local IP (e.g. `192.168.x.x`) is displayed in the top-left corner of the screen. Supports pushing cards over port 8080 on the same local network. Minimal verification command:
```bash
curl -X POST http://<DEVICE_IP>:8080/panel/markdown \
  -H "Content-Type: application/json" \
  -d '{"text":"# Hello, D1001\nConnected to LAN!"}'
```

---

## Preset: Display Cast {#display_cast}

Show Watcher conversations live on a TV or monitor. A display service runs on a host in your network; you open its page in a browser and connect it to the Watcher by IP address.

- **Hardware:** SenseCAP Watcher, USB-C data cable, a TV or monitor, and one display host.
- **Display host:** a [reComputer R1100](https://wiki.seeedstudio.com/recomputer_r1100_intro/) (HDMI output, power adapter sold separately), or your own ARM64 Linux host with Docker (`uname -m` prints `aarch64`). The service image is ARM64 only: x86 PCs cannot run it, and Docker Desktop on macOS or Windows is not supported.
- **Network:** Watcher on 2.4 GHz Wi-Fi, on the same local network as the display host.
- **Account:** [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/) (free registration).
- **What was checked:** the display service ran on an ARM64 Linux host, and a simulated Watcher client connected by IP; chat text, reply audio, full screen, background images and disconnect worked. Try the connection with your own Watcher and screen before an event.

## Step 1: Flash Xiaozhi Firmware {#cast_esp32 type=esp32_usb required=true config=devices/watcher_esp32.yaml}

Display cast is built into the same firmware as the voice and face recognition packages. If this Watcher already runs firmware from this page, skip this step and the next one: flashing again clears its Wi-Fi settings and enrolled faces.

### Prerequisites

**If you may ever go back to the original SenseCAP firmware, back up the factory data before you click the flash button.** Flashing erases the factory data stored in Watcher: its serial number, device ID (EUI) and keys. Xiaozhi firmware does not use this data, so you can skip the backup if you will stay on Xiaozhi. The original SenseCAP firmware needs it to connect to the SenseCraft cloud, and we have no way to recover it without a backup.

A Watcher that has been flashed with Xiaozhi before may have lost its factory data already. Checking the backup file, as shown below, tells you.

**Install esptool.** Install [Python](https://www.python.org/downloads/) 3.10 or later and open a terminal. On Windows:

`py -m pip install esptool`

On macOS or Linux:

`python3 -m venv ~/esptool-env && . ~/esptool-env/bin/activate && python -m pip install esptool`

In the commands below, type `py` instead of `python` on Windows.

**Find the port.** Connect Watcher over USB-C and list the serial ports. On Windows, use the port whose name contains **SERIAL-B**; on macOS or Linux, use the higher-numbered of the two Watcher ports.

`python -m serial.tools.list_ports -v`

**Back up.** Replace `PORT` with that port, for example `COM5` or `/dev/ttyACM1`.

`python -m esptool --chip esp32s3 --port PORT --baud 2000000 --no-stub read_flash 0x9000 204800 nvsfactory-watcher01.bin`

**Check the backup file.**

`python -c "d=open('nvsfactory-watcher01.bin','rb').read(); print('BLANK' if not d.strip(bytes([255])) else 'FACTORY DATA FOUND' if b'EUI_SK' in d else 'NO FACTORY DATA')"`

- `FACTORY DATA FOUND`: the backup is usable.
- `BLANK` (every byte is 0xFF) or `NO FACTORY DATA`: this Watcher has no factory data left to save.

**Store it safely.** Use a different file name for each Watcher. Do not share the files: they contain the device keys.

**To go back later,** flash the [original SenseCAP firmware](https://github.com/Seeed-Studio/OSHW-SenseCAP-Watcher/blob/main/Firmware/README.md), then write the backup to the same Watcher it came from:

`python -m esptool --chip esp32s3 --port PORT write_flash 0x9000 nvsfactory-watcher01.bin`

Official references: [backing up the factory data](https://wiki.seeedstudio.com/build_watcher_development_environment/), [writing it back](https://wiki.seeedstudio.com/sensecap_watcher_for_muse/).

### Wiring

![Connect Device](gallery/watcher.svg)

1. Connect Watcher to your computer via USB-C cable.
2. Select the SERIAL-B COM port (Windows) or the higher-numbered port (macOS/Linux).
3. Click the flash button to write the firmware.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Serial port not found | Use a data-capable USB-C cable (not charge-only) or another USB port |
| Wrong serial port selected (no response or immediate failure) | Select the other CH342 serial port in the list and retry |
| Flashing hangs or fails | Hold BOOT, press RESET once, release BOOT, then click flash again |

---

## Step 2: Connect Watcher and Bind the Agent {#cast_pair type=manual required=true}

1. Power on Watcher and connect it to 2.4 GHz Wi-Fi via the phone AP setup (Watcher-XXXX).
2. Watcher restarts and shows a **6-digit pairing code**.
3. Log in to [SenseCraft AI Platform](https://sensecraft.seeed.cc/ai/device/local/37/), select SenseCAP Watcher -> "Watcher Agent" -> "Bind Device", and enter the code.
4. Click "Create" to build an agent, then say "Xiaozhi Xiaozhi" and check that Watcher answers.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Watcher-XXXX hotspot does not appear or Wi-Fi setup fails | Watcher supports 2.4 GHz Wi-Fi only; use a 2.4 GHz network and repeat the phone AP setup. |
| No 6-digit code on screen | The code is shown after Watcher joins Wi-Fi and restarts; wait for the restart to finish. |

---

## Step 3: Deploy the Display Service {#display_service type=docker_deploy required=true config=devices/display_service_deploy.yaml}

Start the display service on the host that will feed your screen. It listens on port 8765.

### Target {#display_service_r1100 type=remote device=recomputer_r11 device_name="reComputer R1100" config=devices/display_service_deploy.yaml default=true}

Deploy over SSH to a reComputer R1100.

### Wiring

![Architecture](gallery/architecture.svg)

1. Connect the R1100 to power, to your network, and to the TV or monitor over HDMI.
2. Enter its IP address and SSH credentials.
3. Leave Host LAN IP empty unless the R1100 runs a VPN or has more than one network connection.
4. Click Deploy.

### Target {#display_service_remote type=remote device=generic_arm64_host device_name="Your Own ARM64 Linux Host" config=devices/display_service_deploy.yaml}

Deploy over SSH to your own ARM64 Linux host.

### Wiring

1. On the host, run `uname -m`; it must print `aarch64`. Docker must be installed and running.
2. Connect the host to the same network as Watcher, and to the TV or monitor over HDMI. The screen can also be any other device on the network that has a browser.
3. Enter the host's IP address and SSH credentials.
4. Fill in Host LAN IP if the host runs a VPN or proxy, or has more than one network connection.
5. Click Deploy.

### Target {#display_service_local type=local device=generic_arm64_host device_name="Your Own ARM64 Linux Host" config=devices/display_service_deploy.yaml}

Deploy on this machine, which must be an ARM64 Linux host with Docker.

### Wiring

1. Run `uname -m`; it must print `aarch64`.
2. Fill in Host LAN IP if this machine runs a VPN or proxy, or has more than one network connection.
3. Click Deploy.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `no matching manifest for linux/amd64` | The host is x86. Use a reComputer R1100 or another ARM64 Linux host. |
| SSH connection failed | Check the IP address, user name and password. |
| Port 8765 is busy | Stop the other service that uses this port, then deploy again. |

---

## Step 4: Connect Watcher to the Screen {#cast_start type=manual required=true verify=true}

The first connection is made from the display page, whose settings panel is in Chinese. The current firmware does not support saying "cast to" followed by a display name.

### Wiring

1. Find Watcher's IP address in your router's device list. Opening `http://<watcher-ip>/api/status` in a browser returns a line that starts with `{"casting":`.
2. On the screen, open `http://<host-ip>:8765` in a browser and click the page once. The click also allows the browser to play audio.
3. Click the gear icon (top left), then the blue-outlined button at the top of the panel, which searches for devices. The current firmware does not announce itself, so no device is listed; click the blue link that appears under the button to enter an IP address by hand.
4. Type Watcher's IP address and click the button next to the field. The status badge above turns green.
5. Close the panel, press `F` for full screen, and talk to Watcher. The conversation text appears on the screen.

### Troubleshooting

| Symptom | Fix |
|---|---|
| "Cannot reach device" when connecting | Check Watcher's IP address, and that the router does not isolate Wi-Fi clients from each other. |
| "Failed to connect" when connecting | Watcher cannot reach the host. Allow TCP port 8765 in the host firewall; if the host runs a VPN or proxy, deploy Step 3 again with Host LAN IP filled in and confirm replacing the existing container. |
| Text appears but there is no sound | Click the page once and check the screen volume. |

### Deployment Complete

- **Stop casting:** a connection made by IP address has no disconnect button on the page. Run this from any computer on the network:

```bash
curl -X POST http://<host-ip>:8765/api/cast/stop \
  -H "Content-Type: application/json" \
  -d '{"ip":"<watcher-ip>"}'
```

- **Access:** the display page has no login. Keep it on a network you trust.
- **Narrate mode (optional):** click the gear icon and turn on the switch below the connection section. Set a default background image, or press `N` to switch the mode on and off. To let the agent change images during a conversation, paste the WebSocket endpoint from Agent Settings -> "MCP Setting", add keyword and image pairs, and save; then open the panel again and click ▶. The agent decides when to switch.
