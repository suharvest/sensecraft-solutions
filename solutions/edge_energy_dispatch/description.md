## What This Solution Does

Commercial buildings, campuses, and solar-storage microgrids often run batteries on static time schedules that ignore day-to-day weather shifts and site load patterns. This solution forecasts 24-hour site net load from local microclimate telemetry and numerical weather predictions (NWP), then solves a 24-hour rolling-horizon linear program to plan battery charge and discharge against your Time-of-Use (TOU) electricity tariff.

The system starts in **Observe-First** mode (`control_mode: observe`, `enable_write: false`). It computes P10/P50/P90 load forecasts and recommended battery power setpoints, exposing them on a read-only HTTP status console (`:8290`) and `/metrics` endpoint without writing to any inverter. Optional closed-loop actuation via Modbus TCP or Home Assistant REST activates only when you explicitly set `control_mode: auto` and `enable_write: true`, with power clamping, State-of-Charge (SoC) bounds, and post-write readback verification enforced fail-closed.

## What You Get

- **Day-0 Cold-Start Forecasting with Fast Local Adaptation**: A pre-trained global quantile forecaster (LightGBM P10/P50/P90) operates with zero site history on Day 0 using lag-free weather and calendar features. Once 24 hours of local meter data accumulate, Bayesian scale adaptation and damped Ridge residual calibration cut MAE by **39.3%** (`0.8101 -> 0.4914 kWh` on CityLearn 2022 held-out sites).
- **24-Hour Rolling-Horizon MPC Dispatch**: Every dispatch cycle solves a HiGHS linear program over the next 24 hours, co-optimizing TOU energy arbitrage, optional peak demand charges (`demand_charge_per_kw`), feed-in export ratio (`export_price_ratio`), battery round-trip efficiency, and cycle degradation cost (`$/kWh`).
- **Dual Weather Ingest Paths**: Connects a SenseCAP S2120 8-in-1 weather sensor via **SenseCAP Cloud OpenStream MQTT** or a **local LoRaWAN MQTT** broker (ChirpStack / TTN), and calibrates Open-Meteo 24–48h NWP forecasts against local microclimate readings.
- **Observe-First Safety & Fail-Closed Actuation**: Default deployment performs zero inverter writes. Enabling Auto mode requires both `control_mode: auto` and `enable_write: true` plus an explicit `modbus` or `home_assistant` actuator configuration in `battery.yaml`. Out-of-range setpoints, SoC boundary violations, or post-write readback mismatches fail closed.
- **CPU-Only Edge Footprint**: Runs in a non-root Docker container (`UID 10001`) with **~220 MiB** peak RSS and **11–35 ms** per forecast+MPC cycle on ARM64 CPUs—no NPU or GPU required.

## Suitable Scenarios

| Scenario | How It Fits |
|---|---|
| Commercial & Office Buildings | Forecast HVAC and plug-load peaks from local weather and shift grid imports from on-peak TOU windows to off-peak hours. |
| Solar + Storage Microgrids | Combine rooftop PV generation and net-load forecasts to schedule battery charging during surplus solar or low-tariff periods. |
| Industrial Parks with Demand Charges | Set `demand_charge_per_kw > 0` in `tariff.yaml` to activate peak-shaving constraints alongside TOU arbitrage. |
| Air-Gapped / Offline Sites | Pair SenseCAP S2120 with reComputer R12 Series (or SenseCAP M2 + local ChirpStack) to keep all telemetry, forecasting, and dispatch inside the local LAN. |

## Measured Performance & Usage Notes

### 1. Public Dataset Backtest (CityLearn 2022)

Evaluated on 3 held-out residential ZNE sites (`Building_15`, `Building_16`, `Building_17`) from CityLearn Challenge 2022 (`citylearn_challenge_2022_phase_all`, MIT license) over a 60-day rolling evaluation window (`N = 1,440` hours/site, California TOU pricing `$0.21–$0.54/kWh`, `6.4 kWh / 5.0 kW` battery, `90%` round-trip efficiency, `SoC in [10%, 90%]`):

| Stage / Strategy | MAE (kWh) | Pinball Loss | Mean 60-Day Cost ($) | Savings vs. No-Battery |
|---|---:|---:|---:|---:|
| `naive_24h` (24h lag baseline) | 0.5325 | 0.2663 | — | — |
| `Day_0` (Cold Start, 0h local data) | 0.8101 | 0.2561 | — | — |
| `Day_1` (24h local data) | 0.4914 | 0.1627 | — | — |
| `Day_30` (720h local data) | **0.4756** | **0.1522** | — | — |
| `no_battery` | — | — | $373.28 | 0.00% |
| `rule_tou` (static TOU rule) | — | — | $326.72 | 14.07% |
| `mpc_global_only` (Day 0 MPC) | — | — | $324.40 | 13.65% |
| `mpc_global_local` (Day 30 MPC) | — | — | **$316.73** | **17.03%** |
| `mpc_oracle` (perfect-foresight upper bound) | — | — | $302.34 | 21.36% |

