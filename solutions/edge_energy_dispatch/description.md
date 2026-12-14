## What This Solution Does

Commercial buildings, campuses, and solar-storage microgrids often run batteries on static time schedules that ignore day-to-day weather shifts and site load patterns. This solution forecasts 24-hour site net load from local microclimate telemetry and numerical weather predictions (NWP), then solves a 24-hour rolling-horizon linear program to plan battery charge and discharge against your Time-of-Use (TOU) electricity tariff.

The system starts in **Observe-First** mode (`control_mode: observe`, `enable_write: false` in `battery.yaml`). It computes P10/P50/P90 load forecasts and recommended battery power setpoints, exposing them on a read-only HTTP status console (`:8290`) and `/metrics` endpoint without writing to any inverter. Optional closed-loop actuation via Modbus TCP (`ModbusInverterActuator`) or Home Assistant (`HomeAssistantActuator`) activates only when you explicitly set `control.control_mode: auto` and `control.enable_write: true` in `battery.yaml`. Before every `auto` write in `v0.2.0`, the runtime polls live SoC telemetry (Modbus `soc_register` or Home Assistant `soc_entity_id`), blocks writes fail-closed if SoC is missing, out of range, or older than `soc_max_age_sec` (measured from the host-side read timestamp; keep `observe` if live source refresh cannot be confirmed when a single Modbus register lacks a device-side timestamp; incrementing `stale_soc_blocks` and `write_failures`), and rejects out-of-range setpoints by default (optional clamping via `clamp_out_of_range`) plus post-write readback verification.

## What You Get

- **Day-0 Cold-Start Forecasting with Offline/Batch Local Adaptation**: A pre-trained global quantile forecaster (LightGBM P10/P50/P90) operates with zero site history on Day 0 using lag-free weather and calendar features. In CityLearn 2022 held-out backtests, incorporating 24 hours of local meter data via Bayesian scale adaptation and damped Ridge residual calibration cut MAE by **39.3%** (`0.8101 -> 0.4914 kWh`). In `v0.2.0`, the daemon runs on built-in baseline/CSV/config inputs and local residual calibration is supported for offline/batch historical meter CSVs via the `planetai-energy` CLI (live meter MQTT ingestion is not yet wired in the `v0.2.0` container).
- **24-Hour Rolling-Horizon MPC Dispatch**: Every dispatch cycle solves a HiGHS linear program over the next 24 hours, co-optimizing TOU energy arbitrage, optional peak demand charges (`demand_charge_per_kw`), feed-in export ratio (`export_price_ratio`), battery round-trip efficiency, and cycle degradation cost (`$/kWh`).
- **Dual Weather Ingest Paths, Fail-Closed Startup & Offline Fallback**: Connects a SenseCAP S2120 8-in-1 weather sensor via **SenseCAP Cloud OpenStream MQTT** or a **local LoRaWAN MQTT** broker (ChirpStack / TTN), and pairs with Open-Meteo 24–48h NWP forecasts (requires outbound HTTPS to `api.open-meteo.com`). At startup, `v0.2.0` strictly validates credentials by `INGEST_MODE`: `baseline` starts with zero credentials, whereas `openstream_mqtt` and `local_lorawan_mqtt` fail closed and refuse to start if required credentials are missing. When internet access is unavailable, forecasting degrades gracefully to local sensor / historical / baseline features without blocking dispatch.
- **Observe-First Safety & Fail-Closed Actuation**: Default deployment performs zero inverter writes. `assets/docker/config/battery.yaml` is the single authoritative control switch: enabling Auto mode requires `control.control_mode: auto`, `control.enable_write: true`, and an explicit `modbus` (Modbus TCP, or RTU-to-TCP gateway) or `home_assistant` actuator configuration. Before writing in `auto` mode, `v0.2.0` polls live SoC (`soc_register` or `soc_entity_id`) and blocks writes if telemetry is missing, out of range, or exceeds `soc_max_age_sec` (measured from the host-side read timestamp; keep `observe` if live source refresh cannot be confirmed when a single Modbus register lacks a device-side timestamp; incrementing `stale_soc_blocks` and `write_failures`), and rejects out-of-range setpoints by default (optional clamping via `clamp_out_of_range`). When post-write readback verification mismatches beyond `readback_tolerance_kw`, the actuator immediately records a `write_failures` alert and halts subsequent automatic write attempts; because the write has already been sent and the device may have acted on it, verify and clear the setpoint on the inverter/PCS per site procedure.
- **CPU-Only Edge Footprint**: Runs in a non-root Docker container (`UID 10001`) with **~220 MiB** peak RSS and **11–35 ms** per forecast+MPC cycle on ARM64 CPUs—no NPU or GPU required.

