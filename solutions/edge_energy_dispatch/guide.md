## Preset: Standard Deployment (Observe-First) {#default}

Deploy the load forecasting and 24-hour battery MPC dispatch service in **Observe-First** mode (`control_mode: observe`, `enable_write: false`). Verify weather telemetry, TOU tariff mapping, and recommended battery schedules on the status console before enabling optional inverter writes.

- **Devices:** reComputer Industrial RK3576 Series (or reComputer RK3576 / R1100 / R12 Series, or any ARM64/x86-64 Docker host); SenseCAP S2120 8-in-1 LoRaWAN Weather Sensor; SenseCAP M2 gateway (or reComputer R12 Series built-in concentrator) if using local LoRaWAN.
- **Software:** Docker Engine 20.10+, at least 1 GB free disk space, host port `8290` free.
- **Safety:** Default deployment performs zero inverter writes. `assets/docker/config/battery.yaml` is the single authoritative control switch: enabling `auto` mode requires explicitly setting `control.control_mode: auto`, `control.enable_write: true`, and configuring `actuator.driver` (`modbus` or `home_assistant`). In `v0.2.0`, `auto` mode polls live SoC (Modbus TCP `soc_register` or Home Assistant `soc_entity_id`) before writing, blocks writes fail-closed when SoC is missing, out of range, or older than `soc_max_age_sec` (incrementing `stale_soc_blocks` and `write_failures`), rejects out-of-range setpoints by default (with optional `clamp_out_of_range` power clamping), and performs post-write readback verification. Always verify inverter-side safety limits before enabling `auto` mode on a production ESS.

## Step 1: Configure Weather Ingest, TOU Tariff & Battery Specs {#configure type=manual required=false}

Before starting the container, choose your weather ingest mode (`baseline`, `openstream_mqtt`, or `local_lorawan_mqtt`), set site coordinates (`NODE_LAT`/`NODE_LON`), and review `assets/docker/config/tariff.yaml` and `assets/docker/config/battery.yaml` (keep `control_mode: observe` for initial commissioning).

### Prerequisites

1. **Choose Weather Ingest Mode** (`v0.2.0` validates credentials fail-closed at startup by `INGEST_MODE`):
   - **Baseline Service Mode (`baseline`, default)**: Zero-credential startup; no SenseCAP credentials or S2120 sensor required. The container starts `serve` with built-in baseline forecasts and the read-only status console for demos (offline CSV backtesting and local residual calibration are executed separately via the `planetai-energy` CLI).
   - **SenseCAP Cloud OpenStream MQTT (`openstream_mqtt`)**: Obtain your `OrgID`, `API Key`, and S2120 `DeviceEUI` from the SenseCAP Portal, and verify the actual SenseCAP OpenStream broker endpoint shown in your SenseCAP Portal (e.g., `openstream.api.sensecap.seeed.cc`). Startup refuses to run if `SENSECAP_DEVICE_EUI`, `SENSECAP_MQTT_HOST`, `SENSECAP_ORG_ID`, or `SENSECAP_API_KEY` is missing.
   - **Local LoRaWAN MQTT (`local_lorawan_mqtt`)**: Pair your S2120 to a SenseCAP M2 (optional built-in ChirpStack) or a self-hosted LoRaWAN network server (ChirpStack v4 or The Things Stack) on reComputer R12 Series, and note the local MQTT broker IP/hostname and S2120 `DeviceEUI` (startup refuses to run if `SENSECAP_DEVICE_EUI` or `SENSECAP_MQTT_HOST` is missing).
