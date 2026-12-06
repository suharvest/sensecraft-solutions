## Preset: Multi-Protocol Data Hub {#standard}

Bring OPC UA, Modbus, BACnet/IP and MQTT controllers into one point model, read and control them from one console, and expose data, commands and receipts over MQTT topics.

- **Devices:** a host or reComputer R1000 / R1100 / reTerminal DM to run the service; industrial controllers providing OPC UA, Modbus, BACnet/IP or MQTT data.
- **Software:** Docker Engine 20.10+, at least 4 GB free disk space.
- **Network:** the host can reach the controller network and `sensecraft-missionpack.seeed.cn`.

## Step 1: Deploy the Multi-Protocol Data Hub {#gateway type=docker_deploy required=true config=devices/gateway.yaml}

Start the protocol integration and data services.

### Target {#gateway_local type=local config=devices/gateway.yaml default=true}

Deploy on the machine running SenseCraft Solution. BACnet/IP broadcast discovery may not work on Docker Desktop; enter BACnet addresses manually, or use the remote target.

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/#how-to-deploy-on-site).

![Connection architecture](gallery/architecture.svg)

1. Connect this machine to the controller network.
2. Keep the default web (8280) and MQTT (1883) ports, or pick unused ports in the deployment form.
3. The local target does not attach a serial device. For Modbus RTU, use a Modbus TCP / RS-485-to-Ethernet gateway or add a Compose override mapping `devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` and `group_add` with the host device's numeric GID (`stat -c '%g' /dev/ttyUSB0`), then recreate and keep production writes disabled until hardware validation is complete.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Max tag capacity, driver poll intervals, and northbound MQTT schema, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/#performance-and-measured-data).


| Symptom | Fix |
|---------|-----|
| Docker is not available | Start Docker Desktop or Docker Engine, then retry |
| Port 8280 or 1883 is busy | Choose other ports in the deployment form |
| Image download fails | Confirm the host can reach `sensecraft-missionpack.seeed.cn` and has at least 4 GB free |
| Health check stays pending | Run `docker logs missionpack-industrial-gateway` to see why |

### Target {#gateway_edge type=remote device_name="reComputer R1000 / R1100 / reTerminal DM" config=devices/gateway.yaml}

Deploy over SSH to a reComputer R1000 / R1100 or reTerminal DM on the controller network. reTerminal DM can be operated from its own touch display.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/#how-to-deploy-on-site).


![Connection architecture](gallery/architecture.svg)

