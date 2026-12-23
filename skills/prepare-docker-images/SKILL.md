---
name: prepare-docker-images
description: Prepare Docker images and compose files for solution deployment. Use when building container images, writing docker-compose.yml, configuring health checks, or setting up multi-container services.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
---

# Prepare Docker Images

Guide for preparing Docker images and deployment configuration.

## Required Deliverables

| Deliverable | Description | Location |
|-------------|-------------|----------|
| Docker images | Push to Docker Hub or private registry | Remote |
| docker-compose.yml | Service orchestration | `solutions/[id]/assets/docker/` |
| Device config | Deployment parameters | `solutions/[id]/devices/` |

## Directory Structure

```
solutions/[solution_id]/
├── solution.yaml              # Solution configuration
├── guide.md                   # English deployment guide (defines steps)
├── guide_zh.md                # Chinese deployment guide
├── gallery/                   # Images
│   └── architecture.png
├── assets/
│   └── docker/
│       └── docker-compose.yml
└── devices/
    └── [device_id].yaml       # Device config
```

## Image Naming Convention

```
[org]/[project]-[service]:version

Examples:
seeedstudio/warehouse-backend:stable
seeedstudio/warehouse-frontend:stable
seeedstudio/mcp-bridge:v1.0.0
```

Publish under official organization registries (`seeedstudio/...` or official Seeed registries) — never reference personal Docker Hub or GitHub accounts in published solutions.

Use `:stable` only after that tag has been published and verified. Use
`:candidate` for pre-promotion testing and keep a distinct versioned tag
pointing to the same image.

## Solution-set release channels

For Seeed solution-set images, authors maintain a production `stable` channel
and an explicitly separate `candidate` channel. End users do not choose image
tags. A solution may reference a stable tag only after that tag points to an
image that has been published and verified for the target platform.

- Backend and Web use their repository's `:stable` tag.
- Hardware-specific ASR images use separate tags such as
  `seeed-local-voice:jetson-stable`, `:rk-stable`, `:rpi-stable`, and
  `:rpi-hailo-stable`; never share one ASR tag across incompatible hardware.
- A candidate keeps a distinct versioned tag and never changes `stable` until
  it has passed the required validation. Promotion retags the same image and
  does not rebuild it. Keep the versioned tag and digest as rollback records.
- Existing versioned or legacy image references are valid fallbacks. Do not
  rewrite them to a stable tag until the stable tag exists in the registry.
- If a stable manifest is missing, or registry authentication/network access
  fails, deployment must report failure and preserve the running service. It
  must not silently use a cached image, `candidate`, or `latest` tag.
- An image-only promotion does not require a solution schema/content update;
  a configuration or data-schema contract change does.

## docker-compose.yml Template

```yaml
version: "3.8"

services:
  backend:
    image: seeedstudio/warehouse-backend:latest
    container_name: warehouse-backend
    restart: unless-stopped
    ports:
      - "2124:2124"
    volumes:
      - warehouse_data:/data
    environment:
      - DB_PATH=/data
      - LOG_LEVEL=INFO
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:2124/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

  frontend:
    image: seeedstudio/warehouse-frontend:latest
    container_name: warehouse-frontend
    restart: unless-stopped
    ports:
      - "2125:80"
    depends_on:
      backend:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:80/"]
      interval: 30s
      timeout: 10s
      retries: 3

volumes:
  warehouse_data:
    driver: local
```

## Device Configuration Template

Create `devices/[device_id].yaml`:

```yaml
version: "1.0"
id: recomputer
name: Local Docker Deployment
name_i18n:
  zh: 本地 Docker 部署
type: docker_local

detection:
  method: local
  requirements:
    - docker_installed
    - docker_running
    - docker_compose_installed

docker:
  compose_file: assets/docker/docker-compose.yml

  environment:
    DB_PATH: /opt/warehouse/data
    LOG_LEVEL: INFO

  options:
    project_name: my_project
    remove_orphans: true
    build: false

  services:
    - name: backend
      port: 2124
      health_check_endpoint: /api/health
      required: true
    - name: frontend
      port: 2125
      health_check_endpoint: /
      required: true

  images:
    - name: seeedstudio/warehouse-backend:latest
      required: true
    - name: seeedstudio/warehouse-frontend:latest
      required: true

pre_checks:
  - type: docker_version
    min_version: "20.0"
  - type: port_available
    ports: [2124, 2125]
  - type: disk_space
    min_gb: 2

steps:
  - id: pull_images
    name: Pull Docker Images
    name_i18n:
      zh: 拉取 Docker 镜像
  - id: create_volumes
    name: Create Data Volumes
    name_i18n:
      zh: 创建数据卷
  - id: start_services
    name: Start Services
    name_i18n:
      zh: 启动服务
  - id: health_check
    name: Health Check
    name_i18n:
      zh: 健康检查

post_deployment:
  open_browser: true
  url: "http://localhost:2125"
```

