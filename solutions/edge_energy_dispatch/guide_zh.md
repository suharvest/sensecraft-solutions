## 套餐: 标准部署（先观察模式） {#default}

以**先观察模式**（`control_mode: observe`、`enable_write: false`）部署负荷预测与 24 小时储能调度服务。在只读状态页核对气象接入、分时电价映射与推荐充放电计划无误后，再按需开启可选的逆变器闭环写入。

- **设备：** reComputer Industrial RK3576 系列（或 reComputer RK3576 / R1100 / R12 系列，或任意 ARM64/x86-64 Docker 主机）；SenseCAP S2120 八合一 LoRaWAN 气象传感器；如走本地 LoRaWAN 组网，需配合 SenseCAP M2 网关或 reComputer R12 系列一体机。
- **软件：** Docker Engine 20.10 及以上，至少 1 GB 可用磁盘空间，宿主机 `8290` 端口空闲。
- **安全：** 默认部署不向逆变器下发任何写入指令。`assets/docker/config/battery.yaml` 是唯一的控制开关权威来源：开启 `auto` 自动模式须显式配置 `control.control_mode: auto`、`control.enable_write: true`，并在 `actuator.driver` 中填写有效的执行器参数（`modbus` 或 `home_assistant`）。`v0.2.0` 在 `auto` 模式写入前强制采集实时 SoC（Modbus TCP `soc_register` 或 Home Assistant `soc_entity_id`），当遥测缺失、越界或超过 `soc_max_age_sec` 时自动阻写（递增 `stale_soc_blocks` 与 `write_failures`），默认超限拒绝写入（可选启用 `clamp_out_of_range` 功率钳位），并执行写后读回校验。接管生产储能系统前仍须核验逆变器侧安全限值与实时 SoC 映射。

## 步骤 1: 配置气象接入、分时电价与电池参数 {#configure type=manual required=false}

启动容器前，先选定气象接入模式（`baseline`、`openstream_mqtt` 或 `local_lorawan_mqtt`）、配置场站经纬度（`NODE_LAT` / `NODE_LON`），并按现场核对 `assets/docker/config/tariff.yaml` 与 `assets/docker/config/battery.yaml`（试运行阶段保持 `control_mode: observe`）。

### 前置条件

1. **选择气象接入模式**（`v0.2.0` 启动时按 `INGEST_MODE` 强校验必填凭据）：
   - **基线服务模式（`baseline`，默认）**：零凭据启动，无需 SenseCAP 凭据与 S2120 传感器；容器默认启动 `serve` 展示内置基线预测与只读状态页（离线 CSV 回测与本地残差校准需通过 `planetai-energy` 离线 CLI 单独执行）。
   - **SenseCAP 云端 OpenStream MQTT（`openstream_mqtt`）**：在 SenseCAP 控制台获取 `OrgID`、`API Key` 与 S2120 的 16 位 `DeviceEUI`，并核对 SenseCAP 控制台显示的实际 Broker 端点（如 `openstream.api.sensecap.seeed.cc`）；缺失 `SENSECAP_DEVICE_EUI`、`SENSECAP_MQTT_HOST`、`SENSECAP_ORG_ID` 或 `SENSECAP_API_KEY` 时启动阶段 fail-closed 拒启。
   - **本地 LoRaWAN MQTT（`local_lorawan_mqtt`）**：将 S2120 入网至 SenseCAP M2（可选内置 ChirpStack）或 reComputer R12 系列自部署 LoRaWAN 网络服务器（ChirpStack v4 或 The Things Stack），记录本地 MQTT Broker IP/主机名与 S2120 的 `DeviceEUI`（缺失 `SENSECAP_DEVICE_EUI` 或 `SENSECAP_MQTT_HOST` 时启动阶段 fail-closed 拒启）。