1. Connect the device's Ethernet port to the controller network and note its IP address.
2. For Modbus RTU, use a Modbus TCP / RS-485-to-Ethernet gateway, or attach a USB-to-RS-485 adapter and add a Compose override (`devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` and `group_add` with `stat -c '%g' /dev/ttyUSB0`) then recreate; keep production writes disabled until hardware validation is complete.
3. Enter the device SSH address and credentials, then start deployment. (After deployment, configure TLS SANs for `<host>` and verify the certificate fingerprint per Troubleshooting below before opening the remote HTTPS console.)

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| SSH connection fails | Check the device IP, username, credentials, and SSH service |
| Registry cannot be reached | Confirm DNS and firewall access to `sensecraft-missionpack.seeed.cn` |
| Web console cannot be opened | Allow the web port through the device firewall, confirm the container is healthy, and for LAN/Tailscale access first disarm any active automatic control (switch to **Observe**) if switched to HVAC Predictive Control, inspect the running container's Compose project, working directory, and active config file (`docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.project.working_dir"}} {{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack-industrial-gateway`), edit `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES` in the active Compose override/file, pass every comma-separated file from `config_files` as a separate `-f` in original order, verify with `docker compose --project-directory <dir> -p <project> -f ... config -q`, and recreate (`up -d`) (preserving any custom `MISSIONPACK_HTTP_PORT`, `TZ`, or bridge `MISSIONPACK_MQTT_PORT` passed via shell env; in host-network mode the MQTT port is read from saved broker config), then verify control/safety settings before re-enabling writes |
| Upgrading from `v1.6.8` | Follow the fenced **Upgrading from `v1.6.8`** procedure below before replacing the container |
| First-run setup blocked (403) | When accessing from a non-loopback address (including LAN/Tailscale or `localhost` via Docker bridge forwarding), generate a one-time commissioning link on the deployment host using the exact scheme, host, port, and `/console/` base path your browser connects to (e.g. `https://localhost:8280/console/` or `https://192.168.1.100:8280/console/`), then open the generated link within 10 minutes: `docker exec missionpack-industrial-gateway python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| BACnet discovery returns no devices | Select the interface on the BACnet subnet and check that broadcasts are not blocked |

### Upgrading from `v1.6.8`

(Requires `Bash 4+`, `Python 3.6+`, `Docker Compose v2.24.4+` with `config --format json` and `!override`.) Before replacing the `v1.6.8` container: disarm any active automatic control (switch to **Observe**) and disable production point `write_enabled` plus remote MQTT command permissions before snapshotting, pre-pull `v1.8.1` and `alpine:3.20` (restore helper), pre-validate the full ordered `NEW_COMPOSE_FILE` + override `-f` stack (`config -q` and the Python check below) before stopping the running service, capture Compose metadata (all ordered `COMPOSE_FILES`), `DATA_VOL`, `NETWORK_MODE`, `NET_NAMES`, `CMD_JSON`, `EP_JSON`, `DEV_JSON`, `GRP_JSON`, and shell-quoted port/TZ settings (both `.Config.Env` for host mode and `.HostConfig.PortBindings` for bridge mode), back up every active Compose file (`*.bak.$TS`), stop `missionpack-industrial-gateway`, and snapshot `/var/lib/missionpack`:

```bash
TS="$(date +%Y%m%d%H%M%S)" && OLD_IMG="$(docker inspect -f '{{.Config.Image}}' missionpack-industrial-gateway)" && COMPOSE_PROJECT="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' missionpack-industrial-gateway)" && COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack-industrial-gateway)" && COMPOSE_FILES="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack-industrial-gateway)" && DATA_VOL="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/missionpack"}}{{.Name}}{{end}}{{end}}' missionpack-industrial-gateway)" && NETWORK_MODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' missionpack-industrial-gateway)" && PORT_BINDINGS="$(docker inspect -f '{{json .HostConfig.PortBindings}}' missionpack-industrial-gateway)" && NET_NAMES="$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' missionpack-industrial-gateway)" && CMD_JSON="$(docker inspect -f '{{json .Config.Cmd}}' missionpack-industrial-gateway)" && EP_JSON="$(docker inspect -f '{{json .Config.Entrypoint}}' missionpack-industrial-gateway)" && IMG_CMD="$(docker image inspect -f '{{json .Config.Cmd}}' "$OLD_IMG")" && IMG_EP="$(docker image inspect -f '{{json .Config.Entrypoint}}' "$OLD_IMG")" && DEV_JSON="$(docker inspect -f '{{json .HostConfig.Devices}}' missionpack-industrial-gateway)" && GRP_JSON="$(docker inspect -f '{{json .HostConfig.GroupAdd}}' missionpack-industrial-gateway)" && MOUNTS_JSON="$(docker inspect -f '{{json .Mounts}}' missionpack-industrial-gateway)" && ENV_JSON="$(docker inspect -f '{{json .Config.Env}}' missionpack-industrial-gateway)" && HP="$(docker inspect -f '{{with index .HostConfig.PortBindings "8280/tcp"}}{{(index . 0).HostPort}}{{end}}' missionpack-industrial-gateway)" && MP="$(docker inspect -f '{{with index .HostConfig.PortBindings "1883/tcp"}}{{(index . 0).HostPort}}{{end}}' missionpack-industrial-gateway)" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_FILES" && test -n "$DATA_VOL" && test -n "$NETWORK_MODE" && printf '%s' "$ENV_JSON" | python3 -c "import json,os,sys; vs=[l.split('=',1)[1] for l in (json.load(sys.stdin) or []) if l.startswith('MISSIONPACK_DATA_DIR=')]; sys.exit(0 if all(v=='' or (v.startswith('/') and ('/'+os.path.normpath(v).lstrip('/'))=='/var/lib/missionpack') for v in vs) else 'unsupported MISSIONPACK_DATA_DIR')" && cd "$COMPOSE_DIR" && BACKUP_DIR="$COMPOSE_DIR/gw-data.bak.$TS" && ! test -e "./gw-env.$TS" && ! test -L "./gw-env.$TS" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./gw-env.$TS" && (IFS=','; for f in $COMPOSE_FILES; do test -f "$f" && ! test -e "$f.bak.$TS" && ! test -L "$f.bak.$TS" && cp -pL "$f" "$f.bak.$TS" && test -f "$f.bak.$TS" && ! test -L "$f.bak.$TS" || exit 1; done) && (umask 077 && printf 'TS=%q\nOLD_IMG=%q\nCOMPOSE_PROJECT=%q\nCOMPOSE_DIR=%q\nCOMPOSE_FILES=%q\nDATA_VOL=%q\nBACKUP_DIR=%q\nNETWORK_MODE=%q\nexport NET_NAMES=%q\nexport PORT_BINDINGS=%q\nexport CMD_JSON=%q\nexport EP_JSON=%q\nexport IMG_CMD=%q\nexport IMG_EP=%q\nexport DEV_JSON=%q\nexport GRP_JSON=%q\nexport MOUNTS_JSON=%q\n' "$TS" "$OLD_IMG" "$COMPOSE_PROJECT" "$COMPOSE_DIR" "$COMPOSE_FILES" "$DATA_VOL" "$BACKUP_DIR" "$NETWORK_MODE" "$NET_NAMES" "$PORT_BINDINGS" "$CMD_JSON" "$EP_JSON" "$IMG_CMD" "$IMG_EP" "$DEV_JSON" "$GRP_JSON" "$MOUNTS_JSON" >> "./gw-env.$TS" && printf '%s' "$ENV_JSON" | HP="$HP" MP="$MP" python3 -c "import json,os,shlex,sys; env=dict(l.split('=',1) for l in (json.load(sys.stdin) or []) if '=' in l); [print(f'export {k}={shlex.quote(env[k])}\nexport OLD_{k}={shlex.quote(env[k])}') for k in ('MISSIONPACK_HTTP_PORT','MISSIONPACK_MQTT_PORT','TZ') if k in env]; hp=os.environ.get('HP') or env.get('MISSIONPACK_HTTP_PORT') or '8280'; mp=os.environ.get('MP') or env.get('MISSIONPACK_MQTT_PORT') or '1883'; print(f'export OLD_MISSIONPACK_HTTP_PORT={shlex.quote(hp)}\nexport OLD_MISSIONPACK_MQTT_PORT={shlex.quote(mp)}'); os.environ.get('HP') and print(f'export MISSIONPACK_HTTP_PORT={shlex.quote(hp)}'); os.environ.get('MP') and print(f'export MISSIONPACK_MQTT_PORT={shlex.quote(mp)}')" >> "./gw-env.$TS") && docker pull sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 && (docker image inspect alpine:3.20 >/dev/null 2>&1 || docker pull alpine:3.20)
```

Before stopping `missionpack-industrial-gateway`, place the matching `v1.8.1` `docker-compose.yml` (bridge) or `docker-compose.host.yml` (host-network) in `"$COMPOSE_DIR"`, set `NEW_COMPOSE_FILE`, and run the standalone preflight validator (`config -q` + Python checks). For **manual cutover**, keep `APP_REPLACE=0` (default) so preflight uses your saved `COMPOSE_PROJECT`, `COMPOSE_DIR`, and ordered override `-f` files; for **SenseCraft app-managed replacement** (which deploys **only** the single packaged Compose file matching the selected target — `assets/docker/docker-compose.yml` for `APP_TARGET=bridge` or `assets/docker/docker-compose.host.yml` for `APP_TARGET=host` — under `APP_PROJECT=multi_protocol_gateway` with the exact SenseCraft form values `APP_HTTP_PORT`, `APP_MQTT_PORT`, and `APP_TZ`, dropping legacy `-f` overrides), set `NEW_COMPOSE_FILE` to that target's packaged file and run with `APP_REPLACE=1 APP_TARGET=bridge|host APP_PROJECT=multi_protocol_gateway APP_DIR="<app_compose_dir>" APP_HTTP_PORT="<form_http_port>" APP_MQTT_PORT="<form_mqtt_port>" APP_TZ="<form_tz>"` (defaults `8280`, `1883`, `Asia/Shanghai`) so preflight overrides the saved env with the actual app inputs (use SenseCraft replacement only if that check passes):

```bash
(set -a && test -n "$TS" && test -f "./gw-env.$TS" && ! test -L "./gw-env.$TS" && . "./gw-env.$TS" && set +a && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "$DATA_VOL" && test -n "$NEW_COMPOSE_FILE" && test -f "$NEW_COMPOSE_FILE" && if [ "${APP_REPLACE:-0}" = "1" ]; then test "${APP_TARGET:-}" = "bridge" -o "${APP_TARGET:-}" = "host" && TGT_DIR="${APP_DIR:-$COMPOSE_DIR}" && TGT_PROJ="${APP_PROJECT:-multi_protocol_gateway}" && PKG_SHA="$(if [ "$APP_TARGET" = "host" ]; then echo 14bc32354ea0ff497b9d6b01c0291d338a65a8b77e31f0b93e2394a55af56da8; else echo 6978338a75e500a987cfea1336f3f5403ad7efe2266a2cfe39d81a21b6549831; fi)" && python3 -c "import hashlib,sys; sys.exit(0 if hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()==sys.argv[2] else 1)" "$NEW_COMPOSE_FILE" "$PKG_SHA" && export MISSIONPACK_HTTP_PORT="${APP_HTTP_PORT:-8280}" MISSIONPACK_MQTT_PORT="${APP_MQTT_PORT:-1883}" TZ="${APP_TZ:-Asia/Shanghai}" && set -- -f "$NEW_COMPOSE_FILE"; else TGT_DIR="$COMPOSE_DIR" && TGT_PROJ="$COMPOSE_PROJECT" && IFS=',' && first=0 && set -- && for f in $COMPOSE_FILES; do if [ "$first" -eq 0 ]; then first=1 && set -- -f "$NEW_COMPOSE_FILE"; else set -- "$@" -f "$f"; fi; done; fi && docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config --format json)" && printf '%s' "$CFG_JSON" | DATA_VOL="$DATA_VOL" NETWORK_MODE="$NETWORK_MODE" PORT_BINDINGS="$PORT_BINDINGS" python3 -c "import json,os,sys
def req(ok,msg='check failed'):
  if not ok: sys.exit(msg)
