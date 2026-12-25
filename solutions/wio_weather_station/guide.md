## Preset: Wio Terminal Weather Station Kit {#default}

Deploy a self-contained desktop weather station on **Wio Terminal** with **Grove BMP280** (barometric pressure) and **Grove DHT11** (temperature & humidity) sensors. Once flashed, the on-device dark-mode LCD dashboard (4 joystick-navigated pages) runs standalone even when offline, with optional Wi-Fi MQTT telemetry to Home Assistant and an optional link to SenseCAP Portal. For outdoor wind and rain measurement, use the **SenseCAP ONE S700 Outdoor Station** preset instead.

| Device | Purpose |
|---|---|
| Wio Terminal | Desktop weather station host: reads sensors, drives the 2.4-inch LCD dashboard, and sends optional Wi-Fi MQTT telemetry |
| Grove BMP280 & Grove DHT11 | Barometric pressure, temperature, and humidity sensors wired to the left (I2C) and right (D0/A0) Grove ports |
| SenseCAP Portal *(optional)* | Cloud platform reference for forwarding telemetry |

**What you'll get:**
- Completely standalone on-device dark-mode environmental dashboard on the Wio Terminal 2.4" TFT LCD across 4 interactive pages
- Optional Home Assistant integration with auto-discovered entities: temperature, humidity, pressure, illuminance, ambient noise, and Wi-Fi RSSI
- Configurable sensor polling intervals and physical button controls for manual refresh and discovery broadcasts
- Ready-to-use Lovelace YAML dashboard and AI Agent prompt template for instant UI customization
- Optional cloud access through SenseCAP Portal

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

This optional reference step is not required to run the Wio Terminal kit. If you want cloud archiving, you can explore **SenseCAP Portal** here. To install an outdoor S700, follow the **SenseCAP ONE S700 Outdoor Station** preset.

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

## Preset: SenseCAP ONE S700 Outdoor Station {#s700_outdoor}

Install a **SenseCAP ONE S700** outdoors and read its seven measurements. Follow Step 2 if you bought the S700 with a **Sensor Hub 4G**, or Step 3 if you bought the S700 alone and read it from your own PLC, RTU or gateway. Every step is done by hand.

| Device | Purpose |
|---|---|
| SenseCAP ONE S700 V2 | Measures air temperature, humidity, pressure, light, rain, wind speed and wind direction; RS485 Modbus-RTU output |
| Sensor Hub 4G *(4G package)* | Powers the S700, reads it over RS485 and uploads to SenseCAP Portal over 4G |
| Your PLC, RTU or gateway *(sensor-only package)* | Reads the S700 as a Modbus-RTU master |

**What you'll get:**
- S700 readings in SenseCAP Portal, or in your own Modbus system
- A station mounted upright and aligned to true north, so wind direction reads correctly