2. **Configure Site Coordinates (`NODE_LAT` / `NODE_LON`)**: Set your site's decimal latitude and longitude so the container can fetch Open-Meteo 24–48h NWP forecasts (outbound HTTPS to `api.open-meteo.com`). When internet access is unavailable, forecasting falls back to local sensor / historical / baseline features without blocking dispatch.
3. **Edit `assets/docker/config/tariff.yaml`**:
   - Set `tou_schedule` hourly blocks (`off_peak`, `mid_peak`, `on_peak`) and `price_per_kwh` to match your utility tariff.
   - Set `export_price_ratio` (default `0.40`) and `demand_charge_per_kw` (`0.0` for pure TOU arbitrage; `> 0` to activate peak-demand shaving in the LP solver).
4. **Edit `assets/docker/config/battery.yaml`**:
   - Set `battery.capacity_kwh`, `max_charge_kw`, `max_discharge_kw`, `soc_min` / `soc_max` (default `0.10`–`0.90`), `charge_eff` / `discharge_eff`, and `cycle_degradation_cost_per_kwh`.
   - Leave `control.control_mode: observe`, `control.enable_write: false`, and `actuator.driver: none` for initial commissioning.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Container refuses to start on `openstream_mqtt` / `local_lorawan_mqtt` | Confirm all required env vars for your chosen `INGEST_MODE` (`SENSECAP_DEVICE_EUI`, `SENSECAP_MQTT_HOST`, and for cloud `SENSECAP_ORG_ID` / `SENSECAP_API_KEY`) are populated, or use `baseline` for zero-credential evaluation. |
| Invalid YAML syntax in tariff or battery config | Validate indentation and numeric fields in `assets/docker/config/tariff.yaml` and `assets/docker/config/battery.yaml` before deploying. |

## Step 2: Deploy Edge Energy Dispatch Service {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

Deploy the Edge Energy Dispatch service (v0.2.0) with the prepared configuration and verify the service health endpoint.

### Prerequisites

- Docker Engine 20.10+ is running and port `8290` is available.
- If using `openstream_mqtt` or online Open-Meteo NWP forecasts, the host needs outbound internet access to `openstream.api.sensecap.seeed.cc` (`1883`/`8883`) and/or `api.open-meteo.com` (`443`).
- If deploying to an air-gapped or restricted-internet site, ensure your local LoRaWAN MQTT broker is reachable on the LAN; Open-Meteo NWP will fall back to local/baseline features when offline.

### Target {#local type=local config=devices/deploy.yaml default=true}

Deploy on the local Docker host running SenseCraft Solution for evaluation or when this host sits on the site LAN.

### Wiring

1. Connect the host to the same network as your local MQTT broker (if using `local_lorawan_mqtt`) and inverter/meter (if planning Auto writes later).
2. Confirm port `8290` is not occupied by another service.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Port `8290` already in use | Prefer freeing port `8290` on the host. If you remap the host port in `assets/docker/docker-compose.yml` (e.g., `8291:8290`), synchronously update `solution.yaml` (`output_interfaces[].port`, `deployment.post_deployment.autostart.url`) and `devices/deploy.yaml` (`pre_checks.ports`, `services[].port`, `post_deployment.url`, `remote_overrides.post_deployment.url`), then use the new port for `/readyz`, `/metrics`, and the status UI (keep container-internal port `8290` unchanged). |
| Container fails `/readyz` check | Run `docker logs edge_energy_dispatch` to inspect config YAML syntax or file permissions on `./data` and `./log`. |
| `PermissionError` on `/var/lib/planetai` | Verify `volume-init` completed successfully (`docker ps -a`) and owns `./data` and `./log` as `10001:10001`. |

### Target {#remote type=remote config=devices/deploy.yaml}

Deploy over SSH to a remote reComputer Industrial RK3576 Series, reComputer RK3576 Series, reComputer R1100 Series, or reComputer R12 Series edge host on the site network.

### Wiring

