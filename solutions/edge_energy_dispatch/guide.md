## Preset: Standard Deployment (Observe-First) {#default}

Deploy the load forecasting and 24-hour battery MPC dispatch service in **Observe-First** mode (`control_mode: observe`, `enable_write: false`). Verify weather telemetry, TOU tariff mapping, and recommended battery schedules on the status console before enabling optional inverter writes.

- **Devices:** reComputer Industrial RK3576 Series (or reComputer RK3576 / R1100 / R12 Series, or any ARM64/x86-64 Docker host); SenseCAP S2120 8-in-1 LoRaWAN Weather Sensor; SenseCAP M2 gateway (or reComputer R12 Series built-in concentrator) if using local LoRaWAN.
- **Software:** Docker Engine 20.10+, at least 1 GB free disk space, host port `8290` free.
- **Safety:** Default deployment performs zero inverter writes. Enabling `auto` mode requires explicitly setting `control_mode: auto`, `enable_write: true`, and configuring `actuator.driver` (`modbus` or `home_assistant`) in `assets/docker/config/battery.yaml`.

## Step 1: Configure Weather Ingest, TOU Tariff & Battery Specs {#configure type=manual required=false}

Before starting the container, prepare your weather ingest credentials and site configuration files:

1. **Choose SenseCAP S2120 Weather Ingest Path**:
   - **SenseCAP Cloud OpenStream MQTT (`openstream_mqtt`)**: Obtain your `OrgID`, `API Key`, and S2120 `DeviceEUI` from the SenseCAP Portal (`openstream.api.sensecap.seeed.cc`).
   - **Local LoRaWAN MQTT (`local_lorawan_mqtt`)**: Pair your S2120 to a local ChirpStack v4 or The Things Stack broker (running on SenseCAP M2 or reComputer R12 Series) and note the broker IP/hostname and S2120 `DeviceEUI`.
2. **Configure Site Coordinates (`NODE_LAT` / `NODE_LON`)**: Set your site's decimal latitude and longitude so the container fetches matching Open-Meteo 24–48h NWP forecasts for local microclimate bias calibration.
3. **Edit `assets/docker/config/tariff.yaml`**:
   - Set `tou_schedule` hourly blocks (`off_peak`, `mid_peak`, `on_peak`) and `price_per_kwh` to match your utility tariff.
   - Set `export_price_ratio` (default `0.40`) and `demand_charge_per_kw` (`0.0` for pure TOU arbitrage; `> 0` to activate peak-demand shaving in the LP solver).
4. **Edit `assets/docker/config/battery.yaml`**:
   - Set `battery.capacity_kwh`, `max_charge_kw`, `max_discharge_kw`, `soc_min` / `soc_max` (default `0.10`–`0.90`), `charge_eff` / `discharge_eff`, and `cycle_degradation_cost_per_kwh`.
   - Leave `control.control_mode: observe`, `control.enable_write: false`, and `actuator.driver: none` for initial commissioning.

## Step 2: Deploy Edge Energy Dispatch Service {#deploy type=docker_deploy required=true config=devices/deploy.yaml}

Deploy `edge_energy_dispatch:v0.1.0` with the prepared configuration and verify the service health endpoint.

### Prerequisites

- Docker Engine 20.10+ is running and port `8290` is available.
- If using `openstream_mqtt`, the host has outbound internet access to `openstream.api.sensecap.seeed.cc` (port `1883`/`8883`) and `api.open-meteo.com` (port `443`).
- If deploying to an air-gapped site, ensure your local LoRaWAN MQTT broker is reachable on the LAN.

### Target {#local type=local config=devices/deploy.yaml default=true}

Deploy on the local Docker host running SenseCraft Solution for evaluation or when this host sits on the site LAN.

### Wiring

1. Connect the host to the same network as your local MQTT broker (if using `local_lorawan_mqtt`) and inverter/meter (if planning Auto writes later).
2. Confirm port `8290` is not occupied by another service.

### Troubleshooting

| Symptom | Fix |
|---|---|
| Port `8290` already in use | Stop the conflicting service or remap the host port in `docker-compose.yml`. |
| Container fails `/readyz` check | Run `docker logs edge_energy_dispatch` to inspect config YAML syntax or file permissions on `./data` and `./log`. |
| `PermissionError` on `/var/lib/planetai` | Verify `volume-init` completed successfully (`docker ps -a`) and owns `./data` and `./log` as `10001:10001`. |

### Target {#remote type=remote config=devices/deploy.yaml}

Deploy over SSH to a remote reComputer Industrial RK3576 Series, reComputer RK3576 Series, reComputer R1100 Series, or reComputer R12 Series edge host on the site network.

### Wiring

1. Connect the edge host's Ethernet port to the site LAN and note its IP address and SSH credentials.
2. For `reComputer Industrial RK3576` / `reComputer R1100` / `R12` Series, wire any RS-485 meters/inverters to the onboard isolated RS-485 terminals or connect via Modbus TCP gateway. For `reComputer Industrial RK3576` Series, connect a 9–36V DC power supply to the 2-pin terminal block.
3. Confirm firewall rules allow inbound TCP `8290` from your commissioning workstation if you want to view the status UI remotely.

### Troubleshooting

| Symptom | Fix |
|---|---|
| SSH connection failed | Verify host IP, SSH port (`22`), username (`recomputer`), and credentials. |
| Docker not installed on target | Install Docker Engine 20.10+ on the target host and retry. |
| Image pull timeout | Verify registry connectivity to `sensecraft-missionpack.seeed.cn` or pre-stage the image offline. |

## Step 3: Verify Observe-First Operation & Optional Auto Actuation {#verify type=manual required=false verify=true}

### 1. Observe-First Acceptance Checks

1. Check readiness and runtime metrics:
   ```bash
   curl -fsS http://<host>:8290/readyz
   curl -fsS http://<host>:8290/metrics
   ```
   Confirm `control_mode` is `"observe"`, `enable_write` is `false`, `write_successes` is `0`, and `last_cycle_status` is healthy.
2. Open `http://<host>:8290/` in your browser to inspect the 24-hour P10/P50/P90 load forecast table, planned battery power (`+kW` charge / `-kW` discharge), and cycle solve latency.
3. Let the service run in **Observe** mode for at least one full 24-hour cycle (so local Ridge residual calibration incorporates site data) and compare recommended schedules against your TOU tariff periods.

### 2. Optional: Enable Fail-Closed Auto Inverter Writes

Only after validating Observe-mode schedules and confirming hardware BMS/inverter interlocks:

1. Edit `assets/docker/config/battery.yaml`:
   - Set `control.control_mode: auto` and `control.enable_write: true`.
   - Set `control.readback_tolerance_kw` (e.g., `0.05`) and keep `control.clamp_out_of_range: false` unless clamping is explicitly desired.
   - Set `actuator.driver` to `modbus` (fill `host`, `port`, `unit_id`, `setpoint_register`, `readback_register`, `scale_factor`, `signed`) or `home_assistant` (fill `base_url`, `token`, `entity_id`).
2. Recreate the container (`docker compose up -d`) and verify `http://<host>:8290/metrics` shows `control_mode: "auto"`, `enable_write: true`, and `write_failures: 0`. If a post-write readback mismatches beyond `readback_tolerance_kw`, the actuator fails closed and increments `write_failures`.
