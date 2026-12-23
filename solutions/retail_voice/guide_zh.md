## 套餐: 设备转写并上传 {#local_transcribe}

设备将语音转成文字，再上传到零售语音后台统一查看。

## 步骤 1: 部署零售语音后台 {#deploy_backend_local type=docker_deploy required=true config=devices/cloud_stack.yaml}

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/retail-voice/#现场怎么部署)。

填写后台设备的地址和登录信息，点击部署。完成后，记下后台地址和接入密钥，下一步会用到。

### 前置条件

- 已安装 Docker、支持 SSH 登录（远程部署时）且至少预留 20 GB 可用磁盘空间的 Linux 主机（用于 MySQL、MinIO 与容器镜像）。
- 同局域网内一台采集设备（reComputer RK3576 / RK3588 / J30 / J40 / R2000 或 reRouter CM4）及 reSpeaker XVF3800 USB 麦克风阵列。
- 首次部署需联网拉取容器镜像与语音模型。

### 故障排查

> 💡 **参数与深度排障：** 音频敏感词过滤、转写吞吐与本地数据销毁机制，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/retail-voice/#性能与实测数据)。

| 问题 | 解决 |
|------|------|
| 连不上后台设备 | 检查设备地址、SSH 登录信息，以及本机能否访问这台设备 |
| 部署卡在等待服务健康检查 | 登录设备执行 `docker compose logs voice-service`；MySQL 或 MinIO 可能还在启动 |
| 部署完成后后台打不开 | 确认 `voice-web` 容器在运行，且 3000 端口可以访问 |

### 部署目标 {#backend_remote type=remote config=devices/cloud_stack.yaml default=true}

部署到采集设备可以访问的一台 Linux 服务器。

### 部署目标 {#backend_local type=local config=devices/cloud_stack.yaml}

部署到这台电脑。采集设备必须能访问这台电脑的 IP。

## 步骤 2: 连接采集设备 {#deploy_local type=docker_deploy required=true config=devices/local_rk3576.yaml}

选好设备型号，接上麦克风。填写设备登录信息、后台地址和接入密钥，然后点击部署。

### 故障排查

| 问题 | 解决 |
|------|------|
| 连不上采集设备 | 检查设备 IP 和 SSH 登录信息 |
| 部署时检测不到麦克风 | 把 reSpeaker 麦克风阵列换到 USB-A 主口上，重新部署 |
| 转写结果到不了后台 | 检查后台地址和接入密钥是否与步骤 1 下发的一致 |

### 部署目标 {#local_rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/local_rk3576.yaml default=true}

通过 SSH 部署到 reComputer RK3576。

### 部署目标 {#local_rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/local_rk3576.yaml}

部署到当前这台 reComputer RK3576。

### 部署目标 {#local_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/local_rk3588.yaml}

通过 SSH 部署到 reComputer RK3588。

### 部署目标 {#local_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/local_rk3588.yaml}

部署到当前这台 reComputer RK3588。

### 部署目标 {#local_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/local_j30.yaml}

通过 SSH 部署到 reComputer J30。

### 部署目标 {#local_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/local_j30.yaml}

部署到当前这台 reComputer J30。

### 部署目标 {#local_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/local_j40.yaml}

通过 SSH 部署到 reComputer J40。

### 部署目标 {#local_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/local_j40.yaml}

部署到当前这台 reComputer J40。

### 部署目标 {#local_r2000_remote type=remote device=recomputer_r20_industrial device_name="reComputer Industrial R20（CPU）" config=devices/local_r2000.yaml}

适用于不带 Hailo-8 的 reComputer Industrial R20（若配备 Hailo-8，请选择下方的 Hailo-8 目标）。

### 部署目标 {#local_r2000_local type=local device=recomputer_r20_industrial device_name="reComputer Industrial R20（CPU）" config=devices/local_r2000.yaml}

部署到当前这台 reComputer Industrial R20（CPU；若配备 Hailo-8，请选择下方的 Hailo-8 目标）。

### 部署目标 {#local_r2000_hailo_remote type=remote device=recomputer_r21_industrial_ai device_name="reComputer R2000 系列（Hailo-8）" config=devices/local_r2000_hailo.yaml}

适用于配备 Hailo-8 的 reComputer R2000 系列（R20 / R21）。

### 部署目标 {#local_r2000_hailo_local type=local device=recomputer_r21_industrial_ai device_name="reComputer R2000 系列（Hailo-8）" config=devices/local_r2000_hailo.yaml}

部署到当前这台配备 Hailo-8 的 reComputer R2000 系列（R20 / R21）。

### 部署目标 {#local_cm4_remote type=remote device=rerouter_cm4 device_name="reRouter CM4" config=devices/local_rerouter.yaml}

通过 SSH 部署到 reRouter CM4。

### 部署目标 {#local_cm4_local type=local device=rerouter_cm4 device_name="reRouter CM4" config=devices/local_rerouter.yaml}

部署到当前这台 reRouter CM4。

## 步骤 3: 检查录音结果 {#verify_local type=manual verify=true required=true config=devices/verify_asr.yaml}

对着麦克风说一句话，再打开零售语音后台。能看到这条录音和对应文字，就完成了。