2. **填写场站经纬度（`NODE_LAT` / `NODE_LON`）**：填入现场十进制度经纬度，用于拉取 Open-Meteo 未来 24–48 小时天气预报（需出站 HTTPS 访问 `api.open-meteo.com`）；断网或内网隔离时，预测自动回退到本地传感器/历史基线特征，不阻塞调度。
3. **编辑 `assets/docker/config/tariff.yaml`**：
   - 按当地电网分时电价修改 `tou_schedule` 各时段（`off_peak` 谷段、`mid_peak` 平段、`on_peak` 峰段）与 `price_per_kwh`。
   - 按需调整 `export_price_ratio`（上网电价比例，默认 `0.40`）与 `demand_charge_per_kw`（需量电费，纯峰谷套利设为 `0.0`，大于 `0` 时自动启用需量削峰约束）。
4. **编辑 `assets/docker/config/battery.yaml`**：
   - 填写储能物理参数：`battery.capacity_kwh`、`max_charge_kw`、`max_discharge_kw`、`soc_min` / `soc_max`（默认 `0.10`–`0.90`）、`charge_eff` / `discharge_eff` 与 `cycle_degradation_cost_per_kwh`。
   - 试运行阶段保持 `control.control_mode: observe`、`control.enable_write: false` 与 `actuator.driver: none`。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| `openstream_mqtt` / `local_lorawan_mqtt` 模式下容器拒启 | 核对当前 `INGEST_MODE` 所需必填环境变量（`SENSECAP_DEVICE_EUI`、`SENSECAP_MQTT_HOST`，云端模式还需 `SENSECAP_ORG_ID` / `SENSECAP_API_KEY`），或先切换回 `baseline` 零凭据试运行。 |
| 电价或电池配置文件加载报错 | 检查 `assets/docker/config/tariff.yaml` 与 `assets/docker/config/battery.yaml` 的 YAML 缩进和数值字段格式。 |

## 步骤 2: 部署边缘储能调度服务 {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

拉起边缘储能调度服务（v0.2.0）容器并校验 `/readyz` 就绪探针。

### 前置条件

- 目标主机已运行 Docker Engine 20.10+ 且 `8290` 端口未被占用。
- 若使用 `openstream_mqtt` 或在线 Open-Meteo 天气预报，主机需具备访问 `openstream.api.sensecap.seeed.cc`（`1883`/`8883` 端口）及 `api.open-meteo.com`（`443` 端口）的出站网络。
- 若为断网或内网隔离现场，请确认局域网内本地 LoRaWAN MQTT Broker 可达；无法访问 Open-Meteo 时将自动降级为本地/基线特征运行。

### 部署目标 {#local type=local config=devices/deploy.yaml default=true}

部署到当前运行 SenseCraft Solution 的本机 Docker 环境，适合本地演示或本机直连场站局域网的场景。

### 接线

1. 将本机接入本地 MQTT Broker（如使用 `local_lorawan_mqtt`）及储能逆变器/电表所在局域网。
2. 确认宿主机 `8290` 端口空闲。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| `8290` 端口被占用 | 建议优先停止冲突服务释放 `8290` 端口。若需在 `assets/docker/docker-compose.yml` 中修改宿主机映射端口（如 `8291:8290`），须同步修改 `solution.yaml`（`output_interfaces[].port`、`deployment.post_deployment.autostart.url`）与 `devices/deploy.yaml`（`pre_checks.ports`、`services[].port`、`post_deployment.url`、`remote_overrides.post_deployment.url`），并使用新端口访问 `/readyz`、`/metrics` 与状态页（容器内部 `8290` 端口保持不变）。 |
| `/readyz` 健康检查失败 | 运行 `docker logs edge_energy_dispatch` 检查 `tariff.yaml` / `battery.yaml` 语法及 `./data`、`./log` 权限。 |
| `/var/lib/planetai` 权限错误 | 确认 `volume-init` 已成功退出（`docker ps -a`），且 `./data`、`./log` 属主为 `10001:10001`。 |

### 部署目标 {#remote type=remote config=devices/deploy.yaml}

通过 SSH 部署到现场的 reComputer Industrial RK3576 系列、reComputer RK3576 系列、reComputer R1100 系列或 reComputer R12 系列边缘主机。

### 接线