1. Connect the edge host's Ethernet port to the site LAN and note its IP address and SSH credentials.
2. Connect the edge host to the site LAN. Note that the container does not pass through `/dev/tty*` serial devices—it communicates over **Modbus TCP** (connect any RS-485 meters/inverters via a host or LAN **Modbus RTU-to-TCP gateway**) or Home Assistant API. For `reComputer Industrial RK3576` Series (9–36V DC via the 2-pin terminal block) and `reComputer R1100` Series, prepare and connect an appropriate site DC power supply.
3. Confirm firewall rules allow inbound TCP `8290` from your commissioning workstation if you want to view the status UI remotely.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Verify host IP, SSH port (`22`), username (`recomputer`), and credentials. |
| Docker not installed on target | Install Docker Engine 20.10+ on the target host and retry. |
| Image pull timeout | Verify registry connectivity to `sensecraft-missionpack.seeed.cn` or pre-stage the image offline. |

## Step 3: Verify Observe-First Operation & Optional Auto Actuation {#verify type=manual required=false verify=true}

Verify Observe-First operation on the status console (`http://<host>:8290/`, `/readyz`, `/metrics`) and optionally test fail-closed auto writes in an isolated environment.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `stale_soc_blocks` or `write_failures` increments in `auto` mode | Confirm live SoC telemetry (`soc_register` or `soc_entity_id`) is reachable, within range, and updating newer than `soc_max_age_sec`; roll back to `observe` if SoC updates cannot be verified on-site. |
| Post-write readback mismatch alert | Inspect the inverter/PCS setpoint directly, release or zero the setpoint per site procedure, and verify `scale_factor` / `signed` / `readback_tolerance_kw` before retrying. |

### Deployment Complete

#### 1. Observe-First Acceptance Checks

1. Check readiness and runtime metrics:

```bash
EDGE_HOST="127.0.0.1"  # replace with your edge host IP or hostname
curl -fsS "http://$EDGE_HOST:8290/readyz"
curl -fsS "http://$EDGE_HOST:8290/metrics"
```

Confirm `control_mode` is `"observe"`, `enable_write` is `false`, `write_attempts` is `0`, `write_successes` is `0`, `write_failures` is `0`, and `last_cycle_status` is `"ok"`.

2. **Baseline Container Service Acceptance (`ingest_mode=baseline`, default)**: Open `http://<host>:8290/` in your browser without any SenseCAP credentials and inspect the mode badge (`OBSERVE (Read-Only Advisory)`), `Last cycle` timestamp and `last_cycle_status`, `Recommended Power`, `Current SoC`, `Inference + MPC`, `Writes / Failures`, and the `24h Forecast & Dispatch Plan` table (`Horizon`, `P10 (kWh)`, `P50 (kWh)`, `P90 (kWh)`, `Battery (kW)`). Compare the recommended dispatch schedule against your TOU tariff periods and site meter readings. (This container service runs `serve` with built-in baseline forecasts; offline CSV backtesting and batch Ridge residual calibration on historical meter CSVs are executed separately via the `planetai-energy` CLI.)
3. **Live S2120 Weather Ingest Acceptance (`openstream_mqtt` / `local_lorawan_mqtt`)**: In addition to the checks above, confirm your SenseCAP OpenStream or local LoRaWAN MQTT broker connectivity and S2120 `DeviceEUI` (plus `NODE_LAT` / `NODE_LON` Open-Meteo NWP forecast retrieval) in container logs (`docker logs edge_energy_dispatch`) and verify forecast inputs update on the status console.

#### 2. Optional: Enable Fail-Closed Auto Inverter Writes

**Scope & Safety Boundary:** Before enabling `auto` mode on a production energy storage system, verify your live SoC telemetry mapping (`soc_register` / `soc_scale` or `soc_entity_id`), `soc_max_age_sec` stale-SoC write blocking, and inverter-side safety limits in an isolated or supervised commissioning window first. Note that `soc_max_age_sec` checks the age since the **host's last valid read**: a single Modbus numeric register carries no device-side timestamp or sequence counter, so host polling alone cannot detect an upstream gateway repeatedly returning frozen cached values—confirm on-site that SoC updates live across charge/discharge cycles before enabling `auto`, and keep `observe` if you cannot verify live updates.

