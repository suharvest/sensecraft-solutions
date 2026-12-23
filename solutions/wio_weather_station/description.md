# Compact Weather Station & Environmental Monitoring

## Overview

This one-click solution deploys a self-contained **Wio Terminal Desktop Weather Station** with **Grove BMP280** (barometric pressure & temperature) and **Grove DHT11** (temperature & humidity) sensors plus Wio Terminal's onboard light and ambient-noise sensors. Once flashed, the built-in 2.4-inch LCD dashboard runs standalone even offline, while Wi-Fi MQTT telemetry optionally connects to Home Assistant (with an auto-created `/wio-weather` dashboard) and SenseCAP Portal. *(Note: the Step 1 flashing form requires filling in Wi-Fi and MQTT Broker fields; placeholder values can be entered if you do not have an MQTT broker yet.)*

When you are ready to scale from desktop prototyping to rugged 24/7 outdoor monitoring in agriculture, solar farms, ports, or industrial perimeters, the same telemetry workflow and SenseCAP Portal account extend directly to industrial **SenseCAP ONE S700** (7-in-1 ultrasonic wind/rain/pressure/temp/humidity/light) stations paired with a **Sensor Hub 4G** data logger.

### System Architecture

```
+-------------------------------------------------------------+
|        Desktop Weather Station & Industrial Upgrade Path    |
+-------------------------------------------------------------+
  [Deployed by This Solution]               [Optional Outdoor Upgrade]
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

| Dimension | Deployed by This Solution (Wio Terminal + Grove Kit) | Optional Industrial Upgrade (SenseCAP ONE S700 + 4G) |
|---|---|---|
| Environment | R&D labs, offices, classrooms, and developer desks | Severe 24/7 outdoor environments (Agri, Solar, Industrial) |
| Sensor Type | Modular Grove plug-ins (BMP280 + DHT11 + onboard mic/lux) | Solid-state all-in-one (zero moving parts, IP66 rugged) |
| Parameters | 5 parameters (temperature, humidity, pressure, illuminance, ambient noise) | 7 parameters (wind speed/dir, rain, pressure, temp, humidity, lux) |
| Connectivity | 5V USB Type-C standalone / 2.4 GHz Wi-Fi LAN | RS485 Modbus-RTU + 4G cellular wire-free uplink |
| Offline Operation | Standalone 2.4" TFT LCD local closed-loop updates | Sensor Hub buffers 100,000 records locally during outages |
| Upstream Integration | Optional Home Assistant LAN integration / Cloud APIs | SenseCAP PaaS / Enterprise SCADA / Automated actuators |

## Typical Use Cases

| Use Case | Implementation |
|---|---|
| R&D Labs & System Integrators | Flash the Wio Terminal kit in minutes to prototype telemetry dashboards, MQTT ingestion, and alert rules |
| Offices & Classrooms | Monitor indoor temperature, humidity, pressure, lighting, and ambient noise offline on the 2.4" LCD or in Home Assistant |
| Smart Agriculture & Solar Farms (Industrial Upgrade) | Scale validated alerts and SenseCAP Portal dashboards to outdoor SenseCAP ONE S700 + Sensor Hub 4G stations |

## Evolution Path & Usage Notes

1. **Desktop Deployment (Included in This Solution)**: Flash the Wio Terminal firmware in Step 1 (Wi-Fi and MQTT Broker inputs are required by the provisioning form; once flashed, the on-device LCD continues running standalone even when offline), then optionally auto-configure Home Assistant & `/wio-weather` (Step 2) and verify live readings (Step 4).
2. **Optional Outdoor Production Upgrade**: When outdoor IP66 sensing is needed, bind SenseCAP ONE S700 and Sensor Hub 4G hardware directly to SenseCAP Portal — no Wio Terminal or Home Assistant gateway is required for the industrial station.
