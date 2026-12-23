## Preset: Wio Terminal Weather Station Kit {#default}

Deploy a self-contained desktop weather station on **Wio Terminal** with **Grove BMP280** (barometric pressure) and **Grove DHT11** (temperature & humidity) sensors. Once flashed, the on-device dark-mode LCD dashboard (4 joystick-navigated pages) runs standalone even when offline, with optional Wi-Fi MQTT telemetry to Home Assistant and an optional cloud/industrial upgrade reference for SenseCAP Portal and SenseCAP ONE S700 stations.

| Device | Purpose |
|---|---|
| Wio Terminal | Desktop weather station host: reads sensors, drives the 2.4-inch LCD dashboard, and sends optional Wi-Fi MQTT telemetry |
| Grove BMP280 & Grove DHT11 | Barometric pressure, temperature, and humidity sensors wired to the left (I2C) and right (D0/A0) Grove ports |
| SenseCAP Portal *(optional)* | Cloud platform reference for forwarding telemetry or upgrading later to outdoor SenseCAP ONE S700 stations |

**What you'll get:**
- Completely standalone on-device dark-mode environmental dashboard on the Wio Terminal 2.4" TFT LCD across 4 interactive pages
- Optional Home Assistant integration with auto-discovered entities: temperature, humidity, pressure, illuminance, ambient noise, and Wi-Fi RSSI
- Configurable sensor polling intervals and physical button controls for manual refresh and discovery broadcasts
- Ready-to-use Lovelace YAML dashboard and AI Agent prompt template for instant UI customization
- Cloud onboarding path to SenseCAP Portal and seamless future migration path to industrial SenseCAP ONE weather stations

## Step 1: Flash Wio Weather Firmware {#flash_firmware type=wio_terminal_usb required=true config=devices/wio_terminal_deploy.yaml}

Flash the weather station firmware to the Wio Terminal over USB CDC.

### Prerequisites

1. Connect Wio Terminal to the computer using a USB Type-C data cable.
2. Prepare a 2.4 GHz Wi-Fi SSID/password and an MQTT Broker IP for the Step 1 flashing form (all three fields are required during initial provisioning; if you plan to use only the offline LCD dashboard without Home Assistant, enter placeholder values or keep the default broker IP `192.168.31.1`).
3. Ensure your Home Assistant MQTT Broker (Mosquitto) is reachable on the LAN if you intend to enable Steps 2–4.
4. If automatic detection does not find the bootloader, slide the Wio Terminal power switch down twice quickly to enter bootloader mode (blue LED pulsing).

### Wiring

1. Connect the Grove BMP280 sensor to the **left Grove port (I2C)** using a 4-pin Grove cable.
2. Connect the Grove DHT11 sensor to the **right Grove port (D0/A0)** using a 4-pin Grove cable.
3. Ambient light and noise sensors use the onboard Wio Terminal sensors (zero extra wires).
4. Do not power the Grove Beginner Kit baseboard via its Micro-USB while connected to Wio Terminal to prevent dual-power conflicts.

### Troubleshooting

| Issue | Solution |
|---|---|
| Serial port not found | Check the USB cable for data lines; slide the power switch down twice quickly to enter bootloader mode |
| Bossac flashing fails | Ensure no serial monitor (e.g. Arduino IDE, PuTTY) is locking the serial port |
| Wi-Fi connection fails | This firmware configuration targets 2.4 GHz Wi-Fi (even though the RTL8720DN chipset supports dual-band); connect to a 2.4 GHz SSID and verify credentials |
| Sensors read invalid data | Check Grove cable seating; verify BMP280 is on the left (I2C) and DHT11 is on the right (D0) |

---

## Step 2: Configure Home Assistant & Dashboard {#ha_setup type=ha_integration required=false config=devices/ha_setup.yaml}

Automatically configure Home Assistant with the Mosquitto MQTT broker addon, MQTT integration entry, high temperature warning automation, and a dedicated Lovelace weather dashboard.

### Prerequisites

1. Home Assistant is running and reachable on your local network.
2. Administrator username and password for Home Assistant.
3. Wio Terminal has been flashed and is connected to Wi-Fi.

### What gets deployed

1. **Mosquitto MQTT Broker**: Supervisor addon installed and running.
2. **MQTT Integration**: Config entry pointing to your MQTT broker.
3. **Automations**: High temperature alert notifying when temperature exceeds 35°C.
4. **Dashboard**: `/wio-weather` Lovelace dashboard with gauges, entity cards, and 24h history trends for environmental telemetry.

### Troubleshooting

| Issue | Solution |
|---|---|
| Authentication failed | Check Home Assistant username and password |
| Entity discovery timeout | Press Button C on Wio Terminal to re-broadcast MQTT auto-discovery packets |
| Dashboard conflict | Ensure no existing dashboard with path `/wio-weather` is owned by another integration |

---

## Step 3: Customize Dashboard with AI Agent (Optional) {#customize_ha_dashboard type=manual required=false config=devices/customize_ha_dashboard.yaml}

Step 2 already creates the `/wio-weather` dashboard automatically. Use this optional step if you want to customize the cards manually or with an AI assistant (Claude, ChatGPT, or Home Assistant Copilot).

### Prerequisites

1. Home Assistant is up and running, with sensor entities visible under **Developer Tools -> States** or **Settings -> Devices & Services -> MQTT**.
2. Identify your exact entity IDs (default `sensor.wio_weather_station_*` or `sensor.wio_weather_<mac>_*`).
3. Dashboard editing permissions in Home Assistant Lovelace.

