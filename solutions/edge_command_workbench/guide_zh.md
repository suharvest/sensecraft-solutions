## 套餐: RK3576 Kev RKLLM {#rk3576_rkllm_remote}

此套餐通过 SSH 在 RK3576 设备上部署 Kev RKLLM 本地命令路由服务（单次请求上限 2,048 tokens）。部署流程会自动下载并校验所需模型与运行时文件，无需手动准备离线目录。

## 步骤 1: 部署边缘命令路由（Kev） {#deploy_rk3576_rkllm type=docker_deploy required=true config=devices/rk3576_rkllm_remote.yaml}

在目标设备的 `18768` 端口部署基于 Kev RKLLM 后端的本地命令路由容器，模型权重、分词器与运行时库会在部署过程中自动下载并校验。

### 前置条件

- 已安装 Docker 且与当前电脑处于同一局域网、支持 SSH 登录的 RK3576 Linux 设备。
- 目标设备至少预留 3 GB 可用磁盘空间，用于首次下载模型与容器环境。
- 首次部署时目标设备需要联网下载模型与运行时文件。

### 部署目标 {#rk3576_rkllm type=remote device_name="RK3576" config=devices/rk3576_rkllm_remote.yaml default=true}

填写设备 IP 与 SSH 凭据。首次准备至少需要 3 GB 可用磁盘空间。可选的 `MODEL_SERVICES_JSON` 可将其他模型系列映射到已有 HTTP 服务；当前容器只在本地加载 Kev。`VOICE_SERVICE_URL` 仅连接已有兼容语音服务，不会安装 ASR。

### 部署完成

打开 `http://<设备 IP>:18768`，确认 `http://<设备 IP>:18768/api/health` 返回 `model_ready: true`、`backend: "rkllm"` 和 `model_id: "kev"`。

### 故障排查

| 现象 | 处理 |
|------|------|
| 模型没有就绪 | 等待首次模型下载与容器启动完成，确认目标目录包含 `model.rkllm`、`kev_head.npz`、`tokenizer/tokenizer.json` 和 `runtime/librkllmrt.so`，然后重新部署。 |
| 健康接口返回了其他 backend 或 model ID | 检查部署字段，确认本套餐使用 `DECISION_BACKEND=rkllm` 和 `MODEL_ID=kev`。 |

## 步骤 2: 打开边缘命令路由（Kev） {#verify_rk3576_rkllm type=web_dashboard required=true config=devices/dashboard_rk3576_rkllm.yaml}

待 `/api/health` 返回 `model_ready: true` 后，打开 `http://<设备 IP>:18768` 并提交带候选命令的请求。

### 部署完成

也可以直接通过 `curl` 验证命令路由接口：

```bash
curl -sS -X POST http://<设备 IP>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

### 故障排查

| 现象 | 处理 |
|------|------|
| 工作台页面打不开 | 先确认 `http://<设备 IP>:18768/api/health` 已就绪，再打开页面。 |
| 请求返回 HTTP 422 | 精简输入内容，使其保持在本套餐 2,048 tokens 的请求长度限制内。 |

## 套餐: RK3588 Kev RKLLM {#rk3588_rkllm_remote}

此套餐通过 SSH 在 RK3588 设备上部署 Kev RKLLM 本地命令路由服务（支持最长 8,192 tokens 上下文）。部署流程会自动下载并校验所需模型与运行时文件，无需手动准备离线目录。

## 步骤 1: 部署边缘命令路由（Kev） {#deploy_rk3588_rkllm type=docker_deploy required=true config=devices/rk3588_rkllm_remote.yaml}

在目标设备的 `18768` 端口部署基于 Kev RKLLM 后端的本地命令路由容器，模型权重、分词器与运行时库会在部署过程中自动下载并校验。

### 前置条件

- 已安装 Docker 且与当前电脑处于同一局域网、支持 SSH 登录的 RK3588 Linux 设备。
- 目标设备至少预留 3 GB 可用磁盘空间，用于首次下载模型与容器环境。
- 首次部署时目标设备需要联网下载模型与运行时文件。

### 故障排查

| 现象 | 处理 |
|------|------|
| 模型没有就绪 | 等待首次模型下载与容器启动完成，查看容器日志后重新检查 `/api/health`。 |
| 请求在推理前被拒绝 | 检查请求长度是否超出 8,192 tokens 上限以及 `MAX_OPTIONS` 配置。 |

### 部署目标 {#rk3588_rkllm type=remote device_name="RK3588" config=devices/rk3588_rkllm_remote.yaml default=true}

填写设备 IP 与 SSH 凭据。可通过部署字段按需配置可选远程模型配置（`MODEL_SERVICES_JSON`）和已有语音服务（`VOICE_SERVICE_URL`）。

### 部署完成

