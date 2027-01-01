# LICENSES.md — edge_inspection_assembly

Maintainer and customer compliance record for `edge_inspection_assembly` (Assembly Inspection — Missing Parts and Dimensions).

## 1. Commercial Red Line (Mandatory Policy)

- **Factory / out-of-box weights**: Commercial factory firmware, App Center packages, Docker deployments, and CDN model downloads for this solution only ship demo weights trained on DeepPCB. **Commercial use of these weights is not confirmed.**
- **DeepPCB licence conflict (open)**: the repository's [LICENSE](https://github.com/tangsanli5201/DeepPCB/blob/master/LICENSE) is MIT, but its [README](https://github.com/tangsanli5201/DeepPCB/blob/master/README.md) ends with "You can only use this dataset for research purpose." Both were read on 2027-01-01. Before commercial use, get confirmation from the author or replace the model with your own. Until then, these weights do not meet the "license-unclear" rule in the next item.
- **Strict exclusion of non-commercial validation weights**: **NEVER bundle any non-commercial or license-unclear validation dataset weights — explicitly including NEU-DET — into factory commercial firmware, App Center bundles, Docker images, or default CDN model manifests.**
- **Zero copyleft YOLO code or weights**: No Ultralytics (AGPL-3.0) code, runtime dependencies, or weights are used anywhere in training, export, or inference.
- **Customer production deployment**: The bundled DeepPCB model is a demonstration weight for end-to-end commissioning (defect detection, Modbus TCP 502, MQTT, and web panel). For real assembly production lines, customers retrain on their own station images and deploy the custom weights on the Edge AI Box edition (see the deployment guide). On reCamera Pro the model is part of the signed app and changes with an app update from the App Center.

---

## 2. Code and Runtime Components

| Component | Source / Version | License | Commercial Use | Attribution / Notes |
|---|---|---|---|---|
| Inspection runtime & pipeline (`edge-inspection-assembly`) | Upstream `edge-inspection-assembly` application | Apache-2.0 | Yes | Retain `LICENSE` and `NOTICE`. Covers defect detection, assembly comparison, ArUco dimension measurement, Modbus TCP 502, MQTT, and HTTP 8080 panel. |
| YOLOX-Tiny detector architecture & training code | `github.com/Megvii-BaseDetection/YOLOX` | Apache-2.0 | Yes | Retain `LICENSE` and `NOTICE`; zero Ultralytics code or weights. |
| OpenCV (`opencv-contrib-python-headless`, ArUco module) | PyPI / OpenCV upstream (4.10.x) | Apache-2.0 | Yes | Used for image decoding and ArUco marker calibration (`DICT_4X4_50`). |
| Eclipse Mosquitto (bundled local debug broker on Edge AI Box) | `eclipse-mosquitto:2` | EPL-2.0 / EDL-1.0 | Yes | Used on Edge AI Box targets for local commissioning; production MES should connect to an authenticated external broker. |
| Host accelerator runtimes (NVIDIA TensorRT / CUDA, HailoRT 4.21.x, Rockchip `rknpu2` / `rknn_toolkit_lite2`, RV1126B runtime) | Vendor-supplied on target hardware / BSP | Vendor EULA (host-installed) | Per vendor hardware terms | Mounted read-only from the host or provided by the device BSP; not redistributed inside this open-source solution package. |
| SAM 2.1 offline annotation helper (`facebook/sam2.1-hiera-small`) | Optional offline workstation tool (`tools/annotation/`) | Apache-2.0 | Yes | Optional GPU-workstation tool only; never shipped or executed on edge inspection devices. |

---

## 3. Shipped Demo Weights and Training Data Provenance

| Artifact | Target Platform | Base Code + Training Data | License | Commercial Demo Distribution | Notes |
|---|---|---|---|---|---|
| `yolox_tiny_deeppcb6.onnx` (compiled to FP16 `.engine` on device) | reComputer J30 / J40 (Jetson Orin) | YOLOX-Tiny (Apache-2.0) + DeepPCB | Apache-2.0 code / training data: MIT licence file, README says research only | Not confirmed | Hosted on Seeed CDN; verified by SHA-256 on deploy. |
| `yolox_tiny_deeppcb6.hef` | reComputer R2000 (Hailo-8) | YOLOX-Tiny (Apache-2.0) + DeepPCB | Apache-2.0 code / training data: MIT licence file, README says research only | Not confirmed | Precompiled INT8 HEF hosted on Seeed CDN; verified by SHA-256 on deploy. |
| `yolox_tiny_deeppcb6.rk3588.int8.calib64.normal.rknn` / `yolox_tiny_deeppcb6.rk3576.int8.calib64.normal.rknn` | reComputer RK3588 / RK3576 | YOLOX-Tiny (Apache-2.0) + DeepPCB | Apache-2.0 code / training data: MIT licence file, README says research only | Not confirmed | Precompiled INT8 RKNN hosted on Seeed CDN; verified by SHA-256 on deploy. |
| `yolox_tiny_deeppcb6` (RV1126B INT8 `.rknn`) | reCamera Pro (`inspection-assembly`) | YOLOX-Tiny (Apache-2.0) + DeepPCB | Apache-2.0 code / training data: MIT licence file, README says research only | Not confirmed | Included in the signed `inspection-assembly` app package; changes with an app update. |
| DeepPCB dataset (`tangsanli5201/DeepPCB`) | Training / validation provenance | `https://github.com/tangsanli5201/DeepPCB` | MIT licence file; README says research only | Not confirmed | Binarised bare-PCB copper defect scans; MIT notice preserved in `gallery/ATTRIBUTION.md`. |

---

## 4. Explicitly Prohibited / Excluded Assets

The following datasets, weights, and frameworks are **strictly excluded** from factory commercial firmware and default deployment packages for `edge_inspection_assembly`:

| Asset | Reason for Exclusion | Policy |
|---|---|---|
| **NEU-DET** (Northeastern University surface defect dataset & any weights trained on it) | Original academic release carries no formal commercial redistribution license statement. | **PROHIBITED** in factory firmware, App Center bundles, Docker images, and default CDN model downloads. |
| **Ultralytics** (`ultralytics` package, YOLOv5/v8/v11 code or pretrained weights) | AGPL-3.0 copyleft license conflicts with commercial edge firmware distribution. | **PROHIBITED**. |
| Any **CC-BY-NC** / academic-only / non-commercial dataset weights | Non-commercial clause prohibits factory commercial shipment. | **PROHIBITED** in out-of-box commercial packages. |

---

## 5. DeepPCB Upstream MIT License Notice

The bundled demo weights and bare-PCB gallery overlays are derived from the **DeepPCB** dataset (`https://github.com/tangsanli5201/DeepPCB`). The upstream MIT copyright and permission notice is preserved verbatim below and in `gallery/ATTRIBUTION.md`. The README's research-only statement conflicts with it; see section 1:

```text
MIT License

Copyright (c) 2018 tangsanli5201

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 6. Gallery and Documentation Attribution

All gallery overlays and synthetic ArUco dimension screenshots are documented with source provenance and MIT copyright attribution in `gallery/ATTRIBUTION.md`.
