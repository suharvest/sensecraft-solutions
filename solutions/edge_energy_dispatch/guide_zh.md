## 套餐: 标准部署（先观察模式） {#default}

以**先观察模式**（`control_mode: observe`、`enable_write: false`）部署负荷预测与 24 小时储能调度服务。在只读状态页核对气象接入、分时电价映射与推荐充放电计划无误后，再按需开启可选的逆变器闭环写入。

- **设备：** reComputer Industrial RK3576 系列（或 reComputer RK3576 / R1100 / R12 系列，或任意 ARM64/x86-64 Docker 主机）；SenseCAP S2120 八合一 LoRaWAN 气象传感器；如走本地 LoRaWAN 组网，需配合 SenseCAP M2 网关或 reComputer R12 系列一体机。
- **软件：** Docker Engine 20.10 及以上，至少 1 GB 可用磁盘空间，宿主机 `8290` 端口空闲。
- **安全：** 默认部署不向逆变器下发任何写入指令。开启 `auto` 自动模式须显式配置 `control_mode: auto`、`enable_write: true`，并在 `assets/docker/config/battery.yaml` 中填写有效的执行器参数（`modbus` 或 `home_assistant`）。

## 步骤 1: 配置气象接入、分时电价与电池参数 {#configure type=manual required=false}

启动容器前，先准备气象接入凭据与场站配置文件：

1. **选择 SenseCAP S2120 气象接入路径**：
   - **SenseCAP 云端 OpenStream MQTT（`openstream_mqtt`）**：在 SenseCAP 控制台获取 `OrgID`、`API Key` 与 S2120 的 16 位 `DeviceEUI`（Broker 地址为 `openstream.api.sensecap.seeed.cc`）。
   - **本地 LoRaWAN MQTT（`local_lorawan_mqtt`）**：将 S2120 入网至本地 ChirpStack v4 或 The Things Stack（运行在 SenseCAP M2 或 reComputer R12 系列上），记录本地 MQTT Broker IP 与 S2120 `DeviceEUI`。
2. **填写场站经纬度（`NODE_LAT` / `NODE_LON`）**：填入现场十进制度经纬度，用于拉取 Open-Meteo 未来 24–48 小时天气预报并做本地微气象偏差校准。
3. **编辑 `assets/docker/config/tariff.yaml`**：
   - 按当地电网分时电价修改 `tou_schedule` 各时段（`off_peak` 谷段、`mid_peak` 平段、`on_peak` 峰段）与 `price_per_kwh`。
   - 按需调整 `export_price_ratio`（上网电价比例，默认 `0.40`）与 `demand_charge_per_kw`（需量电费，纯峰谷套利设为 `0.0`，大于 `0` 时自动启用需量削峰约束）。
4. **编辑 `assets/docker/config/battery.yaml`**：
   - 填写储能物理参数：`battery.capacity_kwh`、`max_charge_kw`、`max_discharge_kw`、`soc_min` / `soc_max`（默认 `0.10`–`0.90`）、`charge_eff` / `discharge_eff` 与 `cycle_degradation_cost_per_kwh`。
   - 试运行阶段保持 `control.control_mode: observe`、`control.enable_write: false` 与 `actuator.driver: none`。

## 步骤 2: 部署边缘储能调度服务 {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

拉起 `edge_energy_dispatch:v0.1.0` 容器并校验 `/readyz` 就绪探针。

### 前置条件

- 目标主机已运行 Docker Engine 20.10+ 且 `8290` 端口未被占用。
- 若使用 `openstream_mqtt`，主机需具备访问 `openstream.api.sensecap.seeed.cc`（`1883`/`8883` 端口）及 `api.open-meteo.com`（`443` 端口）的出站网络。
- 若为完全离线现场，请确认局域网内本地 LoRaWAN MQTT Broker 可达。

### 部署目标 {#local type=local config=devices/deploy.yaml default=true}

部署到当前运行 SenseCraft Solution 的本机 Docker 环境，适合本地演示或本机直连场站局域网的场景。

