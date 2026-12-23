# Gallery & Benchmark Attribution

## Assets in `gallery/`

| File | What it is | Referenced? | Origin |
|---|---|---|---|
| `status-console-live.webp` | Real screenshot of the running `:8290` read-only HTTP status console (`OBSERVE` mode, recommended power, SoC, and 24-hour P10/P50/P90 load forecast & battery dispatch schedule) | **Yes** — `intro.cover_image` & `intro.gallery[]` | Captured locally from `planetai-energy` (`edge_energy_dispatch:v0.2.0`) running `EnergyDispatchRuntime(ingest_mode="baseline")` with the bundled `global_lgbm.pkl` model and HiGHS solver |
| `architecture.svg` | End-to-end 3-layer system architecture diagram (Telemetry & Weather Calibration → Edge Forecasting & 24h LP MPC → Observe-First / Optional Fail-Closed Actuation) | **Yes** — `intro.gallery[]` | Original first-party SVG created for this solution package |

No third-party images, brand marks, or stock graphics are included.

## Dataset & Backtest Provenance

- **CityLearn Challenge 2022 (`citylearn_challenge_2022_phase_all`)**:
  - Source: `https://raw.githubusercontent.com/intelligent-environments-lab/CityLearn/master/data/datasets/citylearn_challenge_2022_phase_all`
  - License: MIT (`intelligent-environments-lab/CityLearn`)
  - Scope: 17 residential Zero Net Energy (ZNE) homes in Fontana, California (`Building_1`–`Building_17`, 8,760 hourly rows each, 0.0% missingness on core columns).
  - Split: 14 training sites (`Building_1`–`Building_14`), 3 held-out target sites (`Building_15`, `Building_16`, `Building_17`), common 60-day evaluation window `t in [720, 2160)` (Days 30–90).
  - Backtest Battery Spec: `6.4 kWh` capacity, `5.0 kW` max charge/discharge, `0.90` round-trip efficiency, `SoC in [10%, 90%]`, `$0.02/kWh` cycle wear, `export_price_ratio = 0.40`.
- **Open-Meteo Historical Archive API**:
  - Source: `https://archive-api.open-meteo.com/v1/archive`
  - License: CC-BY 4.0

## Edge Hardware Benchmark Provenance

Both the CityLearn 2022 backtest and all real ARM64 edge benchmarks were measured on the `planetai-energy` `v0.1.0` baseline (`CityLearn 2022` `Building_15`, `artifacts/global_lgbm.pkl`, `repeats = 50`); `v0.2.0` only adds startup credential validation and live SoC polling/staleness guards without changing the forecasting or MPC solver core:

- `RK3576 SBC` (8 GB RAM, Linux 6.1.99-rk3576, loaded): LightGBM 24h `19.897 ms` (P50 `19.626`, P95 `21.198`), HiGHS 24h MPC `14.419 ms` (P50 `14.155`, P95 `15.628`), Ridge 30d retrain `18.573 ms`, cycle total `34.316 ms`, cold-start E2E `5082 ms`, peak RSS `219.71 MiB`.
- `RK3588 SBC` (15 GB RAM, Linux 6.1.84-8-rk2410, loaded): LightGBM 24h `9.418 ms` (P50 `9.418`, P95 `10.078`), HiGHS 24h MPC `5.241 ms` (P50 `5.124`, P95 `5.417`), Ridge 30d retrain `5.039 ms`, cycle total `14.659 ms`, cold-start E2E `2934 ms`, peak RSS `219.22 MiB`.
- `Raspberry Pi 5` (BCM2712, 8 GB RAM, Linux 6.12.75+rpt-rpi-2712, loaded): LightGBM 24h `6.404 ms` (P50 `6.177`, P95 `7.397`), HiGHS 24h MPC `4.659 ms` (P50 `4.470`, P95 `5.544`), Ridge 30d retrain `4.345 ms`, cycle total `11.063 ms`, cold-start E2E `1807 ms`, peak RSS `224.98 MiB`.