> **Site-Specific Savings Notice:** Backtest figures above reflect CityLearn 2022 California TOU tariffs and load profiles. Actual cost reduction on your site depends on local peak-to-off-peak tariff spread, load variability, and battery capacity; validate in Observe mode against your own meter before enabling Auto writes.

### 2. Real ARM64 Edge Hardware Benchmarks (`repeats = 50`)

Measured with identical `v0.1.0` code (`Building_15`, `artifacts/global_lgbm.pkl`) across three ARM64 edge targets under normal background container load:

| Target Platform | LightGBM 24h (`mean / P50 / P95`, ms) | HiGHS 24h MPC (`mean / P50 / P95`, ms) | Ridge 30d Retrain (`mean`, ms) | Cycle Total Mean | Cold-Start E2E (ms) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| RK3576 (reComputer RK3576 Series, 8 GB) | **19.897** / 19.626 / 21.198 | **14.419** / 14.155 / 15.628 | **18.573** | **34.316 ms** | 5082 | 219.71 |
| RK3588 (reComputer RK3588 Series, 15 GB) | **9.418** / 9.418 / 10.078 | **5.241** / 5.124 / 5.417 | **5.039** | **14.659 ms** | 2934 | 219.22 |
| RPi 5 (BCM2712 Cortex-A76, 8 GB) | **6.404** / 6.177 / 7.397 | **4.659** / 4.470 / 5.544 | **4.345** | **11.063 ms** | 1807 | 224.98 |

### 3. Hardware Selection & Verified SKUs

| Role | Product & Verified SKU | Power & Accessories | Notes |
|---|---|---|---|
| **Primary Edge Host (Industrial RS-485)** | `reComputer Industrial RK3576-30` (`100094701`, 8 GB / 64 GB eMMC) or `reComputer Industrial RK3576-20` (`100050947`, 4 GB / 32 GB eMMC) | **Power supply not included** — 9–36V DC 2-pin terminal block (DIN-rail clip & mounting bracket included) | Fanless industrial box with onboard isolated RS-485, isolated CAN FD, DI/DO, and DIN-rail mounting for direct Modbus RTU meter/inverter wiring. |
| **Ethernet-Only Alternative** | `reComputer RK3576-30` (`100052518`, 8 GB) or `reComputer RK3576-20` (`100062096`, 4 GB) | 12V/3A power adapter & 32 GB microSD included | For all-Ethernet Modbus TCP sites without direct RS-485 wiring (or add USB-to-RS485 / Modbus TCP gateway). |
| **Industrial RS-485 Alternative** | `reComputer R1125-10` (`113991334`, 4 GB / 32 GB eMMC) | Requires `110061505` (12V/2A DC adapter, sold separately) | Dual onboard RS-485 & dual GbE for direct meter/inverter wiring. |
| **Offline LoRaWAN All-in-One** | `reComputer R1225` (`100079154`, EU868) | Requires `110061505` (12V/2A DC) or 802.3af PoE | Built-in LoRaWAN concentrator, ChirpStack LNS, and 3x RS-485 for air-gapped microgrids. |
| **Weather Sensor (Required)** | `SenseCAP S2120` (`101990961`) | Built-in battery + solar assist | Select regional LoRaWAN band (EU868 / US915 / AS923) at purchase. |
| **LoRaWAN Gateway (Optional)** | `SenseCAP M2` (`114992981` EU868 / `114992982` US915 / `114992983` AS923 / `114993088` AS923-JP / `114993135` AU915) | 12V/2A DC or 802.3af PoE | Needed when using reComputer Industrial RK3576 Series, reComputer RK3576 Series, or R1100 Series without an existing LoRaWAN gateway. |
| **Site Meter / Inverter** | Third-party Modbus TCP/RTU meter or SunSpec/HA inverter | Site-supplied | No Seeed SKU; verify register map and endianness before enabling writes. |

### 4. Software & Safety Notes

- **Container Image**: Pinned to `sensecraft-missionpack.seeed.cn/solution/edge_energy_dispatch:v0.1.0` (never `:latest`).
- **System Requirements**: Docker Engine 20.10+, at least 1 GB free disk space, and host port `8290` available.
- **Safety Boundary**: This software is a supervisory dispatch optimizer, not a safety-certified BMS or protection relay. Keep `control_mode: observe` and `enable_write: false` during commissioning, verify `config/tariff.yaml` and `config/battery.yaml` limits against your inverter manual, and rely on hardware BMS/inverter interlocks as the final protection layer.
