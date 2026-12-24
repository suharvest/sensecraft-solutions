## 套餐: A. reCamera Pro 直控 {#a_ai_camera}

reCamera Pro 在本机识别人脸、判定是否开门，并用 GPIO 直接驱动继电器。服务器只负责注册、下发人脸库和远程开门，断网或关机时照常刷脸开门。

- **服务器：** 一台装 Docker 的 Linux 服务器（不需要 GPU），运行人脸库、管理界面和 MQTT broker。
- **外设：** 继电器模块，干接点接门禁控制器的开门输入。

## 步骤 1: 部署人脸库与管理界面 {#p1_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

在一台服务器上启动人脸库、MQTT broker 和管理界面。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 一台装有 Docker 和 compose 插件的 Linux 服务器，门口设备能访问到它，不需要 GPU。
- **一个人脸服务**：注册人员时需要，全部门共用一个，没有它就不能注册。任选一种：
  - **跑在这台服务器上（最简单）：** 在表单里勾选「在本机启动人脸服务」。x86-64 和 ARM64 服务器都可以，约占 150 MB 内存。
  - **跑在另一台机器上：** 你的其他服务器，或另购一台 reComputer RK3588、RK3576、J30 或 J40。登录那台机器，用下面对应的命令启动，再把「人脸服务地址」填成 `http://<主机 IP>:18080`。

  其他 x86-64 或 ARM64 服务器：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip 主机（已装 Docker、Rockchip `rknpu2` 2.3.x 和 `rknn_toolkit_lite2`）：

  ```bash
  SOC=rk3588   # RK3576 主机改成 rk3576
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson 主机（JetPack 6，首次启动要几分钟）：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  执行 `curl http://localhost:18080/health`，看到 `"liveness":"loaded"` 就可以了。
- 还没准备好人脸服务、想先看管理界面时，「人脸服务地址」填 `demo`，**演示模式下注册的人不能开门**。准备好后重新部署，再在管理界面点「重建人脸库」。
- 服务器时钟已开启 NTP 同步，门口设备以它为准。
- 服务器上 8080（人脸库）、8088（管理界面）、1883（MQTT）端口空闲。
- 「门口设备」按本套餐选：reCamera Pro。
- 签名密钥和 admin token 自动生成，部署后在本步骤底部「自动生成的密钥」里查看。打开管理界面后，在登录页输入 admin token。

### 故障排查

> 💡 **参数与深度排障：** 人脸库同步时延、开门响应时间与已知退化形态，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#性能与实测数据)。


| 现象 | 处理 |
|---|---|
| 提示人脸服务没有响应、模型不同或没有加载活体 | 按提示检查人脸服务，在服务器上执行 `curl http://<主机 IP>:18080/health` 确认能访问。 |
| 提示「人脸服务没有启动」 | 在服务器上执行 `docker logs usa-face-service`，日志里有原因。 |
| 找不到 `docker compose` | 在服务器上安装 `docker-compose-plugin`。 |
| 提示 `NTP is not synchronised` | 在服务器上执行 `sudo timedatectl set-ntp true`。 |
| 8080 端口被占用 | 修改人脸库端口，后续步骤的人脸库地址用同一个端口。 |
| 8088 端口被占用 | 释放 8088 端口，后续步骤的管理界面页面固定打开这个端口。 |
| 人脸库接口返回 404 | 首次注册前属正常。 |
| 管理界面打不开 | 在服务器上执行 `docker logs usa-web` 查看原因。 |

### 部署目标 {#p1_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

部署到门口设备可以访问的一台 Linux 服务器。

### 部署目标 {#p1_facedb_local type=local config=devices/cloud_facedb.yaml}

部署到这台电脑。门口设备必须能访问这台电脑的 IP。

## 步骤 2: 注册人员 {#p1_register type=web_dashboard required=true config=devices/register_person.yaml}

在管理界面「人员库」为每个人上传 3 到 8 张照片完成注册。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 步骤 1 的 admin token，在管理界面登录页输入。
- 每人 3 到 8 张清晰的正脸照片。
- 步骤 1 的人脸服务在运行。

### 部署完成

- **人脸服务只在注册、补拍、换照片和重建人脸库时需要在线。** 注册完可以关掉它，删除人员也不需要它。
- 服务器关机后，门口的 reCamera Pro 仍能独立识别和开门；新增和删除的人要等服务器恢复后才生效。

### 故障排查

| 现象 | 处理 |
|---|---|
| 注册被拒，提示少于三张图 | 至少上传 3 张照片。 |
| 新注册的人门口无法识别 | 按步骤 5 确认设备已用上最新的库版本。仍不行就补拍几张在门口光线下的正脸照片。 |
| 回滚被拒并提示某个人 | 此人已被删除。通过注册或编辑发布新版本，不要回滚。 |
| 设备提示 `model_tag` 不匹配 | 步骤 1 的「门口设备」选错了，或还在演示模式。改正后重新部署步骤 1，再点「重建人脸库」。 |

## 步骤 3: 接继电器 {#p1_wire type=manual required=true config=devices/p1_recamera_pro_wiring.yaml}

把继电器接到摄像头和门禁控制器。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。

![reCamera Pro 继电器接线](gallery/wiring-recamera-pro.svg)

1. 用万用表确认 GPIO 130 是排针上哪个脚、输出为 3.3 V。
2. 摄像头 GPIO 130 → 继电器 SIG，3.3 V → VCC，GND → GND。想先测试可改接 LED 加限流电阻到 GPIO 130 与 GND。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。

### 故障排查

| 现象 | 处理 |
|---|---|
| GPIO 130 被其他程序占用 | 换一个空闲 GPIO，下一步填写对应编号。 |

## 步骤 4: 激活并配置 F1 门禁 {#p1_install type=recamera_pro_app required=true config=devices/p1_recamera_pro.yaml}

在摄像头上启动 F1 门禁并写入门禁设置，摄像头上正在运行的其他应用会被停止。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


先在摄像头上装好 F1 门禁（0.2.0 或以上）：

1. 登录摄像头的网页控制台，打开**应用中心**。
2. 找到 **F1 门禁**，点**安装**，等待安装完成。

表单中的服务器 IP、端口、匹配阈值与签名密钥自动取自步骤 1，只需填写门名称、GPIO 编号、继电器触点与断电后门的状态。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示应用未安装 | 按前置条件在应用中心安装 F1 门禁。 |
| 提示 `unknown parameter` | F1 门禁版本低于 0.2.0，在应用中心更新后重新部署。 |
| 激活超时 | 刚装完第一次激活较慢，重试一次。 |
| 提示 `npu.direct is busy` | 在应用中心停止正在运行的其他应用后重新部署。 |
| 上电时门开了一次 | 继电器触点选反了，改正后重新部署。 |

## 步骤 5: 核对人脸库已到设备 {#p1_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

在管理界面「设备」页确认门口设备用上了刚发布的库版本。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 门口设备已上电并联网。
- 至少注册了一个人。

