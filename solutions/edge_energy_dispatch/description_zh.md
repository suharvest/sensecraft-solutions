## 这个方案能帮你做什么

商业楼宇、产业园区与光储微网的储能系统常常按固定时间表充放电，既无法适应阴晴变化导致的负荷与光伏波动，也难以兼顾峰谷电价与电池循环损耗。本方案结合本地微气象实测与数值天气预报（NWP）滚动预测未来 24 小时净负荷，并按分时电价（TOU）自动求解未来 24 小时的最优储能充放电计划。

系统默认运行在**先观察模式**（`battery.yaml` 中 `control_mode: observe`、`enable_write: false`）：只通过只读 HTTP 状态页（`8290` 端口）和 `/metrics` 接口输出 P10/P50/P90 负荷预测区间与推荐充放电功率，**不会向逆变器下发任何写入指令**。当现场完成安全边界核验后，可在 `battery.yaml` 中显式配置 `control.control_mode: auto` 与 `control.enable_write: true`，通过 Modbus TCP（`ModbusInverterActuator`）或 Home Assistant（`HomeAssistantActuator`）执行闭环控制。在 `v0.2.0` 中，`auto` 模式写入前会强制采集实时 SoC（Modbus TCP `soc_register` 或 HA `soc_entity_id`），当遥测缺失、越界或超过 `soc_max_age_sec` 时自动阻写（按主机侧读取时间校验；单一 Modbus 寄存器无设备端时间戳、无法确认源值实时刷新时保持 `observe`；递增 `stale_soc_blocks` 与 `write_failures`），默认超限拒绝写入（可选启用 `clamp_out_of_range` 功率钳位），并执行写后读回校验。

## 你能得到什么

- **首日冷启动预测 + 离线/批量本地自适应**：内置全局分位数预测模型（LightGBM P10/P50/P90），采用无滞后项的特征设计，第 0 天零历史数据即可输出预测分位数（P10/P50/P90）。在 CityLearn 2022 留出站点回测中，引入 24 小时本地用电数据后，贝叶斯尺度自适应与阻尼 Ridge 残差校准使 MAE 下降 **39.3%**（`0.8101 -> 0.4914 kWh`）。当前 `v0.2.0` 守护进程默认以内置基线/CSV/配置文件运行，离线/批量历史电表 CSV 本地残差校准可通过 `planetai-energy` CLI 执行（v0.2.0 尚未接入实时电表 MQTT 消费进程）。
- **24 小时滚动时域 MPC 调度**：每个调度周期调用 HiGHS 线性规划求解器，在 24 小时预测窗口内协同优化峰谷电价套利、可选需量电费（`demand_charge_per_kw`）、上网电价比例（`export_price_ratio`）、充放电效率与电池循环老化成本（`$/kWh`）。
- **双路径气象接入、启动凭据强校验与断网降级**：支持通过 **SenseCAP 云端 OpenStream MQTT** 或 **本地 LoRaWAN MQTT**（ChirpStack / TTN）接入 SenseCAP S2120 八合一气象站，并拉取 Open-Meteo 24–48 小时 NWP 天气预报（需出站 HTTPS 访问 `api.open-meteo.com`）。`v0.2.0` 启动时按 `INGEST_MODE` 强校验凭据：`baseline` 零凭据启动，`openstream_mqtt` / `local_lorawan_mqtt` 缺必填凭据时 fail-closed 拒启；断网或内网隔离时预测自动回退至本地传感器/历史基线特征，不阻塞调度求解。
- **先观察与闭环安全拦截**：默认不触发逆变器写入。`assets/docker/config/battery.yaml` 为唯一控制开关权威来源，开启自动控制须同时配置 `control.control_mode: auto`、`control.enable_write: true` 以及有效的 `modbus`（Modbus TCP，或经 RTU-to-TCP 网关接入）或 `home_assistant` 执行器；`v0.2.0` 在 `auto` 模式写入前强制采集实时 SoC（`soc_register` 或 `soc_entity_id`），遥测缺失、越界或超过 `soc_max_age_sec` 时自动阻写（按主机侧读取时间校验；单一 Modbus 寄存器无设备端时间戳、无法确认源值实时刷新时保持 `observe`；递增 `stale_soc_blocks` 与 `write_failures`），默认超限拒绝写入（可选启用 `clamp_out_of_range` 功率钳位）。写后读回偏差超过 `readback_tolerance_kw` 时立即记录 `write_failures` 告警并停止后续自动试写，由于写入已发出、设备可能已执行，须按现场流程核实并在逆变器/PCS 侧解除设定点。
- **纯 CPU 轻量边缘运行**：非 root 容器（`UID 10001`）运行，峰值内存约 **220 MiB**，ARM64 边缘设备单周期（预测 + MPC 求解）耗时 **11–35 ms**，无需 NPU 或 GPU。

