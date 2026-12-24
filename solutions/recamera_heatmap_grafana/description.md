## What This Solution Does

This solution uses AI cameras to track customer movement and generate traffic distribution maps, showing which areas of the store get the most footfall and which get the least.

Two hardware paths are available: a single reCamera, or IP cameras plus an AI box for more channels. The same algorithm runs on both.

## Key Benefits

| Benefit | Details |
|---------|---------|
| Find Hot Spots | See at a glance which shelves attract the most customers — no need to review hours of footage |
| Discover Dead Zones | Instantly identify which aisles get ignored and which corners are overlooked |
| Compare Time Periods | Morning vs evening, weekdays vs weekends — pull up historical data anytime |
| Flexible Device Options | reCamera for quick single-camera setup, IP cameras + AI boxes for multi-channel coverage — mix and match to fit your budget |

## Use Cases

| Scenario | How to Use |
|----------|------------|
| Retail Stores | See which shelves customers linger at longest, place featured products in hot spots |
| Chain Store Expansion | Validate with reCamera at one location first, then scale with IP cameras + AI boxes across stores |
| Existing Camera Upgrade | Keep your current IP cameras, add an AI box to enable heatmap analytics — no equipment replacement needed |
| Exhibition Halls | Find the most popular exhibits and visitor paths, optimize future layouts |

## Requirements

### Installation

- Camera should be mounted high for a top-down view covering the target area
- All devices must be on the same local network

### Single-Channel Setup Tips

- Camera distance to target: 3-5 meters
- Target object size in frame: ideally >30×30 pixels

### How entries are counted

| Setup | What counts | Measured |
|-------|-------------|----------|
| With an entry line | A person who walks across; the direction decides entry or exit | 24 minutes of shopping-centre corridor video with 112 real crossings: 108 counted, 4 missed, 23 extra |
| Without a line | Every new track in the picture | A 65-second store aisle with 6 people hiding each other: 8 to 11 counted |

- **Draw an entry line if the number of entries matters.** Without one, people who hide each other are counted more than once.
- On reCamera and reCamera Pro, draw the line on the app's settings page.
- On an AI host, write the line in a file on the detector's machine and restart the detector container. Deploying again keeps it:
  - Rockchip: `~/retail-vision-rknn/rk_deploy/rknn-config/config.json`, add `"entry_line": {"a": [x1, y1], "b": [x2, y2], "ab_in": true}`
  - Jetson: `~/retail-vision-jetson/jetson_deploy/jetson-config/config.json`, same format
  - Hailo: the `.env` file next to the compose file, `ENTRY_LINE=x1,y1,x2,y2,true`
  - Coordinates are fractions of the square picture after bars are added above and below: in a 16:9 picture, a point at height `h` becomes `0.219 + 0.5625 × h`; the horizontal value stays the same. With a on the left of the picture, b on the right and `ab_in` set to `true`, walking from the bottom to the top is an entry; set `ab_in` to `false` for the other direction
- `Entries Today` on the dashboard starts at midnight in the site's time zone. While a detector is offline: if it kept running, the missing entries are added when it is back; if it restarted, entries it had not reported before the restart are lost. If it is offline from more than an hour before midnight, counting starts when it is back.
- `speed_m_s` is estimated from movement in the picture and reads far too low for people walking toward or away from the camera. The dashboard does not use it.

### Updating from an earlier version

- If the dashboard runs on the computer that runs this app, stop the old one before deploying, or the ports are reported as in use: `docker stop recamera-influxdb recamera-grafana recamera-heatmap recamera-go2rtc recamera-mosquitto recamera-telegraf`. Past data, calibration and dashboard settings are kept.
- Standing near the entry line no longer counts again and again, so entries go down. `Entries Today` no longer includes earlier days.
- Speed and dwell states are calculated differently. **Do not compare data from before and after the update**; past data is not recalculated. Note the update date and compare the two periods separately.
- The update restarts the detector, so its running total starts from zero. `Entries Today` is not affected.
- **Rockchip and Jetson had entries and exits swapped**; this is corrected. If you wrote an `entry_line` by hand: updating through this solution inverts `ab_in` for you, so the direction stays as it was; if you replace the image yourself, invert `ab_in`.
- On reCamera Pro these improvements follow later with an app update; nothing changes there now.