1. On the target edge host, first verify the running container (`edge_energy_dispatch`) and its actual `com.docker.compose.project.working_dir` path before editing any files (remote deployments upload `assets/docker/` contents directly into `<remote_path>/<device_id>/`, e.g., `/home/<username>/edge_energy_dispatch/deploy/`, where `docker-compose.yml` and `config/battery.yaml` sit directly; `assets/docker/` is only the local source tree layout):

```bash
docker compose -p edge_energy_dispatch ps
DEPLOY_DIR=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' edge_energy_dispatch)
cd "$DEPLOY_DIR"
```

2. **Pre-Switch Observe-Mode Environment Verification**: While still in `observe` mode, test-recreate the container in `"$DEPLOY_DIR"` using the same `.env` and `-p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate`. Inspect the recreated container's effective environment with secrets redacted (e.g., `INGEST_MODE`, `TZ`, `NODE_LAT`/`NODE_LON`) and confirm it matches the original running instance; if anything differs, do **not** switch to `auto`.
3. Inside `"$DEPLOY_DIR"`, edit `config/battery.yaml` (single source of truth for control mode; keep any existing `.env` intact and only update `.env` if changing host/MQTT environment variables):
   - Set `control.control_mode: auto` and `control.enable_write: true`.
   - Set `control.readback_tolerance_kw` (e.g., `0.05`), `control.soc_max_age_sec` (e.g., `300`), and keep `control.clamp_out_of_range: false` (default: reject out-of-range writes; set `true` only if power clamping is explicitly desired).
   - Set `actuator.driver` to `modbus` (fill `host`, `port`, `unit_id`, `setpoint_register`, `readback_register`, `soc_register`, `soc_scale`, `scale_factor`, `signed` for Modbus TCP or RTU-to-TCP gateway) or `home_assistant` (fill `base_url`, `token`, `entity_id`, `soc_entity_id`).
4. From `"$DEPLOY_DIR"`, recreate the container using the same `-p edge_energy_dispatch` project name and `-f docker-compose.yml` (preserving original environment variables) so the updated configuration is loaded:

```bash
docker compose -p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate
```

Verify `http://<host>:8290/metrics` on the same instance shows `control_mode: "auto"`, `enable_write: true`, `write_successes` incrementing within the same dispatch cycle, `write_failures: 0`, `stale_soc_blocks: 0`, and that the inverter target/readback register value matches the dispatched power setpoint within `readback_tolerance_kw`. If live SoC telemetry is missing, out of range, or older than `soc_max_age_sec` (measured from the host's last valid read; confirm live SoC updates on-site since a single Modbus register has no device timestamp/counter), the runtime blocks the write before dispatch and increments both `stale_soc_blocks` and `write_failures`. Because readback verification occurs after the write is sent, if a post-write readback mismatches beyond `readback_tolerance_kw`, the actuator immediately logs a `write_failures` alert and halts subsequent automatic write attempts—since the write was already transmitted and the device may have executed it, verify on-site and clear/release the setpoint on the inverter/PCS per site procedure.

5. **Manual Rollback to Observe Mode**: In the same verified `"$DEPLOY_DIR"` (`com.docker.compose.project.working_dir`), set `control.control_mode: observe` and `control.enable_write: false` in `config/battery.yaml` (and revert `.env` if modified, preserving original environment variables), run `docker compose -p edge_energy_dispatch -f docker-compose.yml up -d --force-recreate`, confirm `GET http://<host>:8290/readyz` returns `control_mode: "observe"` and `write_attempts == 0` (and `/metrics` confirms `control_mode: "observe"`, `enable_write: false`, `write_attempts: 0`), **and confirm on the inverter/PCS side that the prior power setpoint has been released or zeroed (restored to the device's default policy)**.