## 适用场景

| 场景 | 怎么用 |
|---|---|
| 写字楼与商业楼宇 | 结合微气象与历史负荷预测空调与照明用电高峰，在谷电时段充电、峰电时段放电削减电费。 |
| 光储微网园区 | 协同光伏发电与净负荷预测，在光照盈余或低电价窗口自动规划储能充电。 |
| 含需量电费的工业园区 | 在 `tariff.yaml` 中设置 `demand_charge_per_kw > 0`，激活线性规划峰值需量约束，兼顾削峰与套利。 |
| 局域网 / 受限外网现场 | 选用 reComputer R12 系列（或 SenseCAP M2 + 本地 ChirpStack）在局域网内接收 S2120 并运行调度；无法访问 Open-Meteo（`api.open-meteo.com`）时，预测自动回退到本地/基线特征。 |

## 实测效果与使用须知

### 1. 公开数据集回测（CityLearn 2022）

基于 CityLearn Challenge 2022 公开数据集（`citylearn_challenge_2022_phase_all`，MIT 协议）3 个留出站点（`Building_15`、`Building_16`、`Building_17`）连续 60 天滚动回测（每站点 `1,440` 小时，加州分时电价 `$0.21–$0.54/kWh`，`6.4 kWh / 5.0 kW` 储能，往返效率 `90%`，`SoC` 范围 `[10%, 90%]`）：

| 阶段 / 策略 | MAE (kWh) | Pinball Loss | 60 天平均电费 ($) | 逐站降幅均值 | 汇总电费降幅 |
|---|---:|---:|---:|---:|---:|
| `naive_24h`（24h 滞后基线） | 0.5325 | 0.2663 | — | — | — |
| `Day_0`（冷启动，0h 本地数据） | 0.8101 | 0.2561 | — | — | — |
| `Day_1`（接入 24h 本地数据） | 0.4914 | 0.1627 | — | — | — |
| `Day_30`（接入 720h 本地数据） | **0.4756** | **0.1522** | — | — | — |
| `no_battery`（无储能） | — | — | $373.28 | 0.00% | 0.00% |
| `rule_tou`（固定分时规则） | — | — | $326.72 | 14.07% | 12.47% |
| `mpc_global_only`（第 0 天 MPC） | — | — | $324.40 | 13.65% | 13.09% |
| `mpc_global_local`（第 30 天 MPC） | — | — | **$316.73** | **17.03%** | **15.15%** |
| `mpc_oracle`（完美预测理论上界） | — | — | $302.34 | 21.36% | 19.00% |

> **统计口径与收益说明：** **逐站降幅均值**（`17.03%`）为 3 个留出站点各自降幅的算术平均，**汇总电费降幅**（`15.15%`）按 3 站平均/总电费（`$373.28 -> $316.73`）计算。以上数据基于 CityLearn 2022 数据集与加州分时电价回测得到；实际节省电费取决于当地峰谷电价差、负荷曲线与储能容量，请先在观察模式下对照现场电表核验。

### 2. 三台 ARM64 边缘设备实机基准（`repeats = 50`）