打开 `http://<设备 IP>:18768`，确认 `http://<设备 IP>:18768/api/health` 返回 `model_ready: true` 后再发送决策请求。

## 步骤 2: 打开边缘命令路由（Kev） {#verify_rk3588_rkllm type=web_dashboard required=true config=devices/dashboard_rk3588_rkllm.yaml}

待 `/api/health` 返回 `model_ready: true` 后，打开 `http://<设备 IP>:18768` 并提交带候选命令的请求。

### 部署完成

也可以直接通过 `curl` 验证命令路由接口：

```bash
curl -sS -X POST http://<设备 IP>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

如需接入可选语音输入，浏览器录音页面需使用 HTTPS 或 `localhost` 并授予麦克风权限；普通远端 HTTP 页面仅支持文字决策。`VOICE_SERVICE_URL` 仅连接已有兼容的 `/asr/stream` 语音服务，不会自动安装 ASR。

### 故障排查

| 现象 | 处理 |
|------|------|
| 服务启动后健康检查未就绪 | 检查目标设备磁盘空间与网络连通性，重新运行步骤 1 让系统重新校验模型和镜像文件。 |
| 语音请求失败 | 仅做文字决策时请留空 `VOICE_SERVICE_URL`；如需语音功能，请填写设备可访问的兼容 `/asr/stream` 服务地址。 |

## 套餐: 历史 RK3576 Laya/RKNN（0.1.0） {#rk3576_remote}

通过 SSH 将本地命令工作台部署到一台 RK3576 Linux 设备。本套餐只面向 RK3576，不包含 Jetson 或 RK3588。
## 步骤 1: 部署工作台 {#deploy type=docker_deploy required=true config=devices/rk3576_remote.yaml}

部署过程会准备应用容器、RKNN 模型和分词器，然后在目标设备的 18768 端口启动单容器 Web 工作台。目标设备需要已安装 Docker 和 RKNN 运行时库。

### 部署目标 {#rk3576 type=remote device_name="RK3576" config=devices/rk3576_remote.yaml default=true}

部署文件放在目标设备的 `/home/<username>/edge-command-workbench`。部署前请保留至少 4 GB 磁盘空间，安装 Docker 和 `/usr/lib/librknnrt.so`，并确认 RK3576 NPU 设备节点 `/dev/dri/card1` 与 `/dev/dri/renderD129` 可用。

填写目标设备 IP 或主机名、SSH 用户名和 SSH 密码。已有兼容本地语音服务的地址为可选项，不需要语音时留空，然后点击 **部署**。

### 接线

1. 给 RK3576 上电，并接入运行 SenseCraft Solution 的电脑所在网络。
2. 接好设备网络接口，部署期间保持物理连接稳定。

### 部署完成

打开 `http://<device-ip>:18768` 验证页面。页面由已部署的应用提供。浏览器在 localhost 或本地网络打开时可使用 HTTP；可选语音服务要使用浏览器麦克风时，需要 HTTPS 或 localhost。

#### 可选语音服务

只有目标设备已有兼容的本地语音服务时才填写 `VOICE_SERVICE_URL`；本方案不会自动安装语音服务。

### 故障排查

| 现象 | 处理 |
|------|------|
| 镜像归档或分词器校验失败 | 保持设备联网并重新执行步骤 1，重新下载并校验模型与镜像归档。 |
| 加载后找不到目标镜像标签 | 确认目标设备为 RK3576 arm64 架构，然后重新运行步骤 1 加载镜像归档。 |
| RKNN 库报错 | 检查目标设备的 `/usr/lib/librknnrt.so` 是否存在且可被 Docker 读取。 |
| 18768 端口被占用 | 停止目标设备上占用 18768 端口的服务后重试。 |
| 工作台无法打开 | 检查目标设备 IP，并确认 `docker compose ps` 显示工作台容器为 healthy。 |

## 步骤 2: 打开工作台 {#verify type=web_dashboard required=true config=devices/dashboard.yaml}

打开已部署的 Web 工作台并提交带候选命令的请求。页面能加载且返回 JSON 决策响应时，表示容器、模型、分词器和 RKNN 后端可访问。

### 部署完成

#### HTTP 检查

打开 `http://<device-ip>:18768/api/health` 确认服务健康，或直接通过 `curl` 测试 `POST /api/decide`：

```bash
curl -sS -X POST http://<设备 IP>:18768/api/decide \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Choose the best machine command.","input_text":"Read current conveyor status.","options":[{"id":"status","label":"Read status"},{"id":"stop","label":"Stop"}]}'
```

### 故障排查

| 现象 | 处理 |
|------|------|
| 健康检查尚未就绪 | 等待模型加载，然后查看 `docker logs edge-command-workbench`。 |
| 语音按钮不可用 | 保持语音关闭，或填写已有兼容的 `VOICE_SERVICE_URL`；本套餐不会安装 ASR。 |