### 故障排查

| 现象 | 处理 |
|---|---|
| `desired_version` 落后于服务端 `current` | 等 30 s 后刷新页面。 |
| `active_version` 落后于 `desired_version` | 查看 `last_error`，多为匹配阈值与步骤 1 不一致，用相同的值重新部署设备步骤。 |
| `signature.verified` 为 `null` | 正常，验签失败会显示在 `last_error`。 |
| `clock.valid` 为 `false` | 没有 NTP 的设备上属正常。 |
| 有人出现在 `only_on_device` | 有人直接在设备上注册过，下一个版本会覆盖。 |
| 页面为空 | 还没有设备上报，检查门口设备是否在线。 |

## 步骤 6: 验证这道门 {#p1_verify type=manual required=true verify=true config=devices/p1_verify_preview.yaml}

验证刷脸开门、照片拒绝、断网开门、远程开门，以及人脸库删除。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 继电器已接好门禁控制器（或已按步骤 3 接好 GPIO 测试 LED 电路），且已在步骤 2 至少注册了一个人。
- 步骤 1 的 admin token，在管理界面登录页输入。

### 部署完成

1. 已注册的人站到摄像头前：继电器响一次，事件为 `allowed`。脸要动一下或眨眼才放行。
2. 换一个没注册的人：不开门，事件为 `unknown_person`。
3. 举起已注册人的打印照片，再用手机屏幕播放他的照片：都不能开门。**有一次能开就不要启用这道门。**
4. 拔掉摄像头的网线再刷脸：照常开门；插回后，断网期间的开门记录会补到管理界面，门不会再响。
5. 在管理界面「设备」页点**开门**：继电器响一次（若按步骤 3 接测试 LED，则 LED 闪亮一次），回执为 `executed`。
6. 在人员库删除一个人：约 30 s 后设备同步并激活不含此人的新版本，且回滚到仍包含此人的旧版本会被拒绝。
7. 正式使用前：把摄像头和服务器放在受控网络里，管理界面放到 HTTPS 后面。

### 故障排查

| 现象 | 处理 |
|---|---|
| 照片能开门 | 停用这道门，确认 F1 门禁是 0.2.0 或以上。 |
| 回执为 `executed` 但继电器不响 | 检查继电器接线和设备上配置的引脚。 |
| 一次靠近继电器响两次 | 调大设备上的去抖时间后重测。 |
| 审计校验失败 | 保留日志文件，检查是否有两个进程在写它。 |
| 事件不再上报但门仍能开 | 门在摄像头本机开，不依赖服务器。检查摄像头能否连到服务器的 1883 端口，以及门的 MQTT 密码。 |
| 注册过的人站着不动时不开门 | 事件为 `liveness_unknown`。让他动一下头或眨眼。 |

## 套餐: B. reCamera PoE {#a_recamera_poe}

reCamera 2002 HQ PoE 识别人脸、判定是否开门，并用底板排针直接驱动继电器，开门路径不经过网络。

- **服务器：** 一台装 Docker 的 Linux 服务器（不需要 GPU），运行人脸库、管理界面和 MQTT broker。
- **摄像头：** reCamera 2002 HQ PoE，PoE 供电。
- **外设：** Grove Relay（SKU 103020005，SPST-NO，3.3–5 V 触发）接底板排针 D1，干接点接门禁控制器的开门输入。门控输入是常闭型时换 Grove - SPDT Relay 30A（SKU 103020012）。

## 步骤 1: 部署人脸库与管理界面 {#p6_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

在一台服务器上启动人脸库、MQTT broker 和管理界面。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 一台装有 Docker 和 compose 插件的 Linux 服务器，门口设备能访问到它，不需要 GPU。
- **一个人脸服务**：注册人员时需要，全部门共用一个，没有它就不能注册。任选一种：
  - **跑在这台服务器上（最简单）：** 在表单里勾选「在本机启动人脸服务」。x86-64 和 ARM64 服务器都可以，约占 150 MB 内存。
  - **跑在另一台机器上：** 你的其他服务器，或另购一台 reComputer RK3588、RK3576、J30 或 J40。登录那台机器，用下面对应的命令启动，再把「人脸服务地址」填成 `http://<主机 IP>:18080`。

  其他 x86-64 或 ARM64 服务器：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip 主机（已装 Docker、Rockchip `rknpu2` 2.3.x 和 `rknn_toolkit_lite2`）：

  ```bash
  SOC=rk3588   # RK3576 主机改成 rk3576
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson 主机（JetPack 6，首次启动要几分钟）：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  执行 `curl http://localhost:18080/health`，看到 `"liveness":"loaded"` 就可以了。
- 还没准备好人脸服务、想先看管理界面时，「人脸服务地址」填 `demo`，**演示模式下注册的人不能开门**。准备好后重新部署，再在管理界面点「重建人脸库」。
- 服务器时钟已开启 NTP 同步，门口设备以它为准。
- 服务器上 8080（人脸库）、8088（管理界面）、1883（MQTT）端口空闲。
- 「门口设备」选标准版 reCamera，给摄像头定一个设备 ID，「设备控制端点」保持 `[]`。本步骤会为管理界面和摄像头各建一个 MQTT 账号。
- 签名密钥、admin token 和 MQTT 密码自动生成，部署后在本步骤底部「自动生成的密钥」里查看。打开管理界面后，在登录页输入 admin token。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示人脸服务没有响应、模型不同或没有加载活体 | 按提示检查人脸服务，在服务器上执行 `curl http://<主机 IP>:18080/health` 确认能访问。 |
| 提示「人脸服务没有启动」 | 在服务器上执行 `docker logs usa-face-service`，日志里有原因。 |
| 找不到 `docker compose` | 在服务器上安装 `docker-compose-plugin`。 |
| 提示 `NTP is not synchronised` | 在服务器上执行 `sudo timedatectl set-ntp true`。 |
| 8080 端口被占用 | 修改人脸库端口，后续步骤的人脸库地址用同一个端口。 |
| 8088 端口被占用 | 释放 8088 端口，后续步骤的管理界面页面固定打开这个端口。 |
| 人脸库接口返回 404 | 首次注册前属正常。 |
| 管理界面打不开 | 在服务器上执行 `docker logs usa-web` 查看原因。 |

### 部署目标 {#p6_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

部署到门口设备可以访问的一台 Linux 服务器。

### 部署目标 {#p6_facedb_local type=local config=devices/cloud_facedb.yaml}

部署到这台电脑。门口设备必须能访问这台电脑的 IP。

## 步骤 2: 注册人员 {#p6_register type=web_dashboard required=true config=devices/register_person.yaml}

在管理界面「人员库」为每个人上传 3 到 8 张照片完成注册。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 步骤 1 的 admin token，在管理界面登录页输入。
- 每人 3 到 8 张清晰的正脸照片。
- 步骤 1 的人脸服务在运行。

### 部署完成