1. 将边缘主机的以太网口接入现场局域网，记录主机 IP 与 SSH 凭据。
2. 将边缘主机接入现场局域网。注意容器默认未映射 `/dev/tty*` 串口设备，服务通过 **Modbus TCP**（串口 RS-485 电表/逆变器需经宿主机或局域网内的 **Modbus RTU-to-TCP 网关**接入）或 Home Assistant API 通信。`reComputer Industrial RK3576` 系列（2-pin 电源端子接入 9–36V DC）与 `reComputer R1100` 系列均需按现场条件自备/选配适配电源。
3. 若需从运维电脑远程打开状态页，请放行边缘主机防火墙的 TCP `8290` 端口。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| SSH 连接失败 | 核对边缘主机 IP、SSH 端口（`22`）、用户名（`recomputer`）与登录凭据。 |
| 目标主机未安装 Docker | 先在边缘主机安装 Docker Engine 20.10+ 后重试。 |
| 镜像拉取超时 | 检查到 `sensecraft-missionpack.seeed.cn` 的网络连通性，或提前离线导入镜像包。 |

## 步骤 3: 观察模式验收与开启可选自动写入 {#verify type=manual required=false verify=true}

在状态页（`http://<host>:8290/`、`/readyz`、`/metrics`）核验先观察模式运行状态，并按需在隔离测试环境中演练带安全拦截的自动写入与手动回退。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| `auto` 模式下 `stale_soc_blocks` 或 `write_failures` 递增 | 核查实时 SoC 遥测（`soc_register` 或 `soc_entity_id`）是否可达、在量程内且更新时间未超过 `soc_max_age_sec`；无法确认实时更新时请回退到 `observe` 模式。 |
| 写后读回校验不匹配告警 | 立即在逆变器/PCS 侧核实并按现场流程解除设定点，核对 `scale_factor`、`signed` 与 `readback_tolerance_kw` 后再重试。 |

### 部署完成

#### 1. 先观察模式验收

1. 检查就绪状态与运行指标：

```bash
EDGE_HOST="127.0.0.1"  # 替换为边缘主机 IP 或主机名
curl -fsS "http://$EDGE_HOST:8290/readyz"
curl -fsS "http://$EDGE_HOST:8290/metrics"
```

确认返回中 `control_mode` 为 `"observe"`、`enable_write` 为 `false`、`write_attempts` 为 `0`、`write_successes` 为 `0`、`write_failures` 为 `0`，且 `last_cycle_status` 为 `"ok"`。

2. **基线容器服务验收（`ingest_mode=baseline`，默认）**：无需任何 SenseCAP 凭据，在浏览器打开 `http://<host>:8290/`，核对模式徽标（`OBSERVE (Read-Only Advisory)`）、`Last cycle` 时间戳与 `last_cycle_status`、`Recommended Power`（推荐功率）、`Current SoC`（当前 SoC）、`Inference + MPC` 耗时、`Writes / Failures` 计数以及 `24h Forecast & Dispatch Plan` 表格（`Horizon`、`P10 (kWh)`、`P50 (kWh)`、`P90 (kWh)`、`Battery (kW)`），对照当地峰谷电价与现场电表数据核验推荐调度计划（该容器服务默认运行 `serve` 展示内置基线预测与状态页；离线 CSV 回测及历史电表 CSV 的批量 Ridge 残差校准需通过 `planetai-energy` 离线 CLI 单独执行）。
3. **实时 S2120 气象接入验收（`openstream_mqtt` / `local_lorawan_mqtt`）**：除完成上述基线核验外，通过容器日志（`docker logs edge_energy_dispatch`）确认 SenseCAP OpenStream 或本地 LoRaWAN MQTT Broker 连通性与 S2120 `DeviceEUI`（及 `NODE_LAT` / `NODE_LON` Open-Meteo 天气预报拉取）正常，并在状态页确认预测输入已更新。

#### 2. 可选：开启带安全拦截的自动写入

**演练边界与安全前提：** 在接管生产储能系统前，请先在隔离或受控试运行窗口核验实时 SoC 遥测映射（`soc_register` / `soc_scale` 或 `soc_entity_id`）、`soc_max_age_sec` 过期停写保护与逆变器侧安全限值。注意：`soc_max_age_sec` 校验的是**主机侧最近一次有效读取时间**；单一 Modbus 数值寄存器不含设备端时间戳或递增序号，若网关持续返回冻结缓存值，主机轮询本身无法识别上游冻结——开启 `auto` 前须现场确认 SoC 随充放电实时更新，无法确认时请保持 `observe`。

