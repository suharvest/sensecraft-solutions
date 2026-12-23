## Preset: Smart Home Control Panel {#smart_home_panel}

Flash your dedicated smart home touch panel over USB and integrate it into Home Assistant on your local network — select **reTerminal E1003** (glare-free e-paper), **SenseCAP Indicator** (compact color touch), or **reTerminal D1001** (800x1280 flagship color touch with PocketJS).

## Step 1: Install Panel Firmware {#flash_panel type=esp32_usb required=true verify=true config=devices/e1003_usb.yaml}

Choose your panel model below, connect it via USB, select its serial port, and click **Deploy** to download, flash, and verify the factory firmware.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Serial port not listed | Use a data-capable USB cable, click **Refresh**, or enter the serial port manually; make sure the selected mode matches your panel hardware. |
| Flashing fails or times out | Close other serial monitors using the port, check USB power stability, and retry without enabling full-chip erase. |

### Mode: reTerminal E1003 (E-paper) {#e1003_usb device=reterminal_e_series device_name="reTerminal E1003" config=devices/e1003_usb.yaml default=true}

Download and flash the E1003 e-paper firmware at 115200 baud (1,325,184 bytes, SHA-256 `fc89d3b3a1091fb883e24a17b4572920fb9e6daeda7e445f81b029d10c9ac17c`, offset `0x0`, preserves NVS).

**After flashing:**
1. **Wi-Fi**: Join the `reterminal-e1003-xxxxxx` hotspot shown on the panel (no password), open `192.168.4.1`, and pick your 2.4 GHz Wi-Fi. The panel then shows its IP and `HA WAITING`.
2. **Home Assistant**: Run Step 3 (`reTerminal E1003` mode), or add the **ESPHome** integration with the panel IP (port `6053`). The panel shows `HA CONNECTED`. No API key or extra permission is needed.
3. **Controls**: Tap the Wi-Fi area twice within 8 s to change Wi-Fi (pairing is kept; if Home Assistant does not reconnect, use **Reconfigure** on the ESPHome entry to enter the new IP); press the green button once for a full refresh or hold 3 s to restart.

### Prerequisites