- **人脸服务只在注册、补拍、换照片和重建人脸库时需要在线。** 注册完可以关掉它，删除人员也不需要它。
- 门口的 reCamera 用下发的照片自己计算特征并识别，人脸服务和管理界面都停掉也能继续识别。
- 门口的人脸库不再更新时，新增和删除的人要等管理界面恢复后才生效。

### 故障排查

| 现象 | 处理 |
|---|---|
| 注册被拒，提示少于三张图 | 至少上传 3 张照片。 |
| 新注册的人门仍不开 | 等 30 s 让设备拉取新版本后再试。 |
| 回滚被拒并提示某个人 | 此人已被删除。通过注册或编辑发布新版本，不要回滚。 |
| 设备提示 `model_tag` 不匹配 | 步骤 1 的「门口设备」选错了，或还在演示模式。改正后重新部署步骤 1，再点「重建人脸库」。 |

## 步骤 3: 在摄像头上安装 F1 门禁 {#p6_install type=recamera_cpp required=true config=devices/p6_recamera_poe.yaml}

在 reCamera PoE 上安装门禁应用并写入人脸库设置。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 摄像头通过 USB-C 连接（IP `192.168.42.1`）或在同一网络，并知道 `recamera` 用户的 SSH 密码。
- 摄像头能访问 `http://<服务器 IP>:8080`。
- `/userdata` 至少 20 MB 空闲。
- 器材：Grove Relay（SKU 103020005）、它自带的 4 芯 Grove 线、杜邦线（排针不是 Grove 座，Grove 线另一端要转成单根）、一路 3.3–5 V 电源、万用表。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


![reCamera 2002 HQ PoE 继电器接线](gallery/wiring-recamera-2002-poe.svg)