def canon(p): return '/'+os.path.normpath(str(p)).lstrip('/')
c=json.load(sys.stdin); s=c['services']['gateway']; vi=c['services']['volume-init']
req(s['image']=='sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1' and vi['image']=='sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1', 'image mismatch')
req(s.get('command') is None and s.get('entrypoint') is None, 'command/entrypoint override')
env=s.get('environment',{})
req(env.get('MISSIONPACK_DATA_DIR') in (None,'') or (isinstance(env.get('MISSIONPACK_DATA_DIR'),str) and env['MISSIONPACK_DATA_DIR'].startswith('/') and canon(env['MISSIONPACK_DATA_DIR'])=='/var/lib/missionpack'), 'MISSIONPACK_DATA_DIR mismatch')
req(env.get('MISSIONPACK_SOLUTION_PROFILE')=='data-hub', 'profile mismatch')
m=[x for x in s['volumes'] if canon(x['target'])=='/var/lib/missionpack'][0]
vm=[x for x in vi['volumes'] if canon(x['target'])=='/var/lib/missionpack'][0]
req(m.get('type') in ('bind','volume') and vm.get('type') in ('bind','volume') and not m.get('read_only') and not vm.get('read_only') and not m.get('volume',{}).get('subpath') and not vm.get('volume',{}).get('subpath'), 'mount type/ro/subpath')
v=m['source'] if m['type']=='bind' else c['volumes'][m['source']]['name']
vv=vm['source'] if vm['type']=='bind' else c['volumes'][vm['source']]['name']
req(v==os.environ['DATA_VOL'] and vv==os.environ['DATA_VOL'], 'data volume mismatch')
exp_sub={(canon(x['Destination']),x['Type'],(x.get('Name') if x['Type']=='volume' else os.path.realpath(x.get('Source') or '')),not x.get('RW',True)) for x in (json.loads(os.environ.get('MOUNTS_JSON') or 'null') or []) if canon(x['Destination']).startswith('/var/lib/missionpack/')}
act_sub={(canon(x['target']),x['type'],(c['volumes'][x['source']]['name'] if x['type']=='volume' else os.path.realpath(x['source'])),bool(x.get('read_only'))) for svc in (s,vi) for x in svc['volumes'] if canon(x['target']).startswith('/var/lib/missionpack/')}
act_tmpfs=[t for svc in (s,vi) for t in (svc.get('tmpfs') or []) if (canon(str(t).split(':')[0])=='/var/lib/missionpack' or canon(str(t).split(':')[0]).startswith('/var/lib/missionpack/'))]
req(not exp_sub and not act_sub and not act_tmpfs, f'nested data/tmpfs mounts unsupported: {exp_sub} / {act_sub} / {act_tmpfs}')
exp_devs={(d['PathOnHost'],d['PathInContainer'],d.get('CgroupPermissions') or 'rwm') for d in (json.loads(os.environ.get('DEV_JSON') or 'null') or [])}
act_devs={(d['source'],d['target'],d.get('permissions') or 'rwm') if isinstance(d,dict) else (lambda p:(p[0],p[1] if len(p)>1 else p[0],p[2] if len(p)>2 else 'rwm'))(d.split(':')) for d in (s.get('devices') or [])}
req(exp_devs==act_devs, f'devices {act_devs} != {exp_devs}')
exp_grps=set(str(g) for g in (json.loads(os.environ.get('GRP_JSON') or 'null') or []))
act_grps=set(str(g) for g in (s.get('group_add') or []))
req(exp_grps==act_grps, f'group_add {act_grps} != {exp_grps}')
nm=os.environ.get('NETWORK_MODE') or ''
exp_nets=set(filter(None,(os.environ.get('NET_NAMES') or '').splitlines()))
act_nets={c['networks'][k]['name'] for k in (s.get('networks') or {'default':None}) if k in c.get('networks',{})}
pb=(json.loads(os.environ.get('PORT_BINDINGS') or '{}') or {})
exp={(b.get('HostIp') or '0.0.0.0', str(b['HostPort']), int(k.split('/')[0]), (k.split('/')[1] if '/' in k else 'tcp')) for k,bs in pb.items() if bs for b in bs}
act={(p.get('host_ip') or '0.0.0.0', str(p.get('published')), int(p.get('target')), p.get('protocol') or 'tcp') for p in s.get('ports',[])}
def legacy_http():
  cmd,icmd=json.loads(os.environ['CMD_JSON']),json.loads(os.environ['IMG_CMD'])
  ep,iep=json.loads(os.environ['EP_JSON']),json.loads(os.environ['IMG_EP'])
  if ep!=iep: return None
  if cmd==icmd: return os.environ['OLD_MISSIONPACK_HTTP_PORT']
  if isinstance(cmd,list) and len(cmd)==8 and cmd[:7]==['python','-m','uvicorn','app_server.main:app','--host','0.0.0.0','--port'] and str(cmd[7]).isdigit():
    return str(cmd[7])
  return None