## Build and Push Images

### Backend (Python/FastAPI)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 2124
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "2124"]
```

```bash
docker build -t seeedstudio/warehouse-backend:latest ./backend
docker push seeedstudio/warehouse-backend:latest
```

### Frontend (Nginx)

```dockerfile
FROM node:18-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
```

```bash
docker build -t seeedstudio/warehouse-frontend:latest ./frontend
docker push seeedstudio/warehouse-frontend:latest
```

### Multi-arch Build (amd64 + arm64)

```bash
docker buildx create --name mybuilder --use
docker buildx build --platform linux/amd64,linux/arm64 \
  -t seeedstudio/warehouse-backend:latest --push ./backend
```

## Health Check Endpoint

Backend must provide health endpoint:

```python
@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}
```

## Update guide.md

Add deployment step in `guide.md` (follow `docs/guide-heading-keywords.md` and `skills/author-solution/references/preset-mode-target-guide.md`):

- Omit `: Name` on `### Target` (never write bare direction words like `Local` / `Remote`); the UI derives labels from `type=` + `device_name=`.
- Every new `docker_deploy` step must expose both `type=local` and `type=remote` targets.
- When ≥2 targets share one method (e.g., multiple remote boards), give every target a unique `device=<device_ref>` matching `intro.device_catalog`.
- Never use `### Wiring` on a pure Docker/software step (use `### Prerequisites`), and never put `localhost:` in a remote target.
- Keep compose filenames starting with `docker-compose` or `compose` (`scripts/check_compose_naming.py`) so restricted-network mirror rewriting activates.

```markdown
## Step 1: Deploy Backend Services {#backend type=docker_deploy required=true config=devices/recomputer.yaml}

Start the backend and web containers on this computer or a remote edge device.

### Prerequisites

- Docker and Docker Compose installed, ports `2124` and `2125` free, and at least 2 GB free disk.

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Port 2124 busy | Stop other services using port `2124` |
| Docker not found | Start Docker Desktop (local) or verify the Docker service on the target device (remote) |
| SSH connection failed | Check IP address, SSH service status, and credentials |

### Target {#backend_local type=local config=devices/recomputer.yaml default=true}

Deploy directly on this machine.

### Target {#backend_remote type=remote device=recomputer_r11 device_name="reComputer R1100" config=devices/warehouse_remote.yaml}

Deploy over SSH to a remote reComputer R1100.
```

> **Note**: Device step configuration is defined in `guide.md` / `guide_zh.md` using Markdown format. The `config=` attribute points to the device YAML configuration. For multi-service config edits in guides, always include the remote directory context (`cd /opt/<project>`) and apply changes with `docker compose up -d <service>` (not `restart`).

## 镜像源自动加速 (Mirror Resolver)

写 compose 时**不要硬编码 mirror 前缀**。这一层由部署时的 mirror_resolver 自动处理。

- ✅ 推荐：`image: influxdb:2.7`、`image: grafana/grafana:latest`、`image: nvcr.io/nvidia/l4t-base:r36.2.0`
- ❌ 错误：`image: docker.m.daocloud.io/influxdb:2.7`（重复前缀会破坏海外设备部署）
- ❌ 错误：`image: ghcr.io/seeed/foo` 这种公共 GHCR 镜像目前**不被 daocloud 镜像**，部署到 CN 设备可能拉不下来；自建产物建议推 Docker Hub

**私有 registry 识别规则**（自动跳过重写）：image 名含 `/`，且第一段（registry host 段）含 `.` 或 `:`。

| Image | 是否被识别为私有 | 部署行为 |
|-------|----------------|---------|
| `nginx:latest` | ❌ 公共 | 加 `docker.m.daocloud.io/` 前缀 |
| `seeedstudio/foo:1` | ❌ 公共 | 加 `docker.m.daocloud.io/` 前缀 |
| `nvcr.io/nvidia/l4t-base:r36.2.0` | ✅ 私有（含 `.`） | 直接拉取 |
| `192.168.1.1:5000/internal:v1` | ✅ 私有（含 `:`） | 直接拉取 |
| `my-registry/x` | ❌ 误判为公共 | 加 mirror 前缀（会失败） |

**坑**：私有 registry 必须用 FQDN 或带端口（含 `.` 或 `:`），裸主机名（如 `my-registry/foo`）会被错误地当作 Docker Hub 用户名加 mirror 前缀。

## Local Test

```bash
cd solutions/[id]/assets/docker
docker compose up -d
docker compose ps
curl http://localhost:2124/api/health
```