1. 在目标边缘主机上，先通过 `docker compose -p edge_energy_dispatch ps` 与 `docker inspect` 核实正在运行容器（`edge_energy_dispatch`）的实际 `com.docker.compose.project.working_dir` 路径，再进入该实际部署目录（远程部署时引擎会将 `assets/docker/` 上传到 `<remote_path>/<device_id>/`，例如 `/home/<username>/edge_energy_dispatch/deploy/`，其下直接是 `docker-compose.yml` 与 `config/battery.yaml`；`assets/docker/` 仅是本地源码开发目录）：

```bash
docker compose -p edge_energy_dispatch ps
DEPLOY_DIR=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' edge_energy_dispatch)
cd "$DEPLOY_DIR"
```

2. **切换前 Observe 模式环境一致性预检**：在仍处于 `observe` 模式时，先在 `"$DEPLOY_DIR"` 下使用相同 `.env` 与 `-p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate` 重建容器，脱敏核对容器实际生效的环境变量（如 `INGEST_MODE`、时区 `TZ`、坐标 `NODE_LAT`/`NODE_LON` 等）是否与原运行实例完全一致；若有任何不符，**禁止切换至 `auto`**。
3. 在 `"$DEPLOY_DIR"` 下修改 `config/battery.yaml`（控制模式唯一权威配置；保留原有 `.env`，仅在需要变更主机或 MQTT 环境变量时同步修改 `.env`）：
   - 将 `control.control_mode` 设为 `auto`，`control.enable_write` 设为 `true`。
   - 设置 `control.readback_tolerance_kw`（如 `0.05`）与 `control.soc_max_age_sec`（如 `300`），保持 `control.clamp_out_of_range: false`（默认超限拒绝写入，仅在明确需要功率钳位时设为 `true`）。
   - 将 `actuator.driver` 设为 `modbus`（填写 `host`、`port`、`unit_id`、`setpoint_register`、`readback_register`、`soc_register`、`soc_scale`、`scale_factor`、`signed`，走 Modbus TCP 或 RTU-to-TCP 网关）或 `home_assistant`（填写 `base_url`、`token`、`entity_id`、`soc_entity_id`）。
4. 在 `"$DEPLOY_DIR"` 下使用相同的 `-p edge_energy_dispatch` 与 `-f docker-compose.yml` 重建并启动容器（保留原环境变量）以加载新配置：

```bash
docker compose -p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate
```

对同一实例访问 `http://<host>:8290/metrics`，确认 `control_mode` 为 `"auto"`、`enable_write` 为 `true`、同一调度周期内 `write_successes` 递增、`write_failures` 为 `0`、`stale_soc_blocks` 为 `0`，且逆变器目标/读回寄存器读回值与下发功率在 `readback_tolerance_kw` 容差内一致。若实时 SoC 遥测缺失、越界或超过 `soc_max_age_sec`（按主机侧最近一次有效读取时间计；单一 Modbus 寄存器无设备时间戳或递增序号，须现场确认实时更新），系统将在下发前自动阻写并递增 `stale_soc_blocks` 与 `write_failures`。写后读回校验发生在写入发出之后：若写后读回偏差超过 `readback_tolerance_kw`，系统会立即记录 `write_failures` 告警并停止后续自动试写；由于写入已发出、设备可能已执行，须按现场流程核实并在逆变器/PCS 侧解除设定点。

5. **手动回退至 Observe 模式步骤**：在已核实的同一个 `"$DEPLOY_DIR"`（`com.docker.compose.project.working_dir`）中，将 `config/battery.yaml` 的 `control.control_mode` 改回 `observe`、`control.enable_write` 改回 `false`（如改过 `.env` 也一并恢复并保留原环境变量），执行 `docker compose -p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate`，核验软件侧 `GET http://<host>:8290/readyz` 返回 `control_mode: "observe"` 与 `write_attempts == 0`（`/metrics` 同步确认 `control_mode: "observe"`、`enable_write: false`、`write_attempts: 0`），**同时须在逆变器/PCS 侧确认先前的功率设定点已释放或归零（回到设备默认策略）**。
