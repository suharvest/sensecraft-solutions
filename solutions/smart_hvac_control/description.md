## What This Solution Does

Central HVAC plants in offices, malls and factories usually run a fixed schedule: the same setpoint whether the floor is full or empty. This solution brings the HVAC controller and an energy meter into one point model, learns a setpoint recommendation from the building's own historical data with a KNN model, and writes it back to the controller — with optional post-write delayed readback and rollback available for eligible Modbus outputs when enabled on the prediction run.

It starts in observe-first mode: automatic prediction writes are suppressed until an operator configures each output point's Output Policy (`write_enabled` and value bounds), verifies any plant-required rate limits and interlocks on the controller/PLC, obtains site-engineer sign-off, and switches the run to Auto (authenticated manual point commands are enabled once `write_enabled` is set on a point).

## What You Get

**One point model for HVAC and energy.** The HVAC controller arrives over OPC UA, Modbus TCP/RTU or BACnet/IP. The energy meter arrives through a built-in Eastron SDM630 template (Modbus V2 register map, IEEE-754 float32 input registers) covering three-phase voltage and current, total active power in kW, total power factor, frequency and imported active energy in kWh. The template renders the same strict CSV an operator would write by hand, so a built-in template and a hand-written one are validated by the same parser and the same 256-row limit. Meter points are read-only and count against the 2,000-point registry total, not against the 50 writable points.

**Setpoint prediction from your own data.** Import a CSV export (from Excel if needed) of historical operation; the KNN model learns from that building rather than from a generic curve. Predictions are visible before any of them is allowed to reach the controller.

**Optional write-back verification (off by default).** An acknowledgement from a controller is not proof that the plant moved. When rollback is enabled on the prediction run (`PUT /system/prediction-run/config` + `POST /system/prediction-run/start`), eligible Modbus writes freeze the last-known-good value, quality, and timestamp first, then read the point back after a delay and compare within tolerance. A readback whose quality is not good never counts as confirmed, whatever value it carries.

**Rollback for eligible Modbus outputs.** Triggered on readback mismatch, source offline, prediction disabled, operator abort, or a partially applied batch. Eligible Modbus points are restored in reverse order; BACnet outputs are not covered by the prediction runner's rollback targets at `v1.8.1`. Compensation travels the same authorised write path as the original write, so it cannot bypass the write-enable flag or the write policy.

**Cause-keyed alarms & cycle diagnostics.** Four alarm types — source offline, write failed, readback mismatch, compensation failed — are keyed by cause so repeating faults reuse the open alarm instead of opening duplicates (compensation-failed is critical; stale samples record `PREDICTION_SOURCE_SAMPLE_STALE` on the cycle and skip dispatch). Acknowledging an alarm records operator review; recovery clears it.

**Output Policy bounds & PLC safeguards.** The web console enforces per-point `write_enabled` and allowed min/max bounds / allowlist on Output Policy. Plant-required rate limits and safety interlocks must be enforced and verified on the controller/PLC itself, with site-engineer sign-off recorded before enabling `write_enabled` on any production point (authenticated manual commands can still write while prediction remains in Observe).

## Use Cases

| Scenario | How it is used |
|----------|----------------|
| Office buildings | Predict a setpoint per zone from that building's own history, run it in observe mode through a full occupancy cycle, then enable writes on one zone first |
| Shopping malls | Register a meter per floor so power and energy sit next to the HVAC points that drive them, and compare predicted against actual before trusting either |
| Factory floors | Line the prediction up with the production schedule, keeping the rate limit tight enough that a shift change cannot swing the plant in one step |
| Retrofits on mixed plant | Bring an OPC UA chiller and a BACnet/IP air handler into the same point table and use one control path with one audit trail across both |

## How Well It Works

This is not a safety-certified control system. It is a supervisory setpoint recommender with a read-back write path; the plant's own interlocks and safety controls stay in charge, and every write stays inside limits a site engineer approves.

Numbers below come from a simulator rig, not from a building.