[详细说明与问题排查](https://wiki.seeedstudio.com/cn/solutions/retail-voice/)

### 故障排查

| 问题 | 解决 |
|------|------|
| 后台看不到这条录音 | 确认采集设备已开机、麦克风已接好，再录一次 |
| 录音出现了但没有文字 | 检查采集设备上的 `speech` 服务容器是否在运行 |

## 套餐: Clip＋手机，后台转写 {#cloud_stack}

Clip 负责录音，手机上传音频，零售语音后台自动转成文字。

## 步骤 1: 部署零售语音平台 {#deploy_server_platform type=docker_deploy required=true config=devices/cloud_rk3576.yaml}

选择要部署的设备，填写地址和登录信息，点击部署。后台和转写服务会一起安装。

### 前置条件

- 已安装 Docker、支持 SSH 登录（远程部署时）且至少预留 20 GB 可用磁盘空间的受支持 Linux 主机（reComputer RK3576 / RK3588 / J30 / J40 / R2000），用于 MySQL、MinIO、模型与容器镜像。
- 与后台主机处于同一网络的 reSpeaker Clip + SenseCraft Voice App（或兼容的手机 App）。
- 首次部署需联网拉取容器镜像与语音模型。

### 故障排查

| 问题 | 解决 |
|------|------|
| 连不上设备 | 检查设备地址、SSH 登录信息，以及本机能否访问这台设备 |
| 部署卡在等待服务健康检查 | 登录设备执行 `docker compose logs voice-service`；MySQL 或 MinIO 可能还在启动 |
| 之后手机 App 连不上转写接口 | 确认 `capture-gateway` 容器在运行，且 18621 端口可以访问 |

### 部署目标 {#stack_rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/cloud_rk3588.yaml}

通过 SSH 部署到 reComputer RK3588。

### 部署目标 {#stack_rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/cloud_rk3588.yaml}

部署到当前这台 reComputer RK3588。

### 部署目标 {#stack_rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/cloud_rk3576.yaml default=true}

通过 SSH 部署到 reComputer RK3576。

### 部署目标 {#stack_rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/cloud_rk3576.yaml}

部署到当前这台 reComputer RK3576。

### 部署目标 {#stack_j30_remote type=remote device=recomputer_j30 device_name="reComputer J30" config=devices/cloud_j30.yaml}

通过 SSH 部署到 reComputer J30。

### 部署目标 {#stack_j30_local type=local device=recomputer_j30 device_name="reComputer J30" config=devices/cloud_j30.yaml}

部署到当前这台 reComputer J30。

### 部署目标 {#stack_j40_remote type=remote device=recomputer_j40 device_name="reComputer J40" config=devices/cloud_j40.yaml}

通过 SSH 部署到 reComputer J40。

### 部署目标 {#stack_j40_local type=local device=recomputer_j40 device_name="reComputer J40" config=devices/cloud_j40.yaml}

部署到当前这台 reComputer J40。

### 部署目标 {#stack_r2000_remote type=remote device=recomputer_r21_industrial_ai device_name="reComputer R2000 系列（Hailo-8）" config=devices/cloud_r2000.yaml}

适用于配备 Hailo-8 的 reComputer R2000 系列（R20 / R21）。

### 部署目标 {#stack_r2000_local type=local device=recomputer_r21_industrial_ai device_name="reComputer R2000 系列（Hailo-8）" config=devices/cloud_r2000.yaml}

部署到当前这台配备 Hailo-8 的 reComputer R2000 系列（R20 / R21）。

### 部署目标 {#stack_r2000_cpu_remote type=remote device=recomputer_r20_industrial device_name="reComputer Industrial R20（CPU）" config=devices/cloud_r2000_cpu.yaml}

适用于不带 Hailo-8 的 reComputer Industrial R20（若配备 Hailo-8，请选择上方的 Hailo-8 目标）。

### 部署目标 {#stack_r2000_cpu_local type=local device=recomputer_r20_industrial device_name="reComputer Industrial R20（CPU）" config=devices/cloud_r2000_cpu.yaml}

部署到当前这台 reComputer Industrial R20（CPU；若配备 Hailo-8，请选择上方的 Hailo-8 目标）。

## 步骤 2: 连接手机 App {#asr_endpoint type=manual required=true config=devices/asr_endpoint.yaml}

1. 将 Clip 与 SenseCraft Voice App 配对。
2. 打开 **AI CONFIG**，选择 `local_whisper`。
3. Base URL 填 `http://<部署设备 IP>:18621`；接入密钥填写平台管理员提供的密钥。
4. 点击“测试连接”，成功后保存。

[查看 Clip 配对和 App 设置说明](https://wiki.seeedstudio.com/respeaker_clip/)

### 故障排查

| 问题 | 解决 |
|------|------|
| 测试连接失败 | 检查 Base URL 是否为 `http://<部署设备 IP>:18621`，手机能否访问该地址，以及 18621 端口是否被拦截 |
| 接入密钥被拒绝 | 按平台管理员提供的密钥原样重新填写 |
| Clip 配对不上 | 按上面链接里的 Clip 配对说明操作 |

## 步骤 3: 打开零售语音后台 {#admin_web type=web_dashboard required=false config=devices/admin_web.yaml}

打开后台并登录。之后可在这里查看和管理录音。

### 故障排查

| 问题 | 解决 |
|------|------|
| 页面打不开 | 确认平台部署已成功完成，`voice-web` 容器在运行且端口可以访问 |
| 登录不上 | 核对平台部署时得到的后台地址和登录信息 |

## 步骤 4: 试录一段语音 {#verify_stack type=manual required=true verify=true config=devices/verify_stack.yaml}

用 Clip 录一小段语音并在手机中上传。确认后台出现录音和对应文字。

### 故障排查

| 问题 | 解决 |
|------|------|
| 上传后后台看不到录音 | 确认步骤 2 的“测试连接”已成功，且 App 配置已保存 |
| 录音出现了但没有文字 | 检查服务器上的 `speech` 服务容器是否在运行 |

[详细说明与问题排查](https://wiki.seeedstudio.com/cn/solutions/retail-voice/)

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/retail-voice/)
