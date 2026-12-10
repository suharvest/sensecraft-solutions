# SO-ARM 候选镜像验收

## 已完成

2026-12-10，在 reComputer Industrial J4012 的 Orin NX 16GB 板端验证。系统为 Linux ARM64、L4T 36.4.3、5.15.148-tegra，运行 TensorRT 10.3.0。镜像使用独立 Compose 项目、端口和数据卷验收。

- 干净 Jetson 容器通过 CUDA NMS、6 张参考图的 FP32 孔位推理，以及 26 个 96×96 裁片的 FP32 分类。分类输出为 26×104，全部为有限值。
- 候选镜像加载两套引擎后返回健康状态，首次在 9.85 秒内就绪。H.265 回放覆盖相机未配置、离线、待空台标定、可检测四种状态。断流时拒绝检测确认，恢复后重新收到连续帧。重启容器后恢复相机设置与空台标定。
- 在交付镜像内复跑 18848 原版的 72 项回归，72 项全部通过，涵盖重复帧、遮挡、复核、翻面和离台。回归帧和空台样本仅挂载给验收环境。镜像内有 82 个工位运行文件，包含 6 幅定位参考图。配置目录和检测目录首次部署时为空。
- SenseCraft Solution 0.8.9 自带引擎通过方案校验与隔离导入。英语和中文各读回 1 个套餐、2 个步骤。SSH 部署为默认目标，也可在 Jetson 本机部署。Compose 配置校验通过。
- 旧的 18848、18781 容器以及正在运行的工时监测服务，验收前后的 ID、状态和启动时间一致。18769、18770、18782 三个用户服务的活动状态及启动时间一致。

## 从 Docker Hub 部署

在 SenseCraft 导入方案 ZIP，选择「SSH 部署」并连接目标 Jetson。部署时会拉取 Docker Hub 上已固定摘要的 ARM64 镜像。操作页默认在 `http://<Jetson IP>:18849/`。

Jetson 本机打开 `http://127.0.0.1:18850/` 配置相机并采集空台。远程配置使用 `ssh -N -L 18850:127.0.0.1:18850 <user>@<Jetson IP>`，再从本机浏览器打开同一地址。切换相机后需要重新拍空台。

## 构建与发布

`assets/docker/scripts/build.sh` 读取私有的三棵来源快照 `repo/`、`release/`、`rollout/` 与 SHA-256 锁定的 ARM64 CPython 3.10 wheel 目录，写入一个新的构建目录。构建只包含 18848 运行清单内的代码、模型、参考图片。相机地址、标定数据和验收素材留在设备或验收目录。

```bash
bash assets/docker/scripts/build.sh SOURCE_SNAPSHOT WHEELS NEW_BUILD_DIR \
  soarm-screw-inspection:0.1.0-rc1-r36.4.3
```

候选实测使用从 NVIDIA L4T 基础镜像构建并完成 GPU 预检的运行层。其 torchvision 0.22.0 CUDA wheel 取自原工位已验证的 torchvision 文件并重新封装，未复用工时应用层。Dockerfile 同时提供用同一套锁定 wheel 重新构建依赖的路径。

模型与必要参考素材已获公开分发授权。Docker Hub 版本 `chenduola6/soarm-screw-inspection:0.1.0-rc1-r36.4.3` 与板端实测镜像的 OCI 索引摘要一致。J4012 已用空的 Docker 配置按摘要匿名拉取。 [Docker Hub](https://hub.docker.com/r/chenduola6/soarm-screw-inspection/tags)

L4T 36.4.4、独立 PoE 相机现场测试和实物盲测待验证。