## Suitable Scenarios

| Scenario | How It Fits |
|---|---|
| Commercial & Office Buildings | Forecast HVAC and plug-load peaks from local weather and shift grid imports from on-peak TOU windows to off-peak hours. |
| Solar + Storage Microgrids | Combine rooftop PV generation and net-load forecasts to schedule battery charging during surplus solar or low-tariff periods. |
| Industrial Parks with Demand Charges | Set `demand_charge_per_kw > 0` in `tariff.yaml` to activate peak-shaving constraints alongside TOU arbitrage. |
| LAN / Restricted-Internet Sites | Pair SenseCAP S2120 with reComputer R12 Series (or SenseCAP M2 + local ChirpStack) to keep LoRaWAN telemetry and dispatch on the local LAN; when outbound Open-Meteo NWP (`api.open-meteo.com`) is unreachable, forecasting falls back to local/baseline features. |

## Measured Performance & Usage Notes

### 1. Public Dataset Backtest (CityLearn 2022)

Evaluated on 3 held-out residential ZNE sites (`Building_15`, `Building_16`, `Building_17`) from CityLearn Challenge 2022 (`citylearn_challenge_2022_phase_all`, MIT license) over a 60-day rolling evaluation window (`N = 1,440` hours/site, California TOU pricing `$0.21–$0.54/kWh`, `6.4 kWh / 5.0 kW` battery, `90%` round-trip efficiency, `SoC in [10%, 90%]`):

| Stage / Strategy | MAE (kWh) | Pinball Loss | Mean 60-Day Cost ($) | Per-Site Mean Savings | Aggregate Cost Savings |
|---|---:|---:|---:|---:|---:|
| `naive_24h` (24h lag baseline) | 0.5325 | 0.2663 | — | — | — |
| `Day_0` (Cold Start, 0h local data) | 0.8101 | 0.2561 | — | — | — |
| `Day_1` (24h local data) | 0.4914 | 0.1627 | — | — | — |
| `Day_30` (720h local data) | **0.4756** | **0.1522** | — | — | — |
| `no_battery` | — | — | $373.28 | 0.00% | 0.00% |
| `rule_tou` (static TOU rule) | — | — | $326.72 | 14.07% | 12.47% |
| `mpc_global_only` (Day 0 MPC) | — | — | $324.40 | 13.65% | 13.09% |
| `mpc_global_local` (Day 30 MPC) | — | — | **$316.73** | **17.03%** | **15.15%** |
| `mpc_oracle` (perfect-foresight upper bound) | — | — | $302.34 | 21.36% | 19.00% |

> **Savings Metric Definitions & Site-Specific Notice:** **Per-Site Mean Savings** (`17.03%`) is the arithmetic mean of individual percentage cost reductions across the 3 held-out sites, whereas **Aggregate Cost Savings** (`15.15%`) is computed from the 3-site mean/total cost (`$373.28 -> $316.73`). Backtest figures reflect CityLearn 2022 California TOU tariffs and load profiles; actual savings depend on local tariff spread, load variability, and battery capacity. Validate in Observe mode against your own meter before enabling Auto writes.