req((s.get('network_mode')=='host' and not act and legacy_http()==str(env.get('MISSIONPACK_HTTP_PORT') or '8280') and str(env.get('MISSIONPACK_MQTT_PORT') or '1883')==os.environ['OLD_MISSIONPACK_MQTT_PORT']) if nm=='host' else ((s.get('network_mode')==nm if (nm=='bridge' or nm.startswith('container:')) else (s.get('network_mode') is None and act_nets==exp_nets)) and exp==act), 'network/ports mismatch')" && (if [ "${APP_REPLACE:-0}" != "1" ]; then V181_CFG_SHA="$(printf '%s' "$CFG_JSON" | python3 -c "import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())")" && (umask 077 && printf 'V181_CFG_SHA=%q\n' "$V181_CFG_SHA" >> "./gw-env.$TS"); fi))
```

Only after preflight passes, verify `$BACKUP_DIR` and `${BACKUP_DIR}.tmp` do not exist (if a failed attempt left `${BACKUP_DIR}.tmp`, remove or move it aside first), then stop `missionpack-industrial-gateway` and snapshot `/var/lib/missionpack`:

```bash
! test -e "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && ! test -e "${BACKUP_DIR}.tmp" && ! test -L "${BACKUP_DIR}.tmp" && docker stop -t 30 missionpack-industrial-gateway && mkdir -m 0700 "${BACKUP_DIR}.tmp" && docker cp missionpack-industrial-gateway:/var/lib/missionpack/. "${BACKUP_DIR}.tmp/" && test -n "$(find "${BACKUP_DIR}.tmp" -type f -size +0c -print -quit)" && ! test -e "${BACKUP_DIR}.tmp/.snapshot-ok" && ! test -L "${BACKUP_DIR}.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "${BACKUP_DIR}.tmp/.snapshot-ok" && mv "${BACKUP_DIR}.tmp" "$BACKUP_DIR" && ls -lhR "$BACKUP_DIR"
```

Before starting **either** a manual cutover or a SenseCraft app-managed replacement, verify the completed backup directory and `.snapshot-ok` marker:

```bash
test -d "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && test -f "$BACKUP_DIR/.snapshot-ok" && ! test -L "$BACKUP_DIR/.snapshot-ok" && test -n "$(find "$BACKUP_DIR" -type f -size +0c -print -quit)"
```

When deploying `v1.8.1` manually (in a fresh shell, first `cd` to `<compose_dir>` and set `TS=<ts>` from the `gw-env.<ts>` filename), re-run the ordered-`-f` preflight validation above, re-verify the completed backup, write a permission-restricted durable snapshot file (`docker-compose.v181.$TS.json`), and start (use SenseCraft app-managed replacement only after the standalone backup check above passes and the `APP_REPLACE=1` preflight passed with the selected target's packaged Compose file and exact SenseCraft form values (`APP_HTTP_PORT`, `APP_MQTT_PORT`, `APP_TZ`)):

```bash
(set -a && test -n "$TS" && test -f "./gw-env.$TS" && ! test -L "./gw-env.$TS" && . "./gw-env.$TS" && set +a && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "$NEW_COMPOSE_FILE" && test -f "$NEW_COMPOSE_FILE" && test -n "$V181_CFG_SHA" && test -d "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && test -f "$BACKUP_DIR/.snapshot-ok" && ! test -L "$BACKUP_DIR/.snapshot-ok" && test -n "$(find "$BACKUP_DIR" -type f -size +0c -print -quit)" && IFS=',' && first=0 && set -- && for f in $COMPOSE_FILES; do if [ "$first" -eq 0 ]; then first=1 && set -- -f "$NEW_COMPOSE_FILE"; else set -- "$@" -f "$f"; fi; done && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json)" && printf '%s' "$CFG_JSON" | V181_CFG_SHA="$V181_CFG_SHA" python3 -c "import hashlib,os,sys; sys.exit(0 if hashlib.sha256(sys.stdin.buffer.read()).hexdigest()==os.environ['V181_CFG_SHA'] else 'config changed since preflight')" && (umask 077 && ! test -d "$COMPOSE_DIR/docker-compose.v181.$TS.json" && ! test -L "$COMPOSE_DIR/docker-compose.v181.$TS.json" && TMP_V181="$(mktemp "$COMPOSE_DIR/.v181.$TS.XXXXXX")" && printf '%s' "$CFG_JSON" > "$TMP_V181" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_V181" "$COMPOSE_DIR/docker-compose.v181.$TS.json" && test -f "$COMPOSE_DIR/docker-compose.v181.$TS.json") && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" -f "$COMPOSE_DIR/docker-compose.v181.$TS.json" up -d)
```

If replacement fails (in a fresh shell, first `cd` to `<compose_dir>` and set `TS=<ts>` from the `gw-env.<ts>` filename): resolve the active Compose volume key (`VOL_KEY`), write `docker-compose.restore.${RETRY_TS}.yml` with `!override` (retaining the original `"$DATA_VOL"` untouched), validate the rendered rollback stack (`config -q` + Python checks) **before** creating/populating `"$RESTORE_VOL"`, then create `"$RESTORE_VOL"`, restore `"$BACKUP_DIR"`, stop/remove any broken container, restart the previous `*.bak.$TS` Compose files with `-f "$RESTORE_OVR"` (keep `-f "$RESTORE_OVR"` for future operations on this rolled-back stack), and verify the previous `http://` client connection and confirm production `write_enabled` and remote MQTT command permissions remain disabled until post-rollback checks finish:

```bash
(set -a && test -n "$TS" && test -f "./gw-env.$TS" && ! test -L "./gw-env.$TS" && . "./gw-env.$TS" && set +a && RETRY_TS="$(date +%Y%m%d%H%M%S)-$$" && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "$DATA_VOL" && test -d "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && test -f "$BACKUP_DIR/.snapshot-ok" && ! test -L "$BACKUP_DIR/.snapshot-ok" && test -n "$(find "$BACKUP_DIR" -type f -size +0c -print -quit)" && docker info >/dev/null && RESTORE_VOL="${DATA_VOL}_restore_${RETRY_TS}" && ! docker volume inspect "$RESTORE_VOL" >/dev/null 2>&1 && RESTORE_OVR="${COMPOSE_DIR}/docker-compose.restore.${RETRY_TS}.yml" && IFS=',' && set -- && for f in $COMPOSE_FILES; do test -f "$f.bak.$TS" && ! test -L "$f.bak.$TS" || exit 1; set -- "$@" -f "$f.bak.$TS"; done && VOL_KEY="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json | python3 -c "import json,sys; c=json.load(sys.stdin); s=c['services']['gateway']; m=[x for x in s['volumes'] if x['target']=='/var/lib/missionpack' and x['type']=='volume'][0]; print(m['source'])")" && test -n "$VOL_KEY" && ! test -e "$RESTORE_OVR" && ! test -L "$RESTORE_OVR" && TMP_OVR="$(mktemp "${COMPOSE_DIR}/.restore.${RETRY_TS}.XXXXXX")" && printf 'volumes:\n  %s: !override\n    external: true\n    name: %s\n' "$VOL_KEY" "$RESTORE_VOL" > "$TMP_OVR" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_OVR" "$RESTORE_OVR" && test -f "$RESTORE_OVR" && set -- "$@" -f "$RESTORE_OVR" && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json)" && printf '%s' "$CFG_JSON" | RESTORE_VOL="$RESTORE_VOL" NETWORK_MODE="$NETWORK_MODE" PORT_BINDINGS="$PORT_BINDINGS" python3 -c "import json,os,sys
def req(ok,msg='check failed'):
  if not ok: sys.exit(msg)
c=json.load(sys.stdin); s=c['services']['gateway']; vi=c['services']['volume-init']
req(s['image']==os.environ['OLD_IMG'], 'image mismatch')
eff_ep=s.get('entrypoint') if s.get('entrypoint') is not None else json.loads(os.environ['IMG_EP'])
eff_cmd=s.get('command') if s.get('command') is not None else (None if (s.get('entrypoint') is not None and len(s.get('entrypoint'))>0) else json.loads(os.environ['IMG_CMD']))
req(eff_cmd==json.loads(os.environ['CMD_JSON']) and eff_ep==json.loads(os.environ['EP_JSON']), 'cmd/ep mismatch')
exp_devs={(d['PathOnHost'],d['PathInContainer'],d.get('CgroupPermissions') or 'rwm') for d in (json.loads(os.environ.get('DEV_JSON') or 'null') or [])}
act_devs={(d['source'],d['target'],d.get('permissions') or 'rwm') if isinstance(d,dict) else (lambda p:(p[0],p[1] if len(p)>1 else p[0],p[2] if len(p)>2 else 'rwm'))(d.split(':')) for d in (s.get('devices') or [])}
req(exp_devs==act_devs, f'devices {act_devs} != {exp_devs}')
exp_grps=set(str(g) for g in (json.loads(os.environ.get('GRP_JSON') or 'null') or []))
act_grps=set(str(g) for g in (s.get('group_add') or []))
req(exp_grps==act_grps, f'group_add {act_grps} != {exp_grps}')
def canon(p): return '/'+os.path.normpath(str(p)).lstrip('/')
m=[x for x in s['volumes'] if canon(x['target'])=='/var/lib/missionpack'][0]
vm=[x for x in vi['volumes'] if canon(x['target'])=='/var/lib/missionpack'][0]
req(m.get('type')=='volume' and vm.get('type')=='volume' and not m.get('read_only') and not vm.get('read_only') and not m.get('volume',{}).get('subpath') and not vm.get('volume',{}).get('subpath') and c['volumes'][m['source']]['name']==os.environ['RESTORE_VOL'] and c['volumes'][vm['source']]['name']==os.environ['RESTORE_VOL'], 'restore volume mismatch')
exp_sub={canon(x['Destination']) for x in (json.loads(os.environ.get('MOUNTS_JSON') or 'null') or []) if canon(x['Destination']).startswith('/var/lib/missionpack/')}
act_sub={canon(x['target']) for svc in (s,vi) for x in svc['volumes'] if canon(x['target']).startswith('/var/lib/missionpack/')}
act_tmpfs=[t for svc in (s,vi) for t in (svc.get('tmpfs') or []) if (canon(str(t).split(':')[0])=='/var/lib/missionpack' or canon(str(t).split(':')[0]).startswith('/var/lib/missionpack/'))]
req(not exp_sub and not act_sub and not act_tmpfs, f'nested data/tmpfs mounts unsupported in rollback: {exp_sub} / {act_sub} / {act_tmpfs}')
nm=os.environ.get('NETWORK_MODE') or ''
exp_nets=set(filter(None,(os.environ.get('NET_NAMES') or '').splitlines()))
act_nets={c['networks'][k]['name'] for k in (s.get('networks') or {'default':None}) if k in c.get('networks',{})}
env=s.get('environment',{})
req(env.get('MISSIONPACK_DATA_DIR') in (None,'') or (isinstance(env.get('MISSIONPACK_DATA_DIR'),str) and env['MISSIONPACK_DATA_DIR'].startswith('/') and canon(env['MISSIONPACK_DATA_DIR'])=='/var/lib/missionpack'), 'MISSIONPACK_DATA_DIR mismatch')
pb=(json.loads(os.environ.get('PORT_BINDINGS') or '{}') or {})
exp={(b.get('HostIp') or '0.0.0.0', str(b['HostPort']), int(k.split('/')[0]), (k.split('/')[1] if '/' in k else 'tcp')) for k,bs in pb.items() if bs for b in bs}
act={(p.get('host_ip') or '0.0.0.0', str(p.get('published')), int(p.get('target')), p.get('protocol') or 'tcp') for p in s.get('ports',[])}
req((s.get('network_mode')=='host' and not act and str(env.get('MISSIONPACK_HTTP_PORT') or '8280')==os.environ['OLD_MISSIONPACK_HTTP_PORT'] and str(env.get('MISSIONPACK_MQTT_PORT') or '1883')==os.environ['OLD_MISSIONPACK_MQTT_PORT']) if nm=='host' else ((s.get('network_mode')==nm if (nm=='bridge' or nm.startswith('container:')) else (s.get('network_mode') is None and act_nets==exp_nets)) and exp==act), 'network/ports mismatch')" && docker volume create "$RESTORE_VOL" && docker run --rm -v "${RESTORE_VOL}:/dst" -v "${BACKUP_DIR}:/src:ro" alpine:3.20 sh -c 'cp -a /src/. /dst/ && rm -f /dst/.snapshot-ok && chown -R 10001:10001 /dst && test -n "$(ls -A /dst)"' && (if docker ps -a --format '{{.Names}}' | grep -qx missionpack-industrial-gateway; then docker stop -t 30 missionpack-industrial-gateway && docker rm missionpack-industrial-gateway; fi) && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" up -d)
```

After `v1.8.1` starts: configure `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES` (see Troubleshooting above), verify the fingerprint (`docker exec missionpack-industrial-gateway python -m app_server.cli.tls status --fingerprint`), export the active public cert into client trust stores (`! test -d ./gateway.crt && ! test -L ./gateway.crt && TMP_CRT="$(mktemp ./.gateway.crt.XXXXXX)" && docker exec missionpack-industrial-gateway python -c "from pathlib import Path; from app_server.security.tls_material import load_active_bundle; print(Path(load_active_bundle().cert_path).read_text())" > "$TMP_CRT" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_CRT" ./gateway.crt && test -f ./gateway.crt`), update `http://` URLs to `https://`, and if using prediction switch back to **HVAC Predictive Control** under **System Management → Workspace Mode** (when no saved workspace profile exists, `v1.8.1` defaults to **Data Hub** with prediction disabled; a saved workspace selection takes precedence) and verify control/safety settings, `write_enabled`, and MQTT command permissions remain disabled until post-upgrade verification finishes before re-enabling writes.

## Step 2: Configure Unified Access and Data Service {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

Open the web console, create an administrator, and connect the first controller.

1. For remote/LAN access, configure TLS SANs and verify the fingerprint first (see Troubleshooting above), then open `https://<host>:<port>` and create the admin account (see Troubleshooting if `403`).
2. Open **Access**, click **Add**, choose OPC UA, Modbus, BACnet/IP, or MQTT, and configure the controller.
3. Run discovery and confirm only the points you need; add points manually when discovery is unavailable or incomplete.
4. Open **Points** and check live values and quality before granting write access.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/#how-to-deploy-on-site).


The service from Step 1 is healthy.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| First-run setup returns `403` | When accessing from a non-loopback address (including LAN/Tailscale or `localhost` via Docker bridge forwarding), generate a one-time link on the host using the exact URL and port your browser uses and open it within 10 minutes: `docker exec missionpack-industrial-gateway python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| Certificate prompt on first visit | Verify the SHA-256 fingerprint on the deployment host (`docker exec missionpack-industrial-gateway python -m app_server.cli.tls status --fingerprint`) and export the active public cert to trust it (`! test -d ./gateway.crt && ! test -L ./gateway.crt && TMP_CRT="$(mktemp ./.gateway.crt.XXXXXX)" && docker exec missionpack-industrial-gateway python -c "from pathlib import Path; from app_server.security.tls_material import load_active_bundle; print(Path(load_active_bundle().cert_path).read_text())" > "$TMP_CRT" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_CRT" ./gateway.crt && test -f ./gateway.crt`, see **Upgrading from `v1.6.8`** above for details) |
| The page does not load | Wait for Step 1 to report healthy, then check the web port |
| A discovered point is missing | Add the point manually and verify its protocol address |
| A control command is rejected | Check point write permission, data quality, safety rules, and the command receipt |
| MQTT control is unavailable | Enable TLS and configure a control identity; plaintext mode is telemetry-only |

### Deployment Complete

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/)