### AI Agent Prompt Template

Copy the following prompt and provide it to your AI assistant along with your preferred styling:

```text
Generate a Lovelace Manual Card YAML (vertical-stack + horizontal-stack + 24h history-graph) for my Wio Terminal Weather Station using these entities:
- sensor.wio_weather_station_temperature (°C, gauge: green 18-26, yellow 26-32, red >32)
- sensor.wio_weather_station_humidity (%, gauge: optimal 40-70%)
- sensor.wio_weather_station_pressure (hPa, range 900-1100)
- sensor.wio_weather_station_illuminance (lx)
- sensor.wio_weather_station_ambient_noise (dBA, quiet <55, moderate 55-70, high >70)
- sensor.wio_weather_station_wifi_rssi (dBm)
Return pure YAML ready to paste into Home Assistant's Manual Card editor.
```

### Compact Lovelace Card YAML Example

You can also paste this compact Lovelace Manual Card directly:

```yaml
type: vertical-stack
title: Wio Terminal Weather Station
cards:
  - type: horizontal-stack
    cards:
      - type: gauge
        entity: sensor.wio_weather_station_temperature
        name: Temperature
        min: -10
        max: 50
        severity: { green: 18, yellow: 26, red: 32 }
      - type: gauge
        entity: sensor.wio_weather_station_humidity
        name: Humidity
        min: 0
        max: 100
        severity: { red: 20, green: 40, yellow: 70 }
  - type: entities
    title: Pressure, Light, Noise & Wi-Fi
    entities:
      - sensor.wio_weather_station_pressure
      - sensor.wio_weather_station_illuminance
      - sensor.wio_weather_station_ambient_noise
      - sensor.wio_weather_station_wifi_rssi
  - type: history-graph
    title: 24h Environmental Trends
    hours_to_show: 24
    entities:
      - sensor.wio_weather_station_temperature
      - sensor.wio_weather_station_humidity
      - sensor.wio_weather_station_pressure
```

### Deployment Complete

1. In Home Assistant, open your target Dashboard and click the pencil icon (**Edit Dashboard**) in the top right.
2. Click **+ Add Card**, scroll down to the bottom and select **Manual** (YAML mode).
3. Paste the generated or sample YAML code into the editor, check the live preview, and click **Save**.

### Troubleshooting

| Issue | Solution |
|---|---|
| Entities show "Entity not found" | Verify your Home Assistant entity IDs under Developer Tools -> States; replace `sensor.wio_weather_station_*` with your specific device entity IDs |
| Gauge ranges do not match local climate | Edit the Lovelace YAML `min`, `max`, and `severity` values to suit your indoor or outdoor environment |
| History graph shows "No state history found" | Ensure the recorder integration is active and wait a few minutes for initial state data points to accumulate |

---

## Step 4: Verify in Home Assistant Dashboard {#verify_ha type=web_dashboard required=false config=devices/verify_ha.yaml}

Open the Home Assistant web interface to verify the deployed `/wio-weather` Lovelace dashboard, automatic MQTT discovery, and sensor telemetry.

### What to check

1. Navigate to the `/wio-weather` dashboard from the sidebar or by opening `http://<ha-host>:<ha-port>/wio-weather`.
2. Check that real-time gauges for Temperature and Humidity update as new data arrives.
3. Check Barometric Pressure, Ambient Noise, Illuminance, and Wi-Fi RSSI cards.
4. Confirm that the 24-hour history graph plots historical trends.

### Troubleshooting

| Issue | Solution |
|---|---|
| Dashboard shows blank cards | Confirm that Wio Terminal is connected to Wi-Fi and sending MQTT packets; press Button C to re-broadcast discovery |
| URL unreachable | Check that Home Assistant is running on the specified host and port |

---

## Step 5: Connect to SenseCAP Portal & Industrial Upgrade Path (Optional) {#connect_sensecap type=web_dashboard required=false config=devices/connect_sensecap.yaml}

This optional reference step is not required to run the Wio Terminal kit. If you want cloud archiving or plan to upgrade later to outdoor industrial **SenseCAP ONE S700 / S1000** + **Sensor Hub 4G** stations, you can explore **SenseCAP Portal** here.

### What to do

1. Click **Open Dashboard** below to open [SenseCAP Portal](https://sensecap.seeed.cc/) and sign in;
2. Go to **Security -> Access API keys** and create API credentials;
3. Use a Home Assistant REST integration, MQTT forwarder, or Node-RED flow to sync `sensor.wio_weather_station_*` into SenseCAP;
4. Monitor live metrics, alerts, and device status in the portal.

### Troubleshooting

| Issue | Solution |
|---|---|
| SenseCAP API authorization fails | Verify that your Access ID and Access Key are active and possess device read/write permissions |
| Telemetry does not appear in cloud console | Confirm outbound HTTPS/MQTT connectivity and verify port 8883/443 firewall rules |
| Selecting industrial weather hardware | For compact outdoor micro-climate monitoring, select SenseCAP ONE S700 (7-in-1) or S1000 (10-in-1 with PM2.5/PM10/CO2). Industrial upgrade path: bind the S700 (ultrasonic wind, optical rain) or S1000 (air quality) to the same SenseCAP account to keep your upstream dashboards without re-architecting |

