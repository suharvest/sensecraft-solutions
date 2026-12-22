## What This Solution Does

Point a **reCamera 2002** or **reCamera Pro** at a packaging label, serial nameplate, or legacy non-networked meter display and extract Chinese and English text directly on the camera. A two-stage PP-OCRv3 pipeline detects text regions first and decodes characters on-device, publishing structured JSON over MQTT without sending video to the cloud.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Fully on-device two-stage OCR | Text detection and character recognition run locally on the camera TPU/NPU; no cloud OCR API fees and no external video upload |
| Chinese and English models | Switch between Chinese+alphanumeric (`ppocr_keys_v1.txt`) and dedicated English (`en_dict.txt`) recognition on reCamera 2002 |
| Built-in image enhancement (reCamera 2002) | Optional `adaptive`, `clahe`, and `gray` preprocessing modes on reCamera 2002 improve contrast on glossy labels, low-contrast LCDs, and dim cabinets |
| Ready for MES, SCADA & Home Assistant | Publishes recognized text lines over MQTT so factory MES systems, Node-RED flows, or Home Assistant dashboards can consume readings directly |

## Use Cases

| Scenario | How It Helps |
|----------|--------------|
| Production-line label & lot verification | Read batch codes, date stamps, and shipping labels on cartons or trays without manual handheld scanning |
| Non-networked meter & instrument digitization | Retro-fit legacy LED/LCD pressure gauges, temperature controllers, and power meters that lack Modbus or RS-485 outputs |
| Equipment nameplate & bay tracking | Log machine IDs, rack tags, and bin labels into local asset systems over MQTT |

## Requirements & Usage Notes

### Hardware & Framing

- **Supported cameras:** reCamera 2002 (native C++ `ppocr-reader` 0.6.0) or reCamera Pro (App Center `ocr` app).
- **Framing & illumination:** Mount the camera rigidly facing the text plane; keep character height clear in frame and avoid harsh specular glare on glossy screens or laminates.
- **Image enhancement (reCamera 2002 only):** Start with `none`; switch to `clahe` for faded thermal prints or low-contrast LCD panels, or `gray` when color noise degrades recognition. (reCamera Pro uses the App Center `ocr` app's own built-in preprocessing.)

### Network & Integration

- Connect via USB (`192.168.42.1`) for bench setup or Ethernet/Wi-Fi on the same LAN as your MQTT broker.
- On reCamera 2002, the deployment form configures `mqtt_host` and `mqtt_port` only (no MQTT username/password fields) and never alters `/etc/mosquitto/mosquitto.conf`. Use `mqtt_host=localhost` to publish to the camera's local broker, or point `mqtt_host` to an external LAN MQTT broker on your isolated camera VLAN (or bridge to an upstream authenticated broker).
- On reCamera Pro, leave `mqtt_host` empty for local preview only, or specify your external MQTT broker (with optional `mqtt_username` / `mqtt_password`) to forward OCR events.
- **Site validation note:** Lighting, font style, and viewing angle strongly affect OCR accuracy. Run a bench test with representative labels or meter digits at the actual mounting distance before connecting to automated pass/fail workflows.