## Deployment Comparison

| Option | Core Device | Camera Channels | Best For |
|--------|-------------|-----------------|----------|
| **AI Camera (`ai_camera`)** | reCamera Pro (`retail-vision` App Center) or reCamera 2002 (native `retail-vision`) + reComputer R1100 (or Linux Docker host) | 1 per camera | Quick single-camera people counting, entry/exit, browsing/engaged/assistance dwell states, and Grafana heatmap dashboard (reCamera Pro also supports local camera preview when `mqtt_host` is left empty) |
| **IP Camera + AI Box (`rk` / `hailo` / `jetson`)** | IP cameras + Rockchip NPU / Hailo-8 / Jetson AI box | Multiple per box | Large area coverage while keeping existing RTSP cameras |

> **Home Assistant / MQTT integration note:** The `ai_camera` preset includes the required InfluxDB + Grafana + Mosquitto backend step (`Step 1`) and dashboard verification for both reCamera Pro and reCamera 2002. Because `retail-vision` publishes standard MQTT JSON on port `1883` with zone counters (`zone.entry_count`, `zone.exit_count`, `zone.browsing_count`, `zone.engaged_count`, `zone.assist_count`) and per-person state (`persons[].state`), Home Assistant or other subscribers can consume events from that same broker alongside Grafana. If you want a camera-only setup without deploying the Docker dashboard stack, install `retail-vision` directly from the reCamera 2002 console gallery (`recamera_ecosystem`) or reCamera Pro App Center and point its MQTT settings to your existing broker.

## Data Contract

Every detector — reCamera, reCamera Pro, Jetson, Rockchip, Raspberry Pi + Hailo — publishes to the MQTT broker on the backend and never writes to InfluxDB itself. Telegraf is the single writer, so one dashboard covers every source and adding a device class means implementing one message format.

| Channel | Topic | Content |
|---------|-------|---------|
| Analytics | `<installation>/retail-vision/results/<camera-id>` | One batched JSON per publish interval (1 s default): zone counters plus one entry per tracked person |
| Availability | `<installation>/retail-vision/status` | `online` / `offline`, retained |

The payload is VisionPayload, the format the reCamera `retail-vision` C++ app already emits:

```json
{
  "timestamp": 1709500000000, "frame_width": 1280, "frame_height": 720,
  "zone": {"occupancy_count": 3, "browsing_count": 1, "engaged_count": 1,
           "assist_count": 0, "avg_dwell_time": 8.5,
           "entry_count": 12, "exit_count": 10},
  "persons": [{"slot": 0, "track_id": 7, "state": "engaged",
               "cx_pct": 41.2, "cy_pct": 63.8, "dwell_duration": 5.2}]
}
```

`<installation>` is only the first topic segment, there to keep several sites apart on one broker — a store, floor or room name works just as well. Batching matters: publishing one message per detected person put the broker's message rate at people × cameras × frame rate, which is what falls over first once a site runs more than one device.

Three fields carry their weight for a specific reason. `slot` is the person's index within the batch — everyone in one message shares a timestamp, and without a distinguishing tag InfluxDB overwrites them down to a single row per frame; index rather than `track_id` keeps the tag bounded by people-per-frame instead of growing for the life of the deployment. `cx_pct` / `cy_pct` are normalised centres, so one floor-plan calibration holds regardless of sensor resolution.

### Compute and Cost Notes

- Light compute load: each box processes locally, server only aggregates data
- IP camera + AI box throughput depends on box inference performance (scales with compute)
- Fully local, no cloud fees

> 📖 **Engineering Reference:** Full architecture internals, measured benchmarks, and failure modes are documented in the [Engineering Wiki · Retail People-Flow Heatmap](https://wiki.seeedstudio.com/solutions/retail-heatmap-grafana/).