| What the building gets | Typical | Device |
|---|---|---|
| Field points sampled at the configured rate | **349.99 events/s** against a 350.0 target, 2,000 points | Development-board baseline |
| Setpoint recommendations produced at 2,000 points | **0.939 cycle/s** | Development-board baseline |
| Control admission latency / prediction cycle latency | 1.41 ms / 46.27 ms maximum | `northbound-smoke` rig, **smoke measurements only** (n = 2 / n = 4 cycles), upstream @ `f831bae` — samples this small describe nothing about a loaded system |
| 24 h continuous run | **Failed the release gate** (`R14_GATE_FAILED`) | a bench unit (same SoC class as the reComputer R2000 series, arm64), 2026-09-05T05:01:19Z to 2026-09-06T05:01:59Z, source frozen at `b5fe4cc`, 2,000 points, full 86,400 s elapsed. CPU peaked above both the 1-minute and 5-minute limits (104.98% / 102.20%), MQTT dropped samples and the prediction ACK silence reached 120.04 s against a 90 s limit; BACnet and Modbus sampling had zero failures and memory, disk and temperature stayed in range. **No 7-day or 30-day run has been started** |

One point model carries four protocols (OPC UA, Modbus TCP, Modbus RTU,
BACnet/IP). **No energy-saving percentage is claimed anywhere in this package**:
that number depends on the building, the weather and the occupancy pattern, so
run a controlled before/after study on your own site.

The load figures were taken on a **development-board baseline (a faster arm64 board, not a package device and not the R1000's CM4-class SoC)**. A run on 2026-09-07 added a **platform reference value** for the reComputer R1000: the same CM4-class SoC in a 2 GB configuration, on a bench board rather than the R1000 chassis. The prediction cycle there is roughly nine times slower than the development-board baseline, so size the cycle time for your point count on the platform you actually deploy. A run on an R1000 in its shipping 4 GB / 8 GB configuration is still to be done.

The prediction loop sleeps a fixed interval after each cycle, so at 2,000 points its structural ceiling sits near 0.894 cycle/s. Size the cycle time for your point count accordingly.

**Confirm the meter byte order at commissioning.** The SDM630 addresses follow the vendor's published register document and the template defaults to big-endian bytes and words. Check the order against the meter in front of you before trusting the values.

## Requirements

**Hardware**

| Item | Purpose | Required |
|---|---|---|
| reComputer R1100 (or any Docker host, x86-64 or arm64) | Runs the point model, prediction, control path and console | Yes |
| Eastron SDM630 energy meter | Power and energy points | For the meter workflow |
| USB-to-RS-485 adapter | Only if the meter is on RS-485 rather than Modbus TCP | Modbus RTU only |
| HVAC controller speaking OPC UA, Modbus or BACnet/IP | The plant being read and written | Yes for control; a separately started simulator covers a dry run |

**Data**

At least one week of historical operation as CSV (export Excel `.xlsx` files to CSV first), with timestamp, setpoint, measured temperature and power consumption. Import takes a few minutes.

**Software**

Docker Engine 20.10 or newer, about 1 GB free disk, and host port 8280 (HTTPS console) free.

> 📖 **Engineering Reference:** Full architecture internals, measured benchmarks, and failure modes are documented in the [Engineering Wiki · HVAC Setpoint Control](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/).

## Usage Notes

- **Observe before control.** Run predictions without writes through at least one full occupancy cycle. Enabling writes before the recommendations have been compared against what the plant actually does is how a supervisory layer causes a comfort complaint.
- **Configure and approve the safety limits.** Replace placeholder write bounds and output-policy limits in the web console with the plant's commissioned limits, and record site-engineer sign-off before enabling `write_enabled` on any production point (authenticated manual commands can still write while prediction remains in Observe).
- **Confirm the meter's byte order.** Vendor defaults are not universal. Read a register with a known physical value before believing the scaled points.
- **Modbus TCP recommended for standard Docker.** The packaged Docker Compose does not pass through host serial devices. Use Modbus TCP (or an RS-485-to-Ethernet gateway), or map `/dev/ttyUSB0` and its numeric host GID (`group_add`) manually and validate hardware-in-the-loop before enabling writes.
- **Central plant only.** This addresses central HVAC systems, not split-unit air conditioners.
- **Image tag.** The deployment is pinned to immutable image "missionpack-knn:v1.8.1", which includes the SDM630 meter template, control rollback coordinator, alarm envelope, derived points engine, SI diagnostics & config bundle, gateway HH/H/L/LL threshold alarms & SQLite history, Observe/Auto prediction mode & archive-to-training, and React console (`@suharvest/ui-kit` v0.2.0 Seeed Studio UI). Follow the commissioning steps in the deployment guide.
