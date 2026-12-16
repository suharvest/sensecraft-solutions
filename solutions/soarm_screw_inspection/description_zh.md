# SO-ARM 螺丝检测

## 这个方案能帮你做什么

用一台 PoE 相机和一台 Jetson，检查白色 SO-ARM 的 52 个螺丝孔位。操作员先放上机械臂检查一面 26 孔，再翻面检查另外 26 孔。看板会保留第一面的结果。

## 核心价值

Jetson 从原始画面里找到孔位、裁图分类，并等待多帧结果一致。看不清的孔会留在复核队列，操作员可以调整机械臂角度，或看放大图继续确认。首次使用时，在本机设置页按预览画面采集空台标定。

## 适用场景

小批量 SO-ARM 装配复检。相机固定在台面上方，由操作员手动翻面。

## 硬件要求

| 项目 | 要求 |
|---|---|
| Jetson | reComputer Industrial J4012，Orin NX 16 GB |
| 系统 | Ubuntu 22.04、ARM64、L4T 36.4.3、Docker Compose v2 与 NVIDIA 容器运行时 |
| 相机 | 一台 PoE 相机，提供 2560 × 1440 的 H.265 RTSP 视频 |
| 操作屏 | 浏览器可访问检测站，默认端口 18849 |

部署时，SenseCraft 会从 Docker Hub 拉取固定版本的 ARM64 镜像。 [Seeed Studio Wiki](https://wiki.seeedstudio.com/jetson/industrial-screw-inspection/)
