## What This Solution Does

Plug in a **reCamera 2002** to upgrade its browser console and switch across all **13 SG2002 apps** in the cloud catalog — starting with 4 built-in starter vision apps (`yolo-detector`, `qrcode-reader`, `fitness-trainer`, `weather-classifier`) — or connect a **reCamera Pro** to activate `yolo-detector` from its built-in App Center. All AI runs locally on the camera with no cloud video upload, and results publish over MQTT with automatic Home Assistant discovery.

## Key Benefits

| Benefit | Details |
|---------|---------|
| 13-app console gallery on reCamera 2002 | Install and switch apps from the browser (`catalog.json` generated from `devices/apps/*.yaml`). Your computer downloads packages on the camera's behalf, so the camera itself needs no internet |
| Starter vision "Hello World" | Evaluate COCO 80-class YOLO detection (`yolo-detector`), CPU QR decoding (`qrcode-reader`), pose rep counting (`fitness-trainer`), and 5-class weather demo (`weather-classifier`) in minutes |
| Home Assistant without glue code | The camera publishes MQTT discovery configs; entities appear automatically and update when you switch apps |
| Privacy by default | AI runs on the camera; video and detections stay on your local network |
| Works with existing NVR / VMS tools | RTSP for any player, plus ONVIF discovery on reCamera 2002 |

## Suitable Scenarios & The 13-App Catalog

The reCamera cloud catalog (`devices/apps/*.yaml`) carries **13 installable SG2002 apps** in total: **4 starter & utility apps** whose primary home is this gallery, plus **9 vertical commercial apps** that have dedicated end-to-end solutions (with full dashboards, multi-device options, and domain verification).

### Starter & Utility Apps (Primary Home Here)

| App ID | App Name | What It Does | Hardware Support |
|--------|----------|--------------|------------------|
| `yolo-detector` | Object Detection | General COCO 80-class detection (people, vehicles, everyday objects) with YOLO11n / v26n / v8n switching | reCamera 2002 & reCamera Pro |
| `qrcode-reader` | QR Code Reader | Pure-CPU multi-QR decoding (`quirc`) without a neural model or handheld scanner | reCamera 2002 |
| `fitness-trainer` | Fitness Trainer | Squat, push-up, and bicep-curl rep counting with basic form feedback | reCamera 2002 |
| `weather-classifier` | Weather Classification | 5-class scene demo (clear / cloudy / foggy / rainy / snowy) | reCamera 2002 only |

### Dedicated Vertical Solutions (Also in the 13-App Cloud Catalog)

For production workflows, multi-platform options, or dashboards, deploy the dedicated solution directly:

| App ID | App Name | Dedicated Solution | Hardware Support |
|--------|----------|--------------------|------------------|
| `ppocr-reader` | OCR Text Reader | `recamera_ocr_reader` | reCamera 2002 & reCamera Pro (`ppocr-reader`) |
| `facemesh-reader` | Drowsiness Detection | `recamera_drowsiness_detection` | reCamera 2002 |
| `face-analysis` | Face Analysis | `recamera_face_analysis` | reCamera 2002 |
| `fall-detection` | Fall Detection | `fall_detection` | reCamera 2002, reCamera Pro (`fall-detection`), & edge AI boxes |
| `retail-vision` | Retail People Counting | `recamera_heatmap_grafana` | reCamera 2002, reCamera Pro (`retail-vision`), & edge AI boxes |
| `crayfish-behavior` | Crayfish Behavior Recognition | `crayfish_behavior_recognition` | reCamera 2002 & reCamera Pro |
| `rehab-posture-analysis` | Rehab Posture Analysis | `rehab_posture_analysis` | reCamera 2002 & reCamera Pro |
| `depth-estimation` | Monocular Depth Estimation | `recamera_depth_estimation` | reCamera 2002 |
| `rebot-teleop` | reBot Teleoperation & Vision | `rebot_agent_arm` | reCamera 2002 + B4 CAN board |

> **reCamera Pro App Center note:** The 13-app browser gallery (`catalog.json`) is for **reCamera 2002 (SG2002)**. On **reCamera Pro (RV1126B)**, apps run through the device's own App Center: among these 13 catalog apps, 6 have reCamera Pro deployment configs — `yolo-detector` (activated in this gallery), `ppocr-reader` (`recamera_ocr_reader`), `fall-detection` (`fall_detection`), `retail-vision` (`recamera_heatmap_grafana`), `crayfish-fight` (Pro counterpart of SG2002 `crayfish-behavior` in `crayfish_behavior_recognition`), and `rehab-posture-analysis` (`rehab_posture_analysis`).

## Requirements

### Network

- The camera and, if used, the Home Assistant host must be on the same local network
- USB works for initial setup (address `192.168.42.1`)
- The computer running the deployment needs internet access to download packages on the camera's behalf; the camera itself does not

### For the Optional Home Assistant Steps

- Docker on the machine running Home Assistant (e.g. reComputer R1100 4 GB RAM / 16–32 GB eMMC, or a local PC) with ports `8123` and `1883` free
- Or an existing Home Assistant + MQTT broker, in which case Step 4 can be skipped

### Privacy

- All AI inference runs locally on the camera
- Video streams and detection events stay inside your local network