1. **认准排针脚位**（[官方 wiki](https://wiki.seeedstudio.com/reCamera_hq_poe_hardware_and_specs/)）：**GND、GPIO488、GPIO487、TX、GPIO490、RX**。三路 IO 是 D1 = GPIO490、CLK = GPIO487、SMD = GPIO488，本方案用 D1。
2. **排针没有供电脚**，继电器 VCC 另外取电，见下方「继电器怎么取电」。GPIO 输出 3.3 V 逻辑电平，而 Grove Relay 工作电流 100 mA，GPIO 带不动，只接 SIG。这条路线不需要 XIAO。
3. **电平未文档化**，接继电器之前先用万用表量 GPIO490 的高电平。
4. **接三根线**，继电器的 NC 线不接：排针 GPIO490 → 继电器 **SIG**，5 V → **VCC**，排针 GND → **GND**（取电电源的地也接到这里）。
5. **先用 LED 试。** LED 加限流电阻接在 GPIO490 与 GND 之间，部署后看它是否按配置的脉宽亮一次；确认引脚和极性都对，再换成继电器。
6. **确认继电器每个脉冲响一次。** 不响就回到第 3 步核对电平。
7. **接门禁控制器。** 继电器 **COM** 与 **NO** 接门控的开门输入，这两个端子上量不到我们的电压。断电开门的电磁锁需要常闭触点，Grove Relay 没有 NC 端子，换 Grove - SPDT Relay 30A（SKU 103020012），接 COM 与 NC。
8. 在表单中填写执行器 ID。设备 ID、摄像头 MQTT 密码、人脸库地址、匹配阈值、签名密钥已从步骤 1 带入；只有摄像头访问服务器的地址不同才需要改地址。然后部署。

**继电器怎么取电。** 两种都行：

外部 5 V——一个 5 V USB 充电头，或门控侧已有的 12 V 经 DC-DC 降到 5 V，电源的地接到排针 GND，不用动板子。

板上焊接——PoE 底板（B3 PoE v1.2）上有 5 V 与 GND 焊盘，位置见下图，焊两根线出来。PoE 供电总量有限（板上保险 2 A、主路标称 1.2 A），继电器 100 mA 在余量内。焊前用万用表确认这两点是 5 V 与 GND。

![reCamera B3 PoE 底板上的 5V 与 GND 焊盘](gallery/poe-5v-gnd-pads.jpg)

### 故障排查

| 现象 | 处理 |
|---|---|
| 摄像头上仍是原厂 face-recognition 应用 | 在摄像头上移除 `face-recognition` 后重新部署。 |
| `agent.log` 结尾是 `thresholds are not single-sourced` | 重新部署这一步，不要手动修改 `/userdata/f1-access/face-recognition.conf`。 |
| 一个库版本都没激活 | 确认摄像头能访问人脸库地址；匹配阈值若被改成与步骤 1 不同的值，改回后重新部署。 |
| 启动时门开了一次 | 有效电平选错，接门禁控制器之前先改正。 |
| 继电器一直不响 | 确认接的是排针 D1，且 `/userdata/f1-access/face-recognition.conf` 中 `[gpio] enabled = true`。 |
| `agent.log` 出现 `CONNACK refused` | 摄像头的 MQTT 账号不存在或密码不同。重新部署步骤 1，再部署本步骤。 |
| 应用启动不了，提示 Home Assistant | 在这台摄像头上关闭 Home Assistant 集成，再重新部署。 |

## 步骤 4: 核对人脸库已到设备 {#p6_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

在管理界面「设备」页确认门口设备用上了刚发布的库版本。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 摄像头已上电并联网。
- 至少注册了一个人。

### 故障排查

| 现象 | 处理 |
|---|---|
| `desired_version` 落后于服务端 `current` | 等 30 s 后刷新页面。 |
| `active_version` 落后于 `desired_version` | 查看 `last_error`，多为匹配阈值与步骤 1 不一致，用相同的值重新部署设备步骤。 |
| `signature.verified` 为 `null` | 正常，验签失败会显示在 `last_error`。 |
| `clock.valid` 为 `false` | 没有 NTP 的设备上属正常。 |
| 有人出现在 `only_on_device` | 有人直接在设备上注册过，下一个版本会覆盖。 |
| 页面为空 | 确认摄像头能访问服务器 1883 端口，并查看摄像头上的 `/userdata/f1-access/agent.log`。 |

## 步骤 5: 验证这道门 {#p6_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

测试这道门：注册的人能开，照片不能开，远程开门可用。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 门禁控制器已接好，至少注册了一个人。
- 此人的一张打印照片。
- 步骤 1 的 admin token，在管理界面登录页输入。

### 部署完成

1. 已注册的人站到摄像头前：继电器响一次，管理界面出现放行事件。
2. 马上退开再上前：管理界面出现 `debounced`，继电器不再响。
3. 举起打印照片：管理界面出现 `liveness_failed`，继电器不响。
4. 在管理界面「设备」页点开门：继电器响一次，回执为 `executed`。
5. 删除一个人：30 s 内门不再为他打开，回滚到仍包含此人的版本会被拒绝。
6. 断开服务器后站到摄像头前：门照常打开，服务器恢复后管理界面补上这条事件。远程开门需要服务器在线。
7. 正式使用前：broker 要求账号但不加密。服务器和摄像头放在访客进不来的网络里，管理界面放到 HTTPS 后面。

**增加更多门。** 每台摄像头要有自己的账号。在服务器上进入部署目录的 `assets/cloud`，换成你自己的密码（至少 12 个字符）执行下面的命令，再用它重复步骤 3：

```bash
DOOR_MQTT_PASSWORD='<摄像头密码>' sh broker/add-door.sh broker <设备 ID>
```

### 故障排查

| 现象 | 处理 |
|---|---|
| 照片能开门 | 停用这道门，检查识别服务 `/health` 中活体为 `loaded`。 |
| 回执为 `executed` 但继电器不响 | 检查排针 D1 的接线和继电器的触发电平。 |
| 一次靠近继电器响两次 | 调大设备上的去抖时间后重测。 |
| 审计校验失败 | 保留日志文件，检查是否有两个进程在写它。 |
| 管理界面没有事件 | 检查摄像头能访问服务器 1883 端口。 |

## 套餐: C. 标准版 reCamera（2002 / 2002w） {#a_recamera_std}

reCamera 2002 或 2002w 识别人脸并判定是否开门。摄像头没有可用排针，开门指令经 MQTT 发到继电器节点。

- **服务器：** 一台装 Docker 的 Linux 服务器（不需要 GPU），运行人脸库、管理界面和 MQTT broker。
- **摄像头：** reCamera 2002 或 2002w。
- **继电器节点：** XIAO ESP32-S3 加 Grove Relay，接入摄像头所在网络的 2.4 GHz Wi-Fi。它直接与摄像头配对，干接点接门禁控制器的开门输入。服务器关机时照常开门。

## 步骤 1: 部署人脸库与管理界面 {#p5_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

在一台服务器上启动人脸库、MQTT broker 和管理界面。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 一台装有 Docker 和 compose 插件的 Linux 服务器，门口设备能访问到它，不需要 GPU。
- **一个人脸服务**：注册人员时需要，全部门共用一个，没有它就不能注册。任选一种：
  - **跑在这台服务器上（最简单）：** 在表单里勾选「在本机启动人脸服务」。x86-64 和 ARM64 服务器都可以，约占 150 MB 内存。
  - **跑在另一台机器上：** 你的其他服务器，或另购一台 reComputer RK3588、RK3576、J30 或 J40。登录那台机器，用下面对应的命令启动，再把「人脸服务地址」填成 `http://<主机 IP>:18080`。

  其他 x86-64 或 ARM64 服务器：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    -v ~/face-service/models:/models:ro sensecraft-missionpack.seeed.cn/solution/usa-face-rec-cpu:0.1.0
  ```

  Rockchip 主机（已装 Docker、Rockchip `rknpu2` 2.3.x 和 `rknn_toolkit_lite2`）：

  ```bash
  SOC=rk3588   # RK3576 主机改成 rk3576
  mkdir -p ~/face-service/models && cd ~/face-service/models
  for m in scrfd_500m arcface_mbf512 liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.$SOC.fp16.rknn
  done
  P=/usr/lib/python3/dist-packages
  docker run -d --name face-service --restart unless-stopped -p 18080:8080 \
    --device /dev/dri --security-opt systempaths=unconfined \
    -v $PWD:/models:ro -v /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro \
    -v $P/rknnlite:/rknnsite/rknnlite:ro -v $P/ruamel:/rknnsite/ruamel:ro -v $P/psutil:/rknnsite/psutil:ro \
    -e FACE_DETECTION_MODEL=/models/scrfd_500m.$SOC.fp16.rknn \
    -e FACE_RECOGNITION_MODEL=/models/arcface_mbf512.$SOC.fp16.rknn \
    -e FACE_LIVENESS_MODEL=/models/liveness_minifasnet.$SOC.fp16.rknn \
    sensecraft-missionpack.seeed.cn/solution/usa-face-rec-rknn:0.1.0
  ```

  Jetson 主机（JetPack 6，首次启动要几分钟）：

  ```bash
  mkdir -p ~/face-service/models/onnx && cd ~/face-service/models/onnx
  for m in scrfd_500m arcface_mobilefacenet liveness_minifasnet; do
    curl -fO https://sensecraft-statics.seeed.cc/solution-app/unmanned_store_access/models/$m.onnx
  done
  docker run -d --name face-service --restart unless-stopped --runtime nvidia -p 18080:8080 \
    -v ~/face-service/models:/models \
    -v /usr/lib/python3.10/dist-packages/tensorrt:/usr/local/lib/python3.10/dist-packages/tensorrt:ro \
    -v /usr/lib/aarch64-linux-gnu:/opt/host-libs:ro \
    -v /usr/local/cuda/targets/aarch64-linux/lib:/opt/host-cuda-libs:ro \
    -e LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu:/opt/host-cuda-libs:/usr/local/cuda/lib64:/usr/lib/aarch64-linux-gnu/tegra:/opt/host-libs \
    sensecraft-missionpack.seeed.cn/solution/face-rec-api:0.2.0-usa-jetson
  ```

  执行 `curl http://localhost:18080/health`，看到 `"liveness":"loaded"` 就可以了。
- 还没准备好人脸服务、想先看管理界面时，「人脸服务地址」填 `demo`，**演示模式下注册的人不能开门**。准备好后重新部署，再在管理界面点「重建人脸库」。
- 服务器时钟已开启 NTP 同步，门口设备以它为准。
- 服务器上 8080（人脸库）、8088（管理界面）、1883（MQTT）端口空闲。
- 「门口设备」选标准版 reCamera，给摄像头定一个设备 ID，「设备控制端点」保持 `[]`。本步骤会为管理界面和摄像头各建一个 MQTT 账号。
- 签名密钥、admin token 和MQTT 密码自动生成，部署后在本步骤底部「自动生成的密钥」里查看。打开管理界面后，在登录页输入 admin token。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示人脸服务没有响应、模型不同或没有加载活体 | 按提示检查人脸服务，在服务器上执行 `curl http://<主机 IP>:18080/health` 确认能访问。 |
| 提示「人脸服务没有启动」 | 在服务器上执行 `docker logs usa-face-service`，日志里有原因。 |
| 找不到 `docker compose` | 在服务器上安装 `docker-compose-plugin`。 |
| 提示 `NTP is not synchronised` | 在服务器上执行 `sudo timedatectl set-ntp true`。 |
| 8080 端口被占用 | 修改人脸库端口，后续步骤的人脸库地址用同一个端口。 |
| 8088 端口被占用 | 释放 8088 端口，后续步骤的管理界面页面固定打开这个端口。 |
| 人脸库接口返回 404 | 首次注册前属正常。 |
| 管理界面打不开 | 在服务器上执行 `docker logs usa-web` 查看原因。 |

### 部署目标 {#p5_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

部署到门口设备可以访问的一台 Linux 服务器。

### 部署目标 {#p5_facedb_local type=local config=devices/cloud_facedb.yaml}

部署到这台电脑。门口设备必须能访问这台电脑的 IP。

## 步骤 2: 注册人员 {#p5_register type=web_dashboard required=true config=devices/register_person.yaml}

在管理界面「人员库」为每个人上传 3 到 8 张照片完成注册。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 步骤 1 的 admin token，在管理界面登录页输入。
- 每人 3 到 8 张清晰的正脸照片。
- 步骤 1 的人脸服务在运行。

### 部署完成

- **人脸服务只在注册、补拍、换照片和重建人脸库时需要在线。** 注册完可以关掉它，删除人员也不需要它。
- 门口的 reCamera 用下发的照片自己计算特征并识别，人脸服务和管理界面都停掉也能继续识别。
- 门口的人脸库不再更新时，新增和删除的人要等管理界面恢复后才生效。

### 故障排查

| 现象 | 处理 |
|---|---|
| 注册被拒，提示少于三张图 | 至少上传 3 张照片。 |
| 新注册的人门仍不开 | 等 30 s 让设备拉取新版本后再试。 |
| 回滚被拒并提示某个人 | 此人已被删除。通过注册或编辑发布新版本，不要回滚。 |
| 设备提示 `model_tag` 不匹配 | 步骤 1 的「门口设备」选错了，或还在演示模式。改正后重新部署步骤 1，再点「重建人脸库」。 |

## 步骤 3: 在摄像头上安装 F1 门禁 {#p5_install type=recamera_cpp required=true config=devices/p5_recamera_std.yaml}

在 reCamera 上安装门禁应用并写入人脸库设置。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 摄像头通过 USB-C 连接（IP `192.168.42.1`）或在同一网络，并知道 `recamera` 用户的 SSH 密码。
- 摄像头能访问 `http://<服务器 IP>:8080`。
- `/userdata` 至少 20 MB 空闲。
- 设备 ID、摄像头 MQTT 密码、人脸库地址、匹配阈值、签名密钥已从步骤 1 带入。只有摄像头访问服务器的地址不同才需要改地址。
- 给继电器定一个 ID。配对密钥自动生成，步骤 4 要用到这两项。

### 故障排查

| 现象 | 处理 |
|---|---|
| 摄像头上仍是原厂 face-recognition 应用 | 在摄像头上移除 `face-recognition` 后重新部署。 |
| `agent.log` 结尾是 `thresholds are not single-sourced` | 重新部署这一步，不要手动修改 `/userdata/f1-access/face-recognition.conf`。 |
| 一个库版本都没激活 | 确认摄像头能访问人脸库地址；匹配阈值若被改成与步骤 1 不同的值，改回后重新部署。 |
| `agent.log` 出现 `CONNACK refused` | 摄像头的 MQTT 账号不存在或密码不同。重新部署步骤 1，再部署本步骤。 |
| `agent.log` 出现 `gpio.enabled = true` | 这台摄像头以前按直连继电器配置过。重新部署本步骤。 |
| 应用启动不了，提示 Home Assistant | 在这台摄像头上关闭 Home Assistant 集成，再重新部署。 |

## 步骤 4: 烧录并设置继电器节点 {#p5_relay type=esp32_usb required=true config=devices/p5_relay_node.yaml}

把继电器固件写入 XIAO ESP32-S3，再让它与摄像头配对。

### 前置条件

- 装好天线的 XIAO ESP32-S3、Grove Relay、USB-C 数据线。
- 门口 2.4 GHz Wi-Fi 的名称和密码。
- 步骤 3 的继电器 ID 和配对密钥。
- 节点与摄像头在同一个网络，没有被访客网络或客户端隔离分开。

### 接线

![XIAO ESP32-S3 继电器接线](gallery/wiring-xiao-relay.svg)

1. 先不接门禁控制器。XIAO D0（GPIO1）→ 继电器 SIG，3V3 → VCC，GND → GND。
2. 用 USB-C 把 XIAO 接到这台电脑，然后部署。

### 部署完成

1. XIAO 上的灯闪烁。用手机连接 Wi-Fi `relay-setup-XXXX`，密码 `relay-setup`，打开 `http://192.168.4.1`。
2. 填写 Wi-Fi 名称和密码、继电器 ID、配对密钥，摄像头地址留空，保存。
3. 节点重启后自己找到摄像头，摄像头换了 IP 也一样。**灯常亮表示已连上。**
4. 步骤 6 确认每次开门只响一次后，再把继电器 COM、NO 接到门禁控制器的开门输入。断电开门的锁要接 COM、NC，Grove Relay 没有 NC 端子，请换 Grove - SPDT Relay 30A。

以后要改设置，长按 BOOT 键 5 秒。设置模式下继电器不动作。

### 故障排查

| 现象 | 处理 |
|---|---|
| 找不到主板 | 按住 BOOT，按一下 RESET，松开 BOOT，再部署。 |
| 没有 `relay-setup-XXXX` 这个 Wi-Fi | 节点已有设置，长按 BOOT 键 5 秒。 |
| 保存后灯不常亮 | 检查 Wi-Fi 名称和密码，继电器 ID 和配对密钥要与步骤 3 一致。都对的话，是网络拦了自动发现（mDNS）：在路由器的 DHCP 设置里，按摄像头标签上的 MAC 地址给它保留一个固定 IP，再把这个 IP 填到设置页。 |
| 打不开 `192.168.4.1` | 关掉手机移动数据，保持连接 `relay-setup` 这个 Wi-Fi。 |

## 步骤 5: 核对人脸库已到设备 {#p5_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

在管理界面「设备」页确认门口设备用上了刚发布的库版本。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 摄像头已上电并联网。
- 至少注册了一个人。

### 故障排查

| 现象 | 处理 |
|---|---|
| `desired_version` 落后于服务端 `current` | 等 30 s 后刷新页面。 |
| `active_version` 落后于 `desired_version` | 查看 `last_error`，多为匹配阈值与步骤 1 不一致，用相同的值重新部署设备步骤。 |
| `signature.verified` 为 `null` | 正常，验签失败会显示在 `last_error`。 |
| `clock.valid` 为 `false` | 没有 NTP 的设备上属正常。 |
| 有人出现在 `only_on_device` | 有人直接在设备上注册过，下一个版本会覆盖。 |
| 页面为空 | 确认摄像头能访问服务器 1883 端口，并查看摄像头上的 `/userdata/f1-access/agent.log`。 |

## 步骤 6: 验证这道门 {#p5_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

测试这道门：注册的人能开，照片不能开，远程开门可用。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 继电器节点的灯常亮，至少注册了一个人。
- 此人的一张打印照片。
- 步骤 1 的 admin token，在管理界面登录页输入。

### 部署完成

1. 已注册的人站到摄像头前：继电器响一次，管理界面出现放行事件。
2. 马上退开再上前：管理界面出现 `debounced`，继电器不再响。
3. 举起打印照片：管理界面出现 `liveness_failed`，继电器不响。
4. 在管理界面「设备」页点开门：继电器响一次，回执为 `executed`。
5. 删除一个人：30 s 内门不再为他打开，回滚到仍包含此人的版本会被拒绝。
6. 断开服务器后站到摄像头前：门照常打开。远程开门需要服务器在线。
7. 拔掉继电器节点电源：20 s 内管理界面显示继电器离线，开门结果为 `failed`。重新上电：继电器不会自己响。
8. 正式使用前：broker 要求账号但不加密。服务器、摄像头和继电器节点放在访客进不来的网络里，管理界面放到 HTTPS 后面。

**增加更多门。** 每台摄像头要有自己的账号。在服务器上进入部署目录的 `assets/cloud`，换成你自己的密码（至少 12 个字符）执行下面的命令，再用它和新的继电器 ID 重复步骤 3 和 4：

```bash
DOOR_MQTT_PASSWORD='<摄像头密码>' sh broker/add-door.sh broker <设备 ID>
```

### 故障排查

| 现象 | 处理 |
|---|---|
| 照片能开门 | 停用这道门，检查识别服务 `/health` 中活体为 `loaded`。 |
| 回执为 `executed` 但继电器不响 | 确认 SIG 接在 D0（GPIO1），继电器有供电。`executed` 表示节点已切换输出，它不检测触点，也不检测门。 |
| 回执为 `failed`，未确认开门 | 看详情。`relay node is offline`：检查节点供电和 Wi-Fi。`no answer`：门可能已经开过，先看一眼再点。系统不会自动重发。 |
| 远程开门被拒，代码 `ISSUED_AT_FUTURE` 或 `TTL_EXPIRED` | 摄像头还没从服务器取到时间，或服务器时钟不准。确认摄像头能访问人脸库地址。 |
| 一次靠近继电器响两次 | 调大 `/userdata/f1-access/face-recognition.conf` 中的 `debounce_s` 后重测。 |
| 审计校验失败 | 保留日志文件，检查是否有两个进程在写它。 |
| 管理界面没有事件 | 检查摄像头能访问服务器 1883 端口。 |

## 套餐: D. AI 主机 + 现有摄像头 {#b_ai_host}

AI 主机拉取门口现有摄像头的 RTSP 流，识别人脸并判定是否开门。

- **服务器：** 一台装 Docker 的 Linux 服务器（不需要 GPU），运行人脸库、管理界面和 MQTT broker。
- **摄像头：** 门口现有的 RTSP 摄像头。
- **外设：** 继电器模块，干接点接门禁控制器的开门输入。

## 步骤 1: 部署人脸库与管理界面 {#p2_cloud_facedb type=docker_deploy required=true config=devices/cloud_facedb.yaml}

在一台服务器上启动人脸库、MQTT broker 和管理界面。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 一台装有 Docker 和 compose 插件的 Linux 服务器，门口设备能访问到它，不需要 GPU。
- 服务器时钟已开启 NTP 同步，门口设备以它为准。
- 服务器上 8080（人脸库）、8088（管理界面）、1883（MQTT）端口空闲。
- 「门口设备」按本套餐选：AI 主机。
- 不勾选「在本机启动人脸服务」，「人脸服务地址」填门禁主机的地址：`http://<门禁主机 IP>:18080`。主机可以稍后在步骤 3 部署。
- 签名密钥和 admin token 自动生成，部署后在本步骤底部「自动生成的密钥」里查看。打开管理界面后，在登录页输入 admin token。

### 故障排查

| 现象 | 处理 |
|---|---|
| 找不到 `docker compose` | 在服务器上安装 `docker-compose-plugin`。 |
| 提示 `NTP is not synchronised` | 在服务器上执行 `sudo timedatectl set-ntp true`。 |
| 8080 端口被占用 | 修改人脸库端口，后续步骤的人脸库地址用同一个端口。 |
| 8088 端口被占用 | 释放 8088 端口，后续步骤的管理界面页面固定打开这个端口。 |
| 人脸库接口返回 404 | 首次注册前属正常。 |
| 管理界面打不开 | 在服务器上执行 `docker logs usa-web` 查看原因。 |

### 部署目标 {#p2_facedb_remote type=remote config=devices/cloud_facedb.yaml default=true}

部署到门口设备可以访问的一台 Linux 服务器。

### 部署目标 {#p2_facedb_local type=local config=devices/cloud_facedb.yaml}

部署到这台电脑。门口设备必须能访问这台电脑的 IP。

## 步骤 2: 注册人员 {#p2_register type=web_dashboard required=true config=devices/register_person.yaml}

在管理界面「人员库」为每个人上传 3 到 8 张照片完成注册。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 步骤 1 的 admin token，在管理界面登录页输入。
- 每人 3 到 8 张清晰的正脸照片。
- 人脸服务在线。它随步骤 3 部署在门禁主机上，**第一次使用请先完成步骤 3，再回来注册**。

### 故障排查

| 现象 | 处理 |
|---|---|
| 注册被拒，提示少于三张图 | 至少上传 3 张照片。 |
| 新注册的人门仍不开 | 等 30 秒后再试。新装的门第一次拿到人脸库最长要 5 分钟，执行 `docker restart usa-access-node` 可立即拉取。 |
| 回滚被拒并提示某个人 | 此人已被删除。通过注册或编辑发布新版本，不要回滚。 |
| 设备提示 `model_tag` 不匹配 | 步骤 1 的「门口设备」选错了，或还在演示模式。改正后重新部署步骤 1，再点「重建人脸库」。 |

## 步骤 3: 部署门禁节点（直连继电器） {#p2_deploy type=docker_deploy required=false config=devices/p2_j20.yaml}

在主机上拉起识别服务与门禁节点（继电器直接接在主机上）。若开门指令经 MQTT 发给独立继电器节点，跳过本步改用步骤 4。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 主机上装好 Docker 与 compose 插件。
- 摄像头的 RTSP 地址已在主机上测通。
- 能访问 `sensecraft-statics.seeed.cc`，用于下载约 18 MB 模型文件。
- 至少 15 GB 可用空间。首次启动要在主机上生成模型引擎，需要几分钟。
- 门锁类型：断电开门（fail-safe）还是断电保持锁闭（fail-secure）。

### 部署完成

**注册过的人默认都能进这道门，全天有效。** 在管理界面删除某个人后，门口约 30 秒内不再放行。

要停用某个人或限制时段，在主机上编辑 `access-node.json` 的 `policy` 部分，再执行 `docker restart usa-access-node`：

| 要做什么 | 在 `policy` 里写 |
|---|---|
| 停用一个人 | `"persons": [{"person_id": "p_alice", "enabled": false}]` |
| 拉黑一个人 | `"blocklist": ["p_alice"]` |
| 每天 8 点到 22 点放行 | `"schedule": [{"days": [0, 1, 2, 3, 4, 5, 6], "start": "08:00", "end": "22:00"}]` |
| 夜班，周五 22 点到周六 6 点 | `"schedule": [{"days": [4], "start": "22:00", "end": "06:00"}]` |

- 文件在主机的 `unmanned-store-access/p2_j20/config/`（Jetson）、`unmanned-store-access-rk3588/p2_rk3588/config/` 或 `unmanned-store-access-rk3576/p2_rk3576/config/`。
- `days` 里 0 是周一、6 是周日。跨午夜的时段按开始那天算。
- 时段按 `timezone` 计算。部署日志里的 `timezone in effect` 是实际生效的时区。
- 规则只对这道门有效，每道门分别设置。重新部署会保留。

**匹配阈值**默认 0.40，是判定为本人所需的最低相似度。调高会更常拒绝已注册的人，调低会增加认错人的可能。

**上线前必须在现场测试**：让已注册的人和没注册的人分别刷脸，再用打印照片和手机屏幕翻拍已注册的人。翻拍能开门就不要启用。

**从旧版本升级**：重新部署步骤 1 和本步骤，人脸库和人员都会保留。

- 原来配了准入时段、没有时区的门，升级后仍按 UTC 计算，部署日志会给出提示。先确认时段写的是当地时间，再填写「时区」重新部署。
- Jetson 换了检测模型。管理界面提示人脸库由另一个模型生成时，点「重建人脸库」，用保存的注册照片重新计算；没有照片的人要重新注册。
- **重建完成前不能注册、改名或删除人员。** 这期间要禁止某人进门，在每道门上把他加入 `blocklist`。

### 故障排查

| 现象 | 处理 |
|---|---|
| `access-node` 反复重启，日志有 `config error:` | 执行 `docker compose exec access-node access-node check-config` 查看被拒的配置项。 |
| `access-node` 一直 `unhealthy` | 执行 `docker compose exec access-node access-node healthcheck` 查看哪一项不通。 |
| 提示 `LIVENESS IS NOT LOADED` | 确认模型下载完成后重新部署。 |
| RTSP 在笔记本上能播、主机上不能 | 检查主机到摄像头的网络和 RTSP 账号密码。 |
| 明文人脸库地址被拒 | 先部署步骤 1 生成签名密钥，再重新部署这一步。 |
| 启动时门开了一次 | 有效电平反了，接门禁控制器之前先改正。 |

### 部署目标 {#p2_j30 type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/p2_j20.yaml default=true}

继电器接 40-pin 排针（JetPack 6 / Tegra 5.15）。**GPIO 接口选 libgpiod**，**GPIO 控制器填 gpiochip0**，线号填排针对照表中的空闲线（例如 pin 31 = line `106`）。若使用带光隔 DO 且导出 `/sys/class/gpio` 的工业载板，**GPIO 接口选 sysfs** 并填写实测 DO 的 sysfs 编号。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


![AI 主机继电器接线](gallery/wiring-host-relay.svg)

1. 在主机上执行 `gpioinfo`，选一条空闲的 40-pin 排针线（例如 pin 31 = `gpiochip0` line `106`）。
2. pin 31（line 106）→ 继电器 SIG，pin 1（3V3）→ VCC，pin 6（GND）→ GND。想先测试可改接 LED 加限流电阻到 pin 31 与 GND。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。
4. 在表单中设置 GPIO 接口 `libgpiod`、GPIO 控制器 `gpiochip0`、GPIO 线号 `106`、有效电平、继电器触点、失效模式。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示 `/dev/gpiochip0 does not exist on this box` | 执行 `gpioinfo`，填写它列出的控制器名。 |
| 提示 `gpio N is ALREADY EXPORTED` | 该输出被其他程序占用，换一路 DO 或停掉那个程序。 |

### 部署目标 {#p2_jetson type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/p2_j20.yaml}

继电器接 40-pin 排针。**GPIO 接口选 libgpiod**，**GPIO 控制器填 gpiochip0**，线号按下表填写：

| 排针 pin | 名称 | `gpiochip0` line |
|---|---|---|
| 7  | GPIO09    | 144 |
| 11 | UART1_RTS | 112 |
| 12 | I2S0_SCLK | 50  |
| 13 | SPI1_SCK  | 122 |
| 15 | GPIO12    | 85  |
| 16 | SPI1_CS1  | 126 |
| 18 | SPI1_CS0  | 125 |
| 22 | SPI1_MISO | 123 |
| 29 | GPIO01    | 105 |
| 31 | GPIO11    | 106 |
| 32 | GPIO07    | 41  |
| 33 | GPIO13    | 43  |
| 35 | I2S0_FS   | 53  |
| 36 | UART1_CTS | 113 |
| 37 | SPI1_MOSI | 124 |
| 38 | I2S0_SDIN | 52  |
| 40 | I2S0_SDOUT| 51  |

pin 1/17 是 3V3，2/4 是 5V，6/9/14/20/25/30/34/39 是 GND。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


![AI 主机继电器接线](gallery/wiring-host-relay.svg)

1. 在主机上执行 `gpioinfo`，从表中选一条未标 `[used]` 的线。
2. pin 31（line 106）→ 继电器 SIG，pin 1（3V3）→ VCC，pin 6（GND）→ GND。想先测试可改接 LED 加限流电阻到 pin 31 与 GND。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。
4. 在表单中设置 GPIO 接口 `libgpiod`、GPIO 控制器 `gpiochip0`、GPIO 线号 `106`、有效电平、继电器触点、失效模式。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示 `/dev/gpiochip0 does not exist on this box` | 执行 `gpioinfo`，填写它列出的控制器名。 |

### 部署目标 {#p2_rk3588 type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/p2_rk3588.yaml}

在 reComputer RK3588（6 TOPS NPU）上部署 RKNN FP16 人脸识别栈与 `access-node`。需主机已装 Docker，且系统 Python 3 已就绪 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，并可联网拉取固定版本容器镜像与 RK3588 `.rknn` 权重（离线设备见下方故障排查）。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。

![AI 主机继电器接线](gallery/wiring-host-relay.svg)

1. 在 RK3588 主机上执行 `gpioinfo`，选一条空闲 GPIO 线（默认 **GPIO 接口 = libgpiod**、**GPIO 控制器 = gpiochip0**）。
2. 将所选 GPIO 线 → 继电器 SIG，3.3 V → VCC，GND → GND；正式接继电器前先用 LED 加限流电阻测试。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。
4. 步骤 1 的**门口设备**保持选择 **AI 主机**，确保签发人脸库携带 `insightface:scrfd500m+mbf512@onnx-fp32`，再执行部署。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示 `librknnrt.so not found` 或 `rknnlite is not importable` | 在系统 `python3` 安装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2` 后重新部署。 |
| 提示 `download failed` 或 `sha256 mismatch` | 确认设备可访问 `sensecraft-statics.seeed.cc`，或将已校验的 RK3588 `.rknn` 文件预置到 `models/` / 设置 `model_base_url`。 |
| 离线 / 内网环境拉取镜像失败 | 预先加载 `devices/p2_rk3588.yaml` 中锁定的容器镜像，或通过 `face_rec_api_image` / `access_node_image` 指定内网镜像库。 |
| 提示 `model_tag mismatch` | 重新部署步骤 1 并将**门口设备**选为 **AI 主机**，使 `cloud_facedb` 签发 `insightface:scrfd500m+mbf512@onnx-fp32`。 |

### 部署目标 {#p2_rk3576 type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/p2_rk3576.yaml}

在 reComputer RK3576（6 TOPS NPU）上部署 RKNN FP16 人脸识别栈与 `access-node`。需主机已装 Docker，且系统 Python 3 已就绪 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2`，并可联网拉取固定版本容器镜像与 RK3576 `.rknn` 权重（离线设备见下方故障排查）。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。

![AI 主机继电器接线](gallery/wiring-host-relay.svg)

1. 在 RK3576 主机上执行 `gpioinfo`，选一条空闲 GPIO 线（默认 **GPIO 接口 = libgpiod**、**GPIO 控制器 = gpiochip0**）。
2. 将所选 GPIO 线 → 继电器 SIG，3.3 V → VCC，GND → GND；正式接继电器前先用 LED 加限流电阻测试。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。
4. 步骤 1 的**门口设备**保持选择 **AI 主机**，确保签发人脸库携带 `insightface:scrfd500m+mbf512@onnx-fp32`，再执行部署。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示 `librknnrt.so not found` 或 `rknnlite is not importable` | 在系统 `python3` 安装 Rockchip `rknpu2`（2.3.x）与 `rknn_toolkit_lite2` 后重新部署。 |
| 提示 `download failed` 或 `sha256 mismatch` | 确认设备可访问 `sensecraft-statics.seeed.cc`，或将已校验的 RK3576 `.rknn` 文件预置到 `models/` / 设置 `model_base_url`。 |
| 离线 / 内网环境拉取镜像失败 | 预先加载 `devices/p2_rk3576.yaml` 中锁定的容器镜像，或通过 `face_rec_api_image` / `access_node_image` 指定内网镜像库。 |
| 提示 `model_tag mismatch` | 重新部署步骤 1 并将**门口设备**选为 **AI 主机**，使 `cloud_facedb` 签发 `insightface:scrfd500m+mbf512@onnx-fp32`。 |

## 步骤 4: 部署门禁节点（MQTT 继电器模式） {#p3_mqtt_relay type=docker_deploy required=false config=devices/p3_mqtt_relay.yaml}

主机不在门边、或一台主机管多道门时用本步骤替代步骤 3，通过 MQTT 向独立继电器节点（XIAO ESP32-S3 或 reComputer R1000）发送开门指令。

> **当前版本不可用：** 门禁节点还不能向 MQTT 继电器发送开门指令，刷脸和远程开门都不会让继电器动作。请把继电器接在主机上，使用步骤 3。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 主机上装好 Docker 与 compose 插件。
- 主机能访问 MQTT broker（步骤 1 的服务器，1883 端口）。
- 继电器节点已运行并连上 broker，继电器 ID 在整个站点内唯一。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


![XIAO ESP32-S3 继电器接线](gallery/wiring-xiao-relay.svg)

1. XIAO ESP32-S3：继电器固件使用的 GPIO → 继电器 SIG，3V3 → VCC，GND → GND；接线前用万用表确认 GPIO。
2. reComputer R1000：继电器接到表单中 Modbus 点位 ID 对应的输出。
3. 继电器 COM、NO 接门禁控制器的开门输入（断电开门的电磁锁接 COM、NC）。
4. 在表单中设置继电器后端、继电器 ID、继电器触点、失效模式。

### 故障排查

| 现象 | 处理 |
|---|---|
| 提示 `Cannot reach the MQTT broker` | 检查主机能访问服务器 1883 端口。 |
| 提示 `No retained state from relay` | 继电器节点还没连上 broker，检查它的网络和继电器 ID。 |
| 开门被接受但继电器不响 | 订阅 `access/v1/relay/<id>/state`，查看 `result`（`duplicate`、`expired` 或 `rejected`）。 |
| 断电恢复后门自己开了 | 有程序以 retained 方式发布 `access/v1/relay/<id>/set`，关闭 retain。 |
| 脉宽被拒 | 使用 500–5000 ms。 |

### 部署目标 {#p3_mqtt_remote type=remote config=devices/p3_mqtt_relay.yaml default=true}

部署到远程 AI 主机，开门指令经 MQTT 发给继电器节点。

### 部署目标 {#p3_mqtt_local type=local config=devices/p3_mqtt_relay.yaml}

部署到这台电脑，开门指令经 MQTT 发给继电器节点。

## 步骤 5: 核对人脸库已到设备 {#p2_facedb_status type=web_dashboard required=true verify=true config=devices/network_face_database.yaml}

在管理界面「设备」页确认门口设备用上了刚发布的库版本。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 门口设备已上电并联网。
- 至少注册了一个人。

### 故障排查

| 现象 | 处理 |
|---|---|
| `desired_version` 落后于服务端 `current` | 等 30 s 后刷新页面。 |
| `active_version` 落后于 `desired_version` | 查看 `last_error`，多为匹配阈值与步骤 1 不一致，用相同的值重新部署设备步骤。 |
| `signature.verified` 为 `null` | 正常，验签失败会显示在 `last_error`。 |
| `clock.valid` 为 `false` | 没有 NTP 的设备上属正常。 |
| 有人出现在 `only_on_device` | 有人直接在设备上注册过，下一个版本会覆盖。 |
| 页面为空 | 还没有设备上报，检查门口设备是否在线。 |

## 步骤 6: 验证这道门 {#p2_verify type=manual required=true verify=true config=devices/remote_unlock.yaml}

测试这道门：注册的人能开，照片不能开，远程开门可用。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/#现场怎么部署)。


- 门禁控制器已接好，至少注册了一个人。
- 此人的一张打印照片。
- 步骤 1 的 admin token，在管理界面登录页输入。

### 部署完成

1. 已注册的人站到摄像头前：继电器响一次，管理界面出现放行事件。
2. 马上退开再上前：管理界面出现 `debounced`，继电器不再响。
3. 举起打印照片：管理界面出现 `liveness_failed`，继电器不响。
4. 在管理界面「设备」页点开门：继电器响一次，回执为 `executed`。
5. 删除一个人：30 s 内门不再为他打开，回滚到仍包含此人的版本会被拒绝。
6. 正式使用前：MQTT broker 改用 TLS 和按设备分配的账号，管理界面放到 HTTPS 后面。

### 故障排查

| 现象 | 处理 |
|---|---|
| 照片能开门 | 停用这道门，检查识别服务 `/health` 中活体为 `loaded`。 |
| 回执为 `executed` 但继电器不响 | 检查继电器接线和设备上配置的引脚。 |
| 一次靠近继电器响两次 | 调大设备上的去抖时间后重测。 |
| 审计校验失败 | 保留日志文件，检查是否有两个进程在写它。 |
| 容器反复重启 | 执行 `docker logs usa-access-node` 查看被拒的设置。 |

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/unmanned-store-face-access/)
