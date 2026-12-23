# Gallery Attribution

All screenshots in this directory were captured directly from the live `violence-vision` SenseCraft Web UI (`ui/server.py`) running the 2-stage pipeline (`YOLO11n person` + 8-frame `MobileNetV3-Small` temporal classifier) on real `Bus Violence` MP4 clips.

- `cover.webp`: Optimized local WebP cover (1280×720) transcoded from `panel-dashboard-alert-en-de24cdce.png` for fast solution-card loading.
- `panel-dashboard-alert-zh.png` / `panel-dashboard-alert-en.png`: Real bus cabin fight (`VIOLENCE_58.mp4`), 8-frame fight probability `0.98`, active violence alert.
- `panel-dashboard-normal-zh.png`: Real crowded bus fisheye clip (`NONVIOLENCE_100.mp4`), 4 passengers with close proximity (`是`) yet `8-frame fight prob = 0.06`, status remains `NORMAL`.
- Dataset provenance: `Bus Violence` (Zenodo `10.5281/zenodo.7044203`, CC BY-NC 4.0) + `RWF-2000` (non-commercial research). Replace with commercially licensed footage before commercial product release.