**Before you start:**
- **4G package, ask Seeed first:** the DC-only Sensor Hub has no battery, and its configuration cable uses the same port as the power adapter. The manual does not say how to power it while you enter the APN. Get the method from sensecap@seeed.cc before you begin Step 2.
- **Prepare yourself:** a pole or platform and the matching mount. Mounts are sold separately from the S700: [flange bracket](https://www.seeedstudio.com/SenseCAP-ONE-Mounting-Bracket-Flange-p-5657.html) or [crossarm bracket](https://www.seeedstudio.com/Weather-Station-Crossarm-Bracket-p-5890.html).
- **4G package:** a Micro SIM card with a data plan and its APN details, and a Windows or macOS computer.
- **Sensor only:** a 12-24 V DC supply for the S700.
- **Time:** the estimate shown for this solution applies to the Wio Terminal kit. Mounting outdoors takes longer.

Parameters come from the [SenseCAP ONE user guide](https://files.seeedstudio.com/products/SenseCAP/SenseCAP_ONE/SenseCAP_ONE_V3_Compact_Weather_Station_User_Guide_V1.6.pdf), the [Sensor Hub 4G user guide](https://files.seeedstudio.com/products/114992170/Sensor%20Hub%204G%20Data%20Logger%20User%20Guide.pdf) and the [Sensor Hub 4G catalog](https://files.seeedstudio.com/products/114992170/SenseCAP%20SensorHub%20Catalog-v3.1%2020210702.pdf).

## Step 1: Check the Parts and Wire the S700 {#s700_wiring type=manual required=true config=devices/s700_wiring.yaml}

Do this on a bench, before anything goes up the pole. Keep the power off until the wiring is finished.

### Prerequisites

1. Check the SKU on the white label. The S700 V2 is `101991022`. The S700-B and S700-C use a different Modbus address (60).
2. Look at the free end of the 3 m M12 cable. A waterproof aviation connector plugs straight into the Sensor Hub 4G. Bare wires suit a PLC or gateway. The [S700 product page](https://www.seeedstudio.com/SenseCAP-S700-7-in-1-Compact-Weather-Station-p-5651.html) lists a bare-wire cable as the default and the aviation connector as an option, so ask for the connector version when you order the 4G package.

### Wiring

1. Line up the M12 cable with the pins on the bottom of the S700, push it in, then turn the ring clockwise to tighten it. Forcing a misaligned plug bends the pins.
2. **Sensor Hub 4G:** align the widest groove of the aviation connector with the flat side of the socket, plug it into any of ports 1-4 and tighten it.
3. **Your own host:** connect the four wires below and wrap each unused wire separately with tape.

| S700 wire | Signal | Sensor Hub aviation pin |
|---|---|---|
| Red | Power + (12-24 V DC) | 1 (12 V) |
| Brown | Power - | 5 (GND) |
| White | RS485 A | 3 |
| Blue | RS485 B | 4 |

Green is an optional data ground. Yellow is SDI-12 and is not used here. Gray (-) and pink (+) power the heater, which needs its own 24 V supply (1 A recommended).

### Troubleshooting

| Issue | Solution |
|---|---|
| The 4G package cable has bare wires, not an aviation connector | Contact Seeed for the aviation connector version. If you fit a connector yourself, follow the pin column above |
| The power cable must be longer than 100 m | Use a 24 V / 2 A supply for your own-host wiring |
| Snow or ice covers the sensor | The heater is a separate circuit; see the heating section of the SenseCAP ONE user guide |

---

## Step 2: Send Data Through the Sensor Hub 4G {#s700_sensor_hub type=manual required=false config=devices/s700_sensor_hub.yaml}

For the 4G package only. If you bought the S700 alone, go to Step 3.

**Stop here if you do not know how to power the Sensor Hub during configuration.** The DC-only version has no battery, and port B6 takes either the configuration cable or the power adapter. Ask sensecap@seeed.cc for the method first. Do not wire a power supply into the configuration cable yourself.

### Prerequisites

1. A Micro SIM card with a data plan, plus the APN, username and password from your carrier.
2. A carrier that uses one of the bands listed in the [Sensor Hub 4G catalog](https://files.seeedstudio.com/products/114992170/SenseCAP%20SensorHub%20Catalog-v3.1%2020210702.pdf).
3. The [Sensor Hub Configuration Tool](https://github.com/Seeed-Solution/SenseCAP-Sensor-Hub-Configuration-Tool-NG/releases) and the USB serial driver installed on your computer. The driver link is in section 4.2.2 of the [Sensor Hub 4G user guide](https://files.seeedstudio.com/products/114992170/Sensor%20Hub%204G%20Data%20Logger%20User%20Guide.pdf).
4. A 12 V / 2 A power adapter. The user guide lists one in the box; check yours.

### Wiring

1. With the power off, remove the six cover screws, insert the Micro SIM card and lock its socket. Tighten the screws again, otherwise water can get in.
2. With the power still off, screw on the antenna. Fitting it with power on can damage the antenna circuit.
3. Check that the S700 is plugged into one of ports 1-4.

**Configure and power on**

1. Create an account at [SenseCAP Portal](https://sensecap.seeed.cc/). In the SenseCraft app, sign in, choose **Binding** and scan the QR code on the Sensor Hub.
2. Connect the USB serial tool to port B6. In the configuration tool, select the serial port, tick the option to enter configuration mode on boot and click **Connect**.
3. Power the Sensor Hub the way Seeed told you to, then press the power switch (B5). When **General Settings** lights up, open it, enter the APN details and set **Data Interval**. Click **Write**, then **Read** to check that the values were saved.
4. Leave the cloud platform at its default, SenseCAP. The S700 needs no entry under **Sensor Settings**, because the Sensor Hub supports SenseCAP sensors out of the box.
5. Switch off, replace the serial tool on B6 with the power adapter and switch on. Starting up can take 5 minutes.

### Troubleshooting

| Issue | Solution |
|---|---|
| The status light stays off with only the serial tool on B6 | The DC-only Sensor Hub has no battery, and B6 is also its power port. Use the method you got from sensecap@seeed.cc |
| **General Settings** stays gray | Select the serial port and click **Connect** first, then press the power switch |
| No network after start-up | Check the SIM card, antenna and APN. In working mode the tool shows the signal strength and a running log |
| The log says no sensor was found | Switch off, check the plug, then switch on again. Sensors must be connected before power |
| Data stops during a power cut | The DC-only version has no battery. It caches readings when the network drops, not when the power does |

---

## Step 3: Read the S700 from Your Own Host {#s700_modbus type=manual required=false config=devices/s700_modbus.yaml}

For the sensor-only package. If you use a Sensor Hub 4G, skip this step.

### Prerequisites

1. The S700 is wired to your host as shown in Step 1, with a 12-24 V DC supply.
2. Your host can act as a Modbus-RTU master and read input registers.

### Wiring

**Serial settings**

| Setting | Factory value |
|---|---|
| Protocol | Modbus-RTU over RS485 |
| Serial format | 9600 bps, 8 data bits, no parity, 1 stop bit |
| Device address | 20 (hex `14`) |
| Function code | `04` (read input registers) |
| Data type | Signed 32-bit integer, two registers, high word first; divide by 1000 |

**Registers**

| Address | Measurement | Unit after dividing by 1000 |
|---|---|---|
| `0x0000` | Air temperature | °C |
| `0x0002` | Air humidity | %RH |
| `0x0004` | Barometric pressure | Pa |
| `0x0006` | Light intensity | Lux |
| `0x000C` | Average wind direction | ° |
| `0x0012` | Average wind speed | m/s |
| `0x0014` | Accumulated rainfall | mm |
| `0x0018` | Rain intensity | mm/h |

The full table is in section 4.1.2 of the [SenseCAP ONE user guide](https://files.seeedstudio.com/products/SenseCAP/SenseCAP_ONE/SenseCAP_ONE_V3_Compact_Weather_Station_User_Guide_V1.6.pdf).

**First reading**

1. Turn on the 12-24 V supply.
2. Read two registers from `0x0000`. The request is `14 04 00 00 00 02 73 0E`.
3. Convert the reply. For example, `00 00 6E 8C` is 28300, which is 28.3 °C.
4. Add the other registers to your PLC, RTU or gateway.

### Troubleshooting

| Issue | Solution |
|---|---|
| No reply | Check the power, then check that white goes to A and blue to B |
| Still no reply | The address may have been changed. Open the cover on the bottom of the S700, connect USB-C and read it with the [SenseCAP ONE Configuration Tool](https://github.com/Seeed-Solution/SenseCAP-One-Configuration-Tool/releases). Close the cover tightly afterwards |
| Two devices answer at once | Give each device on the bus its own address |
| Values are far too large | Read two registers per value, high word first, and divide by 1000 |

---

## Step 4: Mount the Station Outdoors {#s700_mount type=manual required=true config=devices/s700_mount.yaml}

Mount the station only after you have seen data on the bench.

### Prerequisites

1. An open spot. Keep walls, trees and equipment from blocking the wind, rain or light around the sensor.
2. A pole sleeve or a flange plate. The sleeve goes over the top of the pole and is 76 mm wide inside; measure your pole first.

### Wiring

**Mount and align**

1. Turn off the power. Pass the cable through the sleeve or flange and connect it to the S700.
2. Insert the sleeve or flange into the S700 and tighten the screws. Then fix the sleeve to the pole, or the flange to the platform.
3. Keep the S700 upright and turn the **arrow on its base to true north**. A phone compass may show magnetic north; switch it to true north.
4. Tighten all screws and close the USB cover on the bottom of the S700.
5. **4G package:** fix the Sensor Hub to the pole with the supplied mounts and hoops. Cover exposed cables with conduit for long-term outdoor use.
6. Turn the power back on.

### Troubleshooting

| Issue | Solution |
|---|---|
| The arrow cannot face north | Turn on the electronic compass with the [SenseCAP ONE Configuration Tool](https://github.com/Seeed-Solution/SenseCAP-One-Configuration-Tool/releases) |
| Wind direction is off by a fixed angle | Align the arrow again |
| The pole does not fit the sleeve | Use a pole that fits, or mount on a platform with the flange plate |

---

## Step 5: Check the Data {#s700_verify type=manual required=true verify=true config=devices/s700_verify.yaml}

Check the readings again once the station is on the pole.

### What to check

1. **4G package:** open **Table** in [SenseCAP Portal](https://sensecap.seeed.cc/). New S700 readings should appear at each data interval.
2. **Your own host:** read the Step 3 registers several times. The values should update.
3. Compare temperature, humidity and pressure with a nearby instrument.
4. Compare wind direction with a compass and a flag. North is 0°.

### Troubleshooting

| Issue | Solution |
|---|---|
| The Sensor Hub is online but has no S700 readings | Turn the power off, check the plug on ports 1-4, then turn it on and wait 5 minutes |
| The Sensor Hub is offline | Check the data plan and signal at the pole. The Sensor Hub caches at least 10,000 readings and uploads them when the network returns |
| Wind speed stays at 0 | Check on a windy day, and remove anything around the ultrasonic probes on top |
| Rainfall does not return to 0 after rain | This is the accumulated value. Use rain intensity for current rain |

### Deployment Complete

The station is ready once the readings update at each interval and match the conditions on site. Set up alerts in SenseCAP Portal or in your own system next.