- A reTerminal E1003 panel and a USB data cable (connected to the E1003 carrier's USB-UART port).

### Troubleshooting

| Issue | Action |
| --- | --- |
| Device serial port not found | Click Refresh; use a data-capable USB cable; close other programs using the port |
| Write failed | Check the error message and retry; do not erase NVS |
| Stays at `HA WAITING` | Put Home Assistant on the same LAN and add ESPHome by the IP on the screen |
| Light does not respond | Make sure the automation uses the blueprint and all three entities come from this panel |

### Mode: SenseCAP Indicator (Color Touch) {#indicator_usb device=sensecap_indicator device_name="SenseCAP Indicator" config=devices/indicator_usb.yaml}

Connect the Indicator's USB-C port, select the serial port (enter it manually if not listed), click **Deploy**, and keep it connected until verification finishes.

**After flashing:**
1. On the device screen, join your 2.4 GHz Wi-Fi (**Settings**) and note the IP shown in Settings.
2. Run Step 3 (`SenseCAP Indicator` mode), or add the **ESPHome** integration in Home Assistant with that IP and port `6053` (leave the encryption key blank only on a trusted LAN — without a key the connection is plaintext and anyone on the LAN can read and control the panel; otherwise set a key with `native psk <base64>` on the serial console and enter the same key in Home Assistant).
3. The device page exposes 12 entities (temperature, humidity, CO2, tVOC, 6 switches, 2 numbers); Home Assistant does not create dashboard cards for them automatically, so add the cards you want. Optional MQTT keeps topics `indicator/sensor`, `indicator/switch/set`, and `indicator/switch/state` (configure in Settings -> MQTT broker or `setmqtt`).

### Prerequisites

- A SenseCAP Indicator (D1 / D1S / D1Pro / D1L) and a USB-C data cable.

### Troubleshooting

| Issue | Action |
| --- | --- |
| Device serial port not found | Refresh or enter the port manually; use a data-capable USB cable |
| Device not discovered in Home Assistant | Add ESPHome manually with the Indicator's IP and port `6053` (discovery needs mDNS on the LAN) |

### Mode: reTerminal D1001 (Flagship Touch) {#d1001_usb device=reterminal_d1001 device_name="reTerminal D1001" config=devices/d1001_usb.yaml}

Flash the factory PocketJS firmware to the reTerminal D1001 ESP32-P4 at 460800 baud (11,689,192 bytes, SHA-256 `72e25050d1f1c0d0f02dbc11cc249ab93e3ff8a57ef176f681ce8fbf5085950d`, offset `0x0`, DIO 80MHz 16MB layout, preserves storage partition).

**After flashing:**
1. **Display & Viewport**: Boots into the factory PocketJS HA dashboard (`400x640` logical viewport on the `800x1280` MIPI-DSI screen at density 2; hardware supports portrait and landscape).
2. **Wi-Fi Setup**: Join your 2.4 GHz Wi-Fi from on-screen **Settings** on the same LAN as Home Assistant.
3. **Home Assistant Link**: In **Settings**, enter your local Home Assistant base URL (e.g. `http://192.168.x.x:8123`) and a Long-Lived Access Token (in Home Assistant, open your **Profile** in the bottom-left corner → **Security** → **Long-Lived Access Tokens** → **Create Token**) — D1001 connects directly without ESPHome (skip Step 3). Onboard RGB LED, side buttons, and RTC (PCF8563 SNTP) work out of the box.

### Prerequisites

- A reTerminal D1001 (ESP32-P4 + ESP32-C6, 800x1280 MIPI-DSI display) and a USB-C data cable.

### Troubleshooting

| Issue | Action |
| --- | --- |
| Device serial port not found | Click Refresh; verify that the USB-C cable supports data; ensure Espressif USB-JTAG/Serial is detected |
| Flashing interrupted or verification fails | Ensure adequate USB power and retry; do not erase the full flash to preserve partition configurations and storage |
| Screen displays HA disconnected | Verify panel Wi-Fi connectivity and confirm the panel and HA host can communicate over LAN; recheck HA Base URL and Token |

---

## Step 2: Deploy Home Assistant (Optional) {#deploy_ha type=docker_deploy required=false config=devices/ha_host.yaml}

Deploy a Home Assistant instance on your local or remote Docker host. If Home Assistant is already running on port 8123, this step automatically detects it and skips.

> **Platform Constraint**: The Home Assistant container relies on native host networking (`network_mode: host`) for mDNS and LAN device discovery. **Local installation is supported on Linux hosts only**. On macOS or Windows environments, Docker Desktop cannot provide native host networking: please **uncheck this step to skip it**, select `ha_remote` to deploy to an independent Linux host (such as a Raspberry Pi or reComputer), or reuse an existing Home Assistant instance on your network.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Home Assistant is already running on port 8123 | The step detects the running instance and skips installation; continue to the next step. |
| Local install fails on macOS or Windows | The container uses host networking, which Docker Desktop does not provide. Select the remote target (a Linux host such as a Raspberry Pi or reComputer) or reuse an existing Home Assistant. |

### Target {#ha_local type=local device=generic_linux_host config=devices/ha_host.yaml}

Deploy Home Assistant on a local Linux machine using host network mode (Linux host only; skip on macOS/Windows).

### Target {#ha_remote type=remote device=generic_linux_host config=devices/ha_host.yaml default=true}

Deploy Home Assistant on a remote Linux host (e.g. Raspberry Pi, reComputer) over the local network.

---

## Step 3: Connect Panel to Home Assistant via ESPHome (Optional) {#connect_ha type=ha_integration required=false config=devices/ha_integration.yaml}

Automatically register **reTerminal E1003** or **SenseCAP Indicator** in Home Assistant via the ESPHome native config flow API. **If you are using reTerminal D1001, skip this step** and enter your Home Assistant URL + Long-Lived Access Token directly in the panel's on-screen Settings.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Home Assistant login fails | Confirm Home Assistant is reachable from this computer and sign in with an administrator account. |
| Panel cannot be registered | Select the mode matching your panel (**reTerminal E1003** or **SenseCAP Indicator**) and verify the panel is on the same 2.4 GHz LAN; skip this step for **reTerminal D1001**. |

### Mode: reTerminal E1003 {#e1003_ha device=reterminal_e_series device_name="reTerminal E1003" config=devices/ha_integration.yaml default=true}

Automatically add the E1003 ESPHome panel to Home Assistant using the native config flow API.

**After connecting to Home Assistant — sync a light:**
1. [Import the E1003 light-sync blueprint](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FLove4yzp%2Fesphome-reterminal-e1003-workspace%2Fblob%2Fmain%2Fha%2Fblueprints%2Fautomation%2Fe1003_light_sync.yaml) in Home Assistant.
2. Create an automation from the blueprint selecting the target light plus `Main light command`, `Main light state`, and `Main light value` from this E1003 panel.
3. Toggle the light once in Home Assistant to sync the panel display.

### Prerequisites

- E1003 powered on and joined to the same LAN as Home Assistant (2.4 GHz Wi-Fi).
- Home Assistant instance running and reachable with an administrator account.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Home Assistant login fails | Use a Home Assistant administrator account and confirm the instance is reachable from this computer. |
| E1003 panel is not found | Confirm the panel is on 2.4 GHz Wi-Fi on the same LAN, or add ESPHome manually in Home Assistant with the panel IP (port `6053`). |

### Mode: SenseCAP Indicator {#indicator_ha device=sensecap_indicator device_name="SenseCAP Indicator" config=devices/indicator_ha_integration.yaml}

Automatically add the SenseCAP Indicator to Home Assistant as an ESPHome device.

### Prerequisites

- Indicator powered on and joined to the same LAN as Home Assistant (2.4 GHz Wi-Fi), with its IP noted from Settings.
- Home Assistant instance running and reachable with an administrator account.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Home Assistant login fails | Use a Home Assistant administrator account and confirm the instance is reachable from this computer. |
| Indicator is not found | Confirm the Indicator is on the same LAN and the IP matches Settings, or add ESPHome manually in Home Assistant with the Indicator IP (port `6053`). |