### 2. Real ARM64 Edge Hardware Benchmarks (`repeats = 50`)

Measured with identical `v0.1.0` code (`Building_15`, `artifacts/global_lgbm.pkl`) across three ARM64 edge targets under normal background container load:

| Target Platform | LightGBM 24h (`mean / P50 / P95`, ms) | HiGHS 24h MPC (`mean / P50 / P95`, ms) | Ridge 30d Retrain (`mean`, ms) | Cycle Total Mean | Cold-Start E2E (ms) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| RK3576 (reComputer RK3576 Series, 8 GB) | **19.897** / 19.626 / 21.198 | **14.419** / 14.155 / 15.628 | **18.573** | **34.316 ms** | 5082 | 219.71 |
| RK3588 (reComputer RK3588 Series, 15 GB) | **9.418** / 9.418 / 10.078 | **5.241** / 5.124 / 5.417 | **5.039** | **14.659 ms** | 2934 | 219.22 |
| RPi 5 (BCM2712 Cortex-A76, 8 GB) | **6.404** / 6.177 / 7.397 | **4.659** / 4.470 / 5.544 | **4.345** | **11.063 ms** | 1807 | 224.98 |

### 3. Hardware Family & Capability Requirements

| Role | Product Family | Capability & Interface Notes |
|---|---|---|
| **Primary Edge Host (Industrial)** | `reComputer Industrial RK3576 Series` | ARM64 Linux host with Docker Engine 20.10+, >= 1 GB free disk, Gigabit Ethernet, and onboard isolated RS-485 (usable with a host Modbus RTU-to-TCP gateway for serial meters/inverters). |
| **Ethernet-Only Alternative** | `reComputer RK3576 Series` | ARM64 Linux host (4 GB / 8 GB+ RAM) for all-Ethernet Modbus TCP / Home Assistant sites (or pair with an external Modbus RTU-to-TCP gateway). |
| **Industrial Compact Alternative** | `reComputer R1100 Series` | Compact industrial DIN-rail host with dual GbE and dual RS-485 (usable with a host Modbus RTU-to-TCP gateway). |
| **Local LoRaWAN All-in-One** | `reComputer R12 Series` | Edge host with integrated LoRaWAN concentrator, local ChirpStack LNS capability, and RS-485 (usable with a host Modbus RTU-to-TCP gateway) for LAN-contained deployments. |
| **Weather Sensor (Required for Live Calibration; Optional for Offline Baseline)** | `SenseCAP S2120` | 8-in-1 LoRaWAN weather sensor required for live on-site microclimate calibration (offline baseline/evaluation can run without the sensor); select the frequency plan matching your region at purchase. |
| **LoRaWAN Gateway (Optional)** | `SenseCAP M2` | Multi-platform LoRaWAN indoor gateway; needed when using an edge host without an integrated LoRaWAN concentrator. |
| **Site Meter / Inverter** | Third-party Modbus TCP (or RTU via TCP gateway) / Home Assistant inverter | Site-supplied; verify register addresses (`setpoint_register`, `readback_register`), `scale_factor`, and `signed` in `battery.yaml`, and check Modbus register word/byte order against your inverter manual and driver defaults before enabling writes. |

### 4. Software & Safety Notes

- **Container Image**: Pinned to `sensecraft-missionpack.seeed.cn/solution/edge_energy_dispatch:v0.2.0` (never `:latest`).
- **System Requirements**: Docker Engine 20.10+, at least 1 GB free disk space, and host port `8290` available.
- **Safety Boundary**: This software is a supervisory dispatch optimizer, not a safety-certified BMS or protection relay. Keep `control_mode: observe` and `enable_write: false` during commissioning, verify `config/tariff.yaml` and `config/battery.yaml` limits against your inverter manual, and rely on hardware BMS/inverter interlocks as the final protection layer.
