# Gallery Attribution

All screenshots in this directory were captured directly from the live `violence-vision` SenseCraft Web UI (`ui/server.py`) running the 2-stage pipeline (`YOLO11n person` + 8-frame `MobileNetV3-Small` temporal classifier) on real `Bus Violence` MP4 clips.

- `cover.webp`: Optimized local WebP cover (1280×720) transcoded from `panel-dashboard-alert-en-de24cdce.png` for fast solution-card loading.
- `panel-dashboard-alert-zh.png`: `VIOLENCE_58.mp4`, fight probability `1.00`, alert active.
- `panel-dashboard-alert-en.png`: the same kind of clip, fight probability `0.00`, status `NORMAL`, despite the file name.
- Both were processed by the ONNX version. `VIOLENCE_58.mp4` is in the training set, so the pictures show the interface, not the accuracy.
- Dataset provenance: `Bus Violence` (Zenodo `10.5281/zenodo.7044203`, CC BY-NC 4.0) + `RWF-2000` (non-commercial research). Replace with commercially licensed footage before commercial product release.
