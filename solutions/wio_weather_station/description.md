# Compact Weather Station & Environmental Monitoring

## Overview

The **Wio Terminal Weather Station Kit** preset deploys a self-contained desktop weather station with **Grove BMP280** (barometric pressure & temperature) and **Grove DHT11** (temperature & humidity) sensors plus Wio Terminal's onboard light and ambient-noise sensors. Once flashed, the built-in 2.4-inch LCD dashboard runs standalone even offline, while Wi-Fi MQTT telemetry optionally connects to Home Assistant (with an auto-created `/wio-weather` dashboard) and SenseCAP Portal. *(Note: the Step 1 flashing form requires filling in Wi-Fi and MQTT Broker fields; placeholder values can be entered if you do not have an MQTT broker yet.)*

The **SenseCAP ONE S700 Outdoor Station** preset covers outdoor sites. It guides you through wiring and mounting the 7-in-1 **SenseCAP ONE S700**, then reading it through a **Sensor Hub 4G** and SenseCAP Portal or from your own Modbus-RTU host. These steps are done by hand.

### System Architecture

```
+-------------------------------------------------------------+
|            Desktop Kit and Outdoor S700 Station             |
+-------------------------------------------------------------+
  [Preset: Wio Terminal Kit]                [Preset: S700 Outdoor]
  Wio Terminal Weather Kit                  SenseCAP ONE S700 (7-in-1)
  (ATSAMD51 + Grove BMP280 & DHT11)         + Sensor Hub 4G Logger
         |                                         |
  (Standalone Offline)   (Wi-Fi MQTT)       (RS485 Modbus-RTU + 4G)
         |                    |                    |
         v                    v                    |
  [2.4" LCD Dark UI]   [Home Assistant]            |
  [4-Page Joystick]    [/wio-weather UI]           |
                              |                    |
                              +---------+----------+
                                        |
                                        v (Optional Cloud Onboarding)
             +---------------------------------------+
             | SenseCAP Cloud Platform (Portal)      |
             | - Real-time metrics & 24h trend lines |
             | - Threshold alerts (wind, rain, temp) |
             | - Standard Open API, Webhook & MQTT   |
             +---------------------------------------+
```

## Core Benefits & Comparison Matrix

| Dimension | Wio Terminal Weather Station Kit | SenseCAP ONE S700 Outdoor Station |
|---|---|---|
| Environment | R&D labs, offices, classrooms, and developer desks | Severe 24/7 outdoor environments (Agri, Solar, Industrial) |
| Sensor Type | Modular Grove plug-ins (BMP280 + DHT11 + onboard mic/lux) | Solid-state all-in-one (zero moving parts, IP66 rugged) |
| Parameters | 5 parameters (temperature, humidity, pressure, illuminance, ambient noise) | 7 parameters (wind speed/dir, rain, pressure, temp, humidity, lux) |
| Connectivity | 5V USB Type-C standalone / 2.4 GHz Wi-Fi LAN | RS485 Modbus-RTU; 4G uplink with Sensor Hub 4G |
| Offline Operation | Standalone 2.4" TFT LCD local closed-loop updates | Sensor Hub 4G caches at least 10,000 readings while the network is down |
| Upstream Integration | Optional Home Assistant LAN integration / Cloud APIs | SenseCAP PaaS / Enterprise SCADA / Automated actuators |

## Typical Use Cases

| Use Case | Implementation |
|---|---|
| R&D Labs & System Integrators | Flash the Wio Terminal kit in minutes to prototype telemetry dashboards, MQTT ingestion, and alert rules |
| Offices & Classrooms | Monitor indoor temperature, humidity, pressure, lighting, and ambient noise offline on the 2.4" LCD or in Home Assistant |
| Smart Agriculture & Solar Farms | Install an outdoor SenseCAP ONE S700 and view wind, rain, light and temperature in SenseCAP Portal or your own system |

## Choosing a Preset & Usage Notes

1. **Wio Terminal Weather Station Kit**: for indoor use. Flash the Wio Terminal firmware in Step 1 (Wi-Fi and MQTT Broker inputs are required by the provisioning form; once flashed, the on-device LCD continues running standalone even when offline), then optionally auto-configure Home Assistant & `/wio-weather` (Step 2) and verify live readings (Step 4).
2. **SenseCAP ONE S700 Outdoor Station**: for outdoor use, without a Wio Terminal or Home Assistant. Prepare the pole, the mount and, for the 4G package, a Micro SIM card with a data plan. If you bought the S700 alone, prepare a 12-24 V DC supply and a Modbus-RTU host.