### 接线

1. 将本机接入本地 MQTT Broker（如使用 `local_lorawan_mqtt`）及储能逆变器/电表所在局域网。
2. 确认宿主机 `8290` 端口空闲。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| `8290` 端口被占用 | 停止冲突服务或在 `docker-compose.yml` 中修改宿主机映射端口。 |
| `/readyz` 健康检查失败 | 运行 `docker logs edge_energy_dispatch` 检查 `tariff.yaml` / `battery.yaml` 语法及 `./data`、`./log` 权限。 |
| `/var/lib/planetai` 权限错误 | 确认 `volume-init` 已成功退出（`docker ps -a`），且 `./data`、`./log` 属主为 `10001:10001`。 |

### 部署目标 {#remote type=remote config=devices/deploy.yaml}

通过 SSH 部署到现场的 reComputer Industrial RK3576 系列、reComputer RK3576 系列、reComputer R1100 系列或 reComputer R12 系列边缘主机。

### 接线

1. 将边缘主机的以太网口接入现场局域网，记录主机 IP 与 SSH 凭据。
2. 若使用 `reComputer Industrial RK3576` / `reComputer R1100` / `R12` 系列直连串口电表或逆变器，按端子定义接好板载隔离 RS-485（或通过 Modbus TCP 网关接入）。其中 `reComputer Industrial RK3576` 系列需自备 9–36V DC 电源接入 2-pin 电源端子。
3. 若需从运维电脑远程打开状态页，请放行边缘主机防火墙的 TCP `8290` 端口。

### 故障排查

| 现象 | 处理方式 |
|---|---|
| SSH 连接失败 | 核对边缘主机 IP、SSH 端口（`22`）、用户名（`recomputer`）与登录凭据。 |
| 目标主机未安装 Docker | 先在边缘主机安装 Docker Engine 20.10+ 后重试。 |
| 镜像拉取超时 | 检查到 `sensecraft-missionpack.seeed.cn` 的网络连通性，或提前离线导入镜像包。 |

## 步骤 3: 观察模式验收与开启可选自动写入 {#verify type=manual required=false verify=true}

### 1. 先观察模式验收

1. 检查就绪状态与运行指标：
   ```bash
   curl -fsS http://<host>:8290/readyz
   curl -fsS http://<host>:8290/metrics
   ```
   确认返回中 `control_mode` 为 `"observe"`、`enable_write` 为 `false`、`write_successes` 为 `0`，且周期状态正常。
2. 在浏览器打开 `http://<host>:8290/`，核对 24 小时 P10/P50/P90 负荷预测曲线、推荐充放电功率（`+kW` 充电 / `-kW` 放电）与单周期求解耗时。
3. 建议在 **Observe** 模式下至少完整运行一个 24 小时日周期，待本地 Ridge 残差校准吸收现场数据后，再核对推荐时段与当地峰谷电价是否吻合。

### 2. 可选：开启带安全拦截的自动写入

仅在观察模式曲线核对无误、且已确认逆变器/BMS 硬件联锁保护的前提下执行：

1. 修改 `assets/docker/config/battery.yaml`：
   - 将 `control.control_mode` 设为 `auto`，`control.enable_write` 设为 `true`。
   - 设置 `control.readback_tolerance_kw`（如 `0.05`），保持 `control.clamp_out_of_range: false`（除非明确需要限幅裁剪而非拒写）。
   - 将 `actuator.driver` 设为 `modbus`（填写 `host`、`port`、`unit_id`、`setpoint_register`、`readback_register`、`scale_factor`、`signed`）或 `home_assistant`（填写 `base_url`、`token`、`entity_id`）。
2. 重建并启动容器（`docker compose up -d`），再次访问 `http://<host>:8290/metrics`，确认 `control_mode` 为 `"auto"`、`enable_write` 为 `true` 且 `write_failures` 为 `0`。若写后读回偏差超过 `readback_tolerance_kw`，执行器将自动拦截并记录 `write_failures`。