#### Next steps

- Open **Northbound Data Service** to configure the embedded MQTT broker and review point, presence, command, and receipt topics.
- For prediction, switch to **HVAC Predictive Control** under **System Management → Workspace Mode** first, then open **Prediction Control** to import CSV data and configure input/output points.

## Step 3: Publish Northbound and Verify Store-and-Forward {#northbound type=manual required=false}

Send gateway data to an external or cloud MQTT broker. During a broker outage data is buffered locally and replayed in order after reconnect. Skip this step if the embedded broker from Step 2 is the only consumer.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/industrial-protocol-gateway/#how-to-deploy-on-site).


- The administrator account from Step 2.
- A reachable external MQTT broker and its CA certificate. TLS 1.2 or newer is required; plaintext is refused in production.
- Configure and start through the management API: `PUT /system/northbound-publish/config` (broker address, topic prefix, buffer limits, TLS material), then `POST /system/northbound-publish/start`.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| `/system/northbound-publish/status` returns 404 | Confirm the running image is `v1.8.1` (`missionpack-knn:v1.8.1` includes northbound MQTT publish) |
| Start fails with a transport error | Supply TLS material; plaintext is refused in production |
| Status reports running but not connected | Check broker reachability, credentials, and that the CA certificate matches the broker certificate |
| `queued_bytes` grows and never drains | The link is still down, or the buffer is full and old data is being dropped; check `dropped` and `oldest_age_seconds` |
| Messages are missing at the cloud after a broker restart | Use a persistent broker and a durable subscriber session |

