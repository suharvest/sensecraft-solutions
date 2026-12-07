## 这个方案做什么

在单台边缘主机上完成多路摄像头行人追踪与平面空间融合。现有 RTSP 摄像头接入 `recomputer_j30` / `recomputer_j40`（NVIDIA TensorRT FP16）或 `recomputer_rk3588` / `recomputer_rk3576`（瑞芯微 RKNNLite NPU），在重叠视场与盲区走廊间保持连续全局 ID。

## 你会得到什么

- **跨摄像头全局 ID 融合**：结合单应矩阵地面投影、马氏距离 $\chi^2$ 门控与 OSNet Re-ID 外观相似度（5 场景标定融合基准下 IDF1 达 `0.8411`）。
- **零 PyTorch 精简运行时**：预置 `jetson-v1.0.0` / `rk-v1.0.0` ARM64 容器镜像，4 路离线基准峰值 RSS 内存仅 `602–774 MB`。
- **双语 SenseCraft 控制台**：在 `8000` 端口提供 4 路实景视频墙、同步平面轨迹地图、分阶段耗时监控及 WebSocket/REST 轨迹输出。

## 适合接到哪里

- 已有固定 RTSP 摄像头的零售门店、商场中庭、展厅及园区连廊，需要掌握整场逛店动线与停留分布而非单口进出计数。

## 使用须知

- 启动容器前，需在 `./models/` 放置目标板卡的检测与 OSNet Re-ID 权重，并在 `./configs/cameras_enhanced.yaml` 中配置现场 RTSP 地址与地面单应矩阵。
- 视频流全程在本地边缘主机处理，仅在 `8000` 端口对外提供控制台与结构化轨迹接口。