使用同一套 `v0.1.0` 代码（`Building_15`、`artifacts/global_lgbm.pkl`）在常规后台容器负载下实测：

| 测试平台 | LightGBM 24h 推理 (`均值 / P50 / P95`, ms) | HiGHS 24h MPC (`均值 / P50 / P95`, ms) | Ridge 30d 重训 (`均值`, ms) | 单周期总均值 | 冷启动 E2E (ms) | 峰值 RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| RK3576（reComputer RK3576 系列，8 GB） | **19.897** / 19.626 / 21.198 | **14.419** / 14.155 / 15.628 | **18.573** | **34.316 ms** | 5082 | 219.71 |
| RK3588（reComputer RK3588 系列，15 GB） | **9.418** / 9.418 / 10.078 | **5.241** / 5.124 / 5.417 | **5.039** | **14.659 ms** | 2934 | 219.22 |
| RPi 5（BCM2712 Cortex-A76，8 GB） | **6.404** / 6.177 / 7.397 | **4.659** / 4.470 / 5.544 | **4.345** | **11.063 ms** | 1807 | 224.98 |

### 3. 硬件家族与能力要求

| 角色 | 产品家族 | 硬件能力与接口说明 |
|---|---|---|
| **主推边缘主机（工业级）** | `reComputer Industrial RK3576 系列` | ARM64 Linux 主机，满足 Docker Engine 20.10+、>= 1 GB 可用磁盘与千兆以太网，板载隔离 RS-485（串口电表/逆变器可经宿主机 Modbus RTU-to-TCP 网关接入）。 |
| **纯以太网备选主机** | `reComputer RK3576 系列` | ARM64 Linux 主机（4 GB / 8 GB+ 内存），适合全以太网 Modbus TCP / Home Assistant 现场（或外接 Modbus RTU-to-TCP 网关）。 |
| **工业紧凑备选主机** | `reComputer R1100 系列` | 紧凑型导轨工业主机，双千兆网口与双路 RS-485（可配合宿主机 Modbus RTU-to-TCP 网关接入）。 |
| **本地 LoRaWAN 一体机** | `reComputer R12 系列` | 集成 LoRaWAN 集中器、本地 ChirpStack 网络服务器能力与 RS-485（可配合宿主机 Modbus RTU-to-TCP 网关），适合局域网微网现场。 |
| **微气象传感器（现场实时校准必选 / 离线基线评估可选）** | `SenseCAP S2120` | 八合一 LoRaWAN 气象传感器：现场实时微气候校准需接入 S2120，离线基线或评估模式可不接设备运行；采购时按所在地区选择对应 LoRaWAN 频段。 |
| **LoRaWAN 网关（按需选配）** | `SenseCAP M2` | 多平台 LoRaWAN 室内网关；当所选边缘主机未内置 LoRaWAN 集中器时选配。 |
| **现场电表 / 逆变器** | 第三方 Modbus TCP（或经 TCP 网关接入的 RTU）/ Home Assistant 逆变器 | 现场自备；开启写入前须在 `battery.yaml` 中核对寄存器地址（`setpoint_register`、`readback_register`）、比例系数（`scale_factor`）与符号配置（`signed`），并按逆变器手册与驱动默认约定核对 Modbus 寄存器字序/字节序。 |

### 4. 软件与安全须知

- **镜像版本**：已固定为不可变版本 `sensecraft-missionpack.seeed.cn/solution/edge_energy_dispatch:v0.2.0`（禁用 `:latest`）。
- **环境要求**：Docker Engine 20.10 及以上、至少 1 GB 可用磁盘空间、宿主机 `8290` 端口空闲。
- **安全边界**：本方案为监督式调度优化器，不能替代安全认证的 BMS 或硬件保护继电器。试运行期间请保持 `control_mode: observe` 与 `enable_write: false`，对照逆变器手册核实 `config/tariff.yaml` 与 `config/battery.yaml` 参数后，再决定是否开启自动写入。