### Deployment Complete

#### Quick verification

1. `GET /system/northbound-publish/status` reports running and connected.
2. A cloud subscriber on `<prefix>/{gateway}/telemetry` receives messages with `message_id`, `gateway_id`, and `samples`.
3. Stop the broker; `northbound.spool.queued` in `/system/runtime-metrics` grows.
4. Restart the broker; `northbound.spool.queued` returns to 0 and `dropped` has not increased.
5. The `<prefix>/{gateway}/status` topic is back to online.

#### Running the capacity soak

Clone the upstream repository onto the target device and run:

```
uv run python scripts/r14_capacity_soak.py --profile release \
  --evidence-root log/r14-capacity-evidence --run-id "release-$(date -u +%Y%m%dT%H%M%SZ)"
```

The `release` profile runs for 24 h; `capacity-smoke` runs for 180 s. A run passes when `verdict.json` reports `passed=true`.

#### Next steps

1. Set the buffer limits from your longest expected outage.
2. Deduplicate on `message_id` in the cloud consumer; replayed messages can repeat.
3. Alert on `northbound.spool.dropped` and `oldest_age_seconds`.

#### Protocol Release Status

| Protocol | Current boundary |
|----------|------------------|
| OPC UA | Source configuration, browse/manual points, live reads, and controlled writes |
| Modbus TCP | Manual points, unit scan, live reads, and controlled writes |
| BACnet/IP | Who-Is discovery, manual points, ReadProperty, and WriteProperty with priority and Null relinquish. COV subscription, BBMD/Foreign-Device registration, and MS-TP are **not** supported |
| MQTT source | Explicit topic mappings and bounded topic observation |
| Modbus RTU/RS-485 | Requires a Compose override mapping `/dev/ttyUSB0` and its numeric host GID (`group_add`) — or a Modbus TCP / RS-485-to-Ethernet gateway — and USB hardware validation |
| Northbound MQTT publish | Batched telemetry, health and status, heartbeat, outage buffering and ordered replay (included in `v1.8.1`) |
| Northbound topic contract | MissionPack v1 topics; Sparkplug B is not supported |
