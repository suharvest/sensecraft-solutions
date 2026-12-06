## Preset: Standard Deployment {#default}

Deploy the HVAC setpoint prediction and control service, connect an Eastron SDM630 energy meter, and commission in observe mode. Perform Auto write/readback and deliberate fault-injection rollback tests on an isolated test controller or simulator and obtain site-engineer sign-off on Output Policy limits before enabling writes on your plant.

- **Devices:** reComputer R1100 or any Docker host; Eastron SDM630 energy meter (Modbus TCP or RS-485); HVAC controller (OPC UA, Modbus or BACnet/IP) — or for a dry run, start the upstream `Solution_HVAC_SmartControl` `tests/simulators/` (OPC UA `4842`, Modbus TCP SDM630 `5502`, BACnet/IP `47809`) listening on a container-reachable interface (e.g., `--host 0.0.0.0`) and point the console to your host's LAN IP (the shipped `docker-compose.yml` does not configure `extra_hosts: ["host.docker.internal:host-gateway"]` on Linux unless added via an override). Full commissioning (meter display comparison, PLC rate-limit/interlock verification, and isolated Modbus rollback) still requires real equipment or a dedicated Modbus target.
- **Software:** Docker Engine 20.10+, about 1 GB free disk, host port 8280 free.
- **Data:** at least one week of historical operation exported as CSV (from Excel if needed).
- **Limits:** this is not a safety-certified control system; the plant's own interlocks and safety controls stay in effect. In the web console, configure each writable point's Output Policy (`write_enabled`, min/max bounds / allowlist), verify any plant-required rate limits and interlocks in the controller/PLC itself, and record site-engineer sign-off before enabling `write_enabled` on any production point (authenticated manual commands can still write while prediction remains in **Observe**). No energy-saving figure is provided.

## Step 1: Deploy the HVAC Control Service {#hvac type=docker_deploy required=true config=devices/deploy.yaml}

Deploy the prediction and control service container; live controller, meter, control-mode, safety, and alarm settings are configured and verified in the web console (Step 2) before enabling writes.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#how-to-deploy-on-site).


- The meter's transport and unit id; the controller endpoint (OPC UA, Modbus, or BACnet/IP) to configure in the web console (Step 2) — the `v1.8.1` production image excludes the built-in simulator, so use a reachable controller or a separately started simulator.
- Keep `write_enabled` disabled on all production points (and leave prediction in **Observe**) until you configure and verify controller, meter, Output Policy bounds, PLC rate limits/interlocks, readback, and site-engineer sign-off in the web console (Step 2) — authenticated manual commands can write as soon as `write_enabled` is enabled, even in **Observe**.
- **Upgrading from `v1.7.0`:** (Requires `Bash 4+`, `Python 3.6+`, `Docker Compose v2.24.4+` with `config --format json` and `!override`.) In `v1.7.0`, `/var/lib/missionpack` lived inside the container and replacement removes the old container before starting `v1.8.1`, while MissionPack preserves saved run intent (`Auto`) across restarts. Before running Step 1 replacement: (1) open the `v1.7.0` console, stop automatic control / switch to **Observe** mode, and disable `write_enabled` on all production points; (2) pre-pull `v1.8.1` (`docker pull sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1`), record the active Compose project, directory, all ordered config files, `DATA_DIR` (`$COMPOSE_DIR/data`), `NETWORK_MODE`, `NET_NAMES`, `PORT_BINDINGS`, `DEV_JSON`, `GRP_JSON`, `TZ`, and `MISSIONPACK_TLS_*` env vars into `./upgrade-env.$TS`, back up every active Compose file (`*.bak.$TS`):
  ```bash
  TS="$(date +%Y%m%d%H%M%S)" && OLD_IMG="$(docker inspect -f '{{.Config.Image}}' missionpack_knn)" && case "$OLD_IMG" in *:v1.7.0) ;; *) echo "expected v1.7.0, got $OLD_IMG" >&2; exit 1;; esac && COMPOSE_PROJECT="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' missionpack_knn)" && COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack_knn)" && COMPOSE_FILES="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack_knn)" && NETWORK_MODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' missionpack_knn)" && PORT_BINDINGS="$(docker inspect -f '{{json .HostConfig.PortBindings}}' missionpack_knn)" && NET_NAMES="$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' missionpack_knn)" && DEV_JSON="$(docker inspect -f '{{json .HostConfig.Devices}}' missionpack_knn)" && GRP_JSON="$(docker inspect -f '{{json .HostConfig.GroupAdd}}' missionpack_knn)" && ENV_JSON="$(docker inspect -f '{{json .Config.Env}}' missionpack_knn)" && DATA_DIR="$COMPOSE_DIR/data" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_FILES" && test -n "$NETWORK_MODE" && printf '%s' "$ENV_JSON" | python3 -c "import json,os,sys; vs=[l.split('=',1)[1] for l in (json.load(sys.stdin) or []) if l.startswith('MISSIONPACK_DATA_DIR=')]; sys.exit(0 if all(v=='' or (v.startswith('/') and ('/'+os.path.normpath(v).lstrip('/'))=='/var/lib/missionpack') for v in vs) else 'unsupported MISSIONPACK_DATA_DIR')" && cd "$COMPOSE_DIR" && ! test -e "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./upgrade-env.$TS" && (umask 077 && printf 'TS=%q\nOLD_IMG=%q\nCOMPOSE_PROJECT=%q\nCOMPOSE_DIR=%q\nCOMPOSE_FILES=%q\nDATA_DIR=%q\nexport NETWORK_MODE=%q\nexport PORT_BINDINGS=%q\nexport NET_NAMES=%q\nexport DEV_JSON=%q\nexport GRP_JSON=%q\n' "$TS" "$OLD_IMG" "$COMPOSE_PROJECT" "$COMPOSE_DIR" "$COMPOSE_FILES" "$DATA_DIR" "$NETWORK_MODE" "$PORT_BINDINGS" "$NET_NAMES" "$DEV_JSON" "$GRP_JSON" >> "./upgrade-env.$TS") && (IFS=','; for f in $COMPOSE_FILES; do test -f "$f" && ! test -e "$f.bak.$TS" && ! test -L "$f.bak.$TS" && cp -pL "$f" "$f.bak.$TS" && test -f "$f.bak.$TS" && ! test -L "$f.bak.$TS" || exit 1; done) && (umask 077 && printf '%s' "$ENV_JSON" | python3 -c "import json,shlex,sys; ks={'MISSIONPACK_TLS_GENERATE','MISSIONPACK_TLS_HOSTNAMES','MISSIONPACK_TLS_IP_ADDRESSES','MISSIONPACK_TLS_CERT_INPUT','MISSIONPACK_TLS_KEY_INPUT','TZ'}; [print(f'export {k}={shlex.quote(v)}\nexport OLD_{k}={shlex.quote(v)}') for l in (json.load(sys.stdin) or []) if '=' in l for k,v in [l.split('=',1)] if k in ks]" >> "./upgrade-env.$TS" && docker exec missionpack_knn python3 -c "import hashlib,os; [print(f'export OLD_{t}={hashlib.sha256(open(os.environ[k],\"rb\").read()).hexdigest()}') for k,t in (('MISSIONPACK_TLS_CERT_INPUT','CERT_SHA'),('MISSIONPACK_TLS_KEY_INPUT','KEY_SHA')) if os.environ.get(k,'').strip()]" >> "./upgrade-env.$TS")
  ```
  (2b) **Before** stopping `missionpack_knn`, place `NEW_COMPOSE_FILE` in `"$COMPOSE_DIR"` and run the standalone preflight validator. For **manual cutover**, keep `APP_REPLACE=0` (default) so the validator uses your saved `COMPOSE_PROJECT`, `COMPOSE_DIR`, and ordered override `-f` stack (or set `RECOVERY_FILES` / `APP_DIR` / `APP_PROJECT` with `WRITE_V181_JSON=1` to validate and atomically persist `docker-compose.v181.$TS.json` for an edited recovery stack); for **SenseCraft app-managed replacement** (which deploys only the packaged `assets/docker/docker-compose.yml` under SenseCraft's target project/dir with `TZ` and default `MISSIONPACK_TLS_*`, dropping legacy `-f` overrides), run with `APP_REPLACE=1 APP_PROJECT=missionpack_knn APP_DIR="<app_compose_dir>"` so preflight renders **only** `-f "$NEW_COMPOSE_FILE"` without legacy overrides or TLS env vars (if that fails, use the manual ordered-`-f` cutover instead). Also, if a legacy override mapped host port `4841` to container `8280`, move that host binding to an allowed port such as `8280` (or `8281`) first:
  ```bash
  (set -a && test -n "$TS" && test -f "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && . "./upgrade-env.$TS" && set +a && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "${RECOVERY_FILES:-$NEW_COMPOSE_FILE}" && if [ "${APP_REPLACE:-0}" = "1" ]; then test -f "$NEW_COMPOSE_FILE" && TGT_DIR="${APP_DIR:-$COMPOSE_DIR}" && TGT_PROJ="${APP_PROJECT:-missionpack_knn}" && python3 -c "import hashlib,sys; sys.exit(0 if hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()=='2a9b393cef916583a566d031c1399be0c53600a06c85393b676d14d654ecd84e' else 1)" "$NEW_COMPOSE_FILE" && unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT && export TZ="${APP_TZ:-Asia/Shanghai}" && set -- -f "$NEW_COMPOSE_FILE" && V181_LIST="$NEW_COMPOSE_FILE"; else TGT_DIR="${APP_DIR:-$COMPOSE_DIR}" && TGT_PROJ="${APP_PROJECT:-$COMPOSE_PROJECT}" && IFS=',' && set -- && V181_LIST="" && if [ -n "${RECOVERY_FILES:-}" ]; then (if [ "${ALLOW_TLS_UPDATE:-0}" = "1" ]; then unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT; fi; true) && for f in $RECOVERY_FILES; do test -f "$f" || exit 1; set -- "$@" -f "$f" && V181_LIST="${V181_LIST:+$V181_LIST,}$f"; done; else test -f "$NEW_COMPOSE_FILE" && first=0 && for f in $COMPOSE_FILES; do if [ "$first" -eq 0 ]; then first=1 && set -- -f "$NEW_COMPOSE_FILE" && V181_LIST="$NEW_COMPOSE_FILE"; else set -- "$@" -f "$f" && V181_LIST="$V181_LIST,$f"; fi; done; fi; fi && if [ "${ALLOW_TLS_UPDATE:-0}" = "1" ]; then unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT; fi && docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config --format json)" && printf '%s' "$CFG_JSON" | DATA_DIR="$DATA_DIR" ALLOW_TLS_UPDATE="${ALLOW_TLS_UPDATE:-0}" RESTORE_SRC="${RESTORE_SRC:-}" python3 -c "import json,os,sys
def req(ok,msg='check failed'):
  if not ok: sys.exit(msg)
def canon(p): return '/'+os.path.normpath(str(p)).lstrip('/')
c=json.load(sys.stdin); s=c['services']['app']; vi=c['services']['volume-init']
req(s['image']=='sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1' and vi['image']=='sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1', 'image mismatch')
req(s.get('command') is None and s.get('entrypoint') is None, 'command/entrypoint override')
env=s.get('environment',{})
req(env.get('MISSIONPACK_SOLUTION_PROFILE')=='hvac-control', 'profile mismatch')
req(env.get('MISSIONPACK_DATA_DIR') in (None,'') or (isinstance(env.get('MISSIONPACK_DATA_DIR'),str) and env['MISSIONPACK_DATA_DIR'].startswith('/') and canon(env['MISSIONPACK_DATA_DIR'])=='/var/lib/missionpack'), 'MISSIONPACK_DATA_DIR mismatch')
dd=os.path.realpath(os.environ['DATA_DIR'])
am=[x for x in s.get('volumes',[]) if canon(x['target'])=='/var/lib/missionpack'][0]
vm=[x for x in vi.get('volumes',[]) if canon(x['target'])=='/var/lib/missionpack'][0]
req(am.get('type')=='bind' and not am.get('read_only') and not am.get('volume',{}).get('subpath') and vm.get('type')=='bind' and not vm.get('read_only') and not vm.get('volume',{}).get('subpath') and os.path.realpath(am['source'])==dd and os.path.realpath(vm['source'])==dd, 'data bind mismatch')
req(not any(canon(x['target']).startswith('/var/lib/missionpack/') for svc in (s,vi) for x in svc.get('volumes',[])) and not any((canon(str(t).split(':')[0])=='/var/lib/missionpack' or canon(str(t).split(':')[0]).startswith('/var/lib/missionpack/')) for svc in (s,vi) for t in (svc.get('tmpfs') or [])), 'nested data/tmpfs mounts unsupported')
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
exp_other={(b.get('HostIp') or '0.0.0.0', str(b['HostPort']), int(k.split('/')[0]), (k.split('/')[1] if '/' in k else 'tcp')) for k,bs in pb.items() if bs for b in bs if int(k.split('/')[0])!=4841 and str(b['HostPort'])!='4841'}
exp_moved=[(b.get('HostIp') or '0.0.0.0', int(k.split('/')[0]), (k.split('/')[1] if '/' in k else 'tcp')) for k,bs in pb.items() if bs for b in bs if int(k.split('/')[0])!=4841 and str(b['HostPort'])=='4841']
all_ports={(p.get('published'), p.get('target')) for svc in c['services'].values() for p in svc.get('ports',[])}
req(all(int(tgt)!=4841 and not (int(str(pub).split('-')[0])<=4841<=int(str(pub).split('-')[1]) if '-' in str(pub) else str(pub)=='4841') for pub,tgt in all_ports), 'port 4841 forbidden')
act={(p.get('host_ip') or '0.0.0.0', str(p.get('published')), int(p.get('target')), p.get('protocol') or 'tcp') for p in s.get('ports',[])}
rem=act-exp_other
req((s.get('network_mode')=='host' and not act) if nm=='host' else ((s.get('network_mode')==nm if (nm=='bridge' or nm.startswith('container:')) else (s.get('network_mode') is None and act_nets==exp_nets)) and exp_other<=act and sorted((p[0],p[2],p[3]) for p in rem)==sorted(exp_moved)), 'network/ports mismatch')
defs={'MISSIONPACK_TLS_GENERATE':'1','MISSIONPACK_TLS_HOSTNAMES':'localhost','MISSIONPACK_TLS_IP_ADDRESSES':'127.0.0.1','MISSIONPACK_TLS_CERT_INPUT':'','MISSIONPACK_TLS_KEY_INPUT':''}
if os.environ.get('ALLOW_TLS_UPDATE')!='1':
  for k,d in defs.items(): req(str(env.get(k) if env.get(k) is not None else d)==(os.environ.get('OLD_'+k) if os.environ.get('OLD_'+k) is not None else d), k+' mismatch')
for k,st in (('MISSIONPACK_TLS_CERT_INPUT','OLD_CERT_SHA'),('MISSIONPACK_TLS_KEY_INPUT','OLD_KEY_SHA')):
  if str(env.get(k) or '').strip():
    cp=os.path.normpath(str(env[k]))
    matches=[(x, os.path.normpath(x['target'])) for x in s.get('volumes',[]) if (cp==os.path.normpath(x['target']) or cp.startswith(os.path.normpath(x['target']).rstrip('/')+'/'))]
    m,tp=max(matches, key=lambda t: len(t[1].rstrip('/'))) if matches else (None,'')
    sp=os.path.realpath(m['source']) if (m and m.get('type')=='bind') else ''
    src=(os.path.join(os.environ['RESTORE_SRC'], os.path.relpath(sp, dd)) if sp!=dd else os.environ['RESTORE_SRC']) if (sp and os.environ.get('RESTORE_SRC') and (sp==dd or sp.startswith(dd.rstrip('/')+'/'))) else (m['source'] if (m and m.get('type')=='bind') else '')
    hp=(os.path.join(src, os.path.relpath(cp, tp)) if (m and cp!=tp) else src) if (m and m.get('type')=='bind') else ''
    req(bool(m) and m.get('type')=='bind' and os.path.isfile(hp) and os.path.getsize(hp)>0, k+' bind file missing')
    if os.environ.get('ALLOW_TLS_UPDATE')!='1':
      import hashlib
      req(hashlib.sha256(open(hp,'rb').read()).hexdigest()==os.environ.get(st,''), k+' digest mismatch')" && (if [ "${WRITE_V181_JSON:-0}" = "1" ]; then (umask 077 && ! test -d "$TGT_DIR/docker-compose.v181.$TS.json" && ! test -L "$TGT_DIR/docker-compose.v181.$TS.json" && TMP_V181="$(mktemp "$TGT_DIR/.v181.$TS.XXXXXX")" && printf '%s' "$CFG_JSON" > "$TMP_V181" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_V181" "$TGT_DIR/docker-compose.v181.$TS.json" && test -f "$TGT_DIR/docker-compose.v181.$TS.json"); fi) && (if [ "${APP_REPLACE:-0}" = "1" ]; then (umask 077 && printf 'APP_V181_COMPOSE_FILE=%q\nAPP_V181_DIR=%q\nAPP_V181_PROJ=%q\n' "$NEW_COMPOSE_FILE" "$TGT_DIR" "$TGT_PROJ" >> "./upgrade-env.$TS"); elif [ -z "${RECOVERY_FILES:-}" ]; then V181_CFG_SHA="$(printf '%s' "$CFG_JSON" | python3 -c "import hashlib,sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())")" && (umask 077 && printf 'V181_COMPOSE_FILES=%q\nV181_CFG_SHA=%q\n' "$V181_LIST" "$V181_CFG_SHA" >> "./upgrade-env.$TS"); fi))
  ```
  (2c) Only after preflight passes, check that `./data.stage.$TS` is fresh, inspect any legacy mounts, stop `missionpack_knn`, and snapshot `/var/lib/missionpack`:
  ```bash
  ! test -L ./data && ! test -e "./data.stage.$TS" && ! test -L "./data.stage.$TS" && (find ./configs ./uploads ./models -type f 2>/dev/null | head -n 20) && docker stop -t 30 missionpack_knn && mkdir -m 0700 "./data.stage.$TS" && docker cp missionpack_knn:/var/lib/missionpack/. "./data.stage.$TS/" && test -n "$(find "./data.stage.$TS" -type f -size +0c -print -quit)" && ls -lhR "./data.stage.$TS"
  ```
  (3) If any files appeared under `./configs`, `./uploads`, or `./models`, back them up (`! test -e "./legacy-mounts.bak.$TS" && ! test -L "./legacy-mounts.bak.$TS" && mkdir -m 0700 "./legacy-mounts.bak.$TS" && cp -a ./configs ./uploads ./models "./legacy-mounts.bak.$TS/" && test -n "$(find "./legacy-mounts.bak.$TS" -type f -print -quit)"`) and copy any custom uploads/models/configs into `./data.stage.$TS/` before promoting. Confirm your account DB, TLS certificate/key, and audit DB are present and non-zero in the `ls -lhR` output above (empty `-wal`/`-shm` SQLite sidecars are normal after a clean stop), then verify all destination paths are fresh, atomically publish the backup, and promote the verified snapshot to `./data` with `.promoted-$TS`:
  ```bash
  test -n "$(find "./data.stage.$TS" -type f -size +0c -print -quit)" && ! test -L ./data && ! test -e "./data.bak.$TS" && ! test -L "./data.bak.$TS" && ! test -e "./data.bak.$TS.tmp" && ! test -L "./data.bak.$TS.tmp" && ! test -e "./data.pre.$TS" && ! test -L "./data.pre.$TS" && ! test -e "./data.stage.$TS/.promoted-$TS" && ! test -L "./data.stage.$TS/.promoted-$TS" && ! test -e "./data.stage.$TS/.snapshot-ok" && ! test -L "./data.stage.$TS/.snapshot-ok" && cp -a "./data.stage.$TS" "./data.bak.$TS.tmp" && test -n "$(find "./data.bak.$TS.tmp" -type f -size +0c -print -quit)" && ! test -e "./data.bak.$TS.tmp/.snapshot-ok" && ! test -L "./data.bak.$TS.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./data.bak.$TS.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./data.stage.$TS/.promoted-$TS" && mv "./data.bak.$TS.tmp" "./data.bak.$TS" && ((! test -e ./data && ! test -L ./data) || mv ./data "./data.pre.$TS") && mv "./data.stage.$TS" ./data && chmod 0700 ./data && ls -la ./data
  ```
  Only proceed with cutover after `./data` is promoted (`test -d "./data.bak.$TS" && ! test -L "./data.bak.$TS" && test -f "./data.bak.$TS/.snapshot-ok" && ! test -L "./data.bak.$TS/.snapshot-ok" && test -d ./data && ! test -L ./data && test -f "./data/.promoted-$TS" && ! test -L "./data/.promoted-$TS"`) and `(2b)` preflight passes. Note that SenseCraft Step 1 replacement deploys **only** the packaged `assets/docker/docker-compose.yml` (no legacy `-f` overrides, only `TZ` from SenseCraft inputs, and default `MISSIONPACK_TLS_*`): use SenseCraft Step 1 replacement **only** if `(2b)` passed with `APP_REPLACE=1 APP_PROJECT=missionpack_knn APP_DIR="<app_compose_dir>"` (single file, no legacy overrides); otherwise use the manual ordered-`-f` deployment below. In a fresh shell, `cd` to your saved `$COMPOSE_DIR` and set `TS` from the `upgrade-env.<ts>` filename first: either deploy manually by re-running the `(2b)` preflight validator above and then starting `v1.8.1` from a permission-restricted durable snapshot file (`(set -a && test -n "$TS" && test -f "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && . "./upgrade-env.$TS" && set +a && test -n "$V181_CFG_SHA" && test -d "$COMPOSE_DIR/data.bak.$TS" && ! test -L "$COMPOSE_DIR/data.bak.$TS" && test -f "$COMPOSE_DIR/data.bak.$TS/.snapshot-ok" && ! test -L "$COMPOSE_DIR/data.bak.$TS/.snapshot-ok" && test -d "$DATA_DIR" && ! test -L "$DATA_DIR" && test -f "$DATA_DIR/.promoted-$TS" && ! test -L "$DATA_DIR/.promoted-$TS" && IFS=',' && set -- && for f in $V181_COMPOSE_FILES; do set -- "$@" -f "$f"; done && if [ "${ALLOW_TLS_UPDATE:-0}" = "1" ]; then unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT; fi && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json)" && printf '%s' "$CFG_JSON" | V181_CFG_SHA="$V181_CFG_SHA" python3 -c "import hashlib,os,sys; sys.exit(0 if hashlib.sha256(sys.stdin.buffer.read()).hexdigest()==os.environ['V181_CFG_SHA'] else 'config changed since preflight')" && (umask 077 && ! test -d "$COMPOSE_DIR/docker-compose.v181.$TS.json" && ! test -L "$COMPOSE_DIR/docker-compose.v181.$TS.json" && TMP_V181="$(mktemp "$COMPOSE_DIR/.v181.$TS.XXXXXX")" && printf '%s' "$CFG_JSON" > "$TMP_V181" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_V181" "$COMPOSE_DIR/docker-compose.v181.$TS.json" && test -f "$COMPOSE_DIR/docker-compose.v181.$TS.json") && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" -f "$COMPOSE_DIR/docker-compose.v181.$TS.json" up -d)`), or if SenseCraft replacement overwrote the Compose file and rotated the cert, follow **Troubleshooting → (A) Recover `v1.8.1`** below (with `ALLOW_TLS_UPDATE=1`) to validate, restore `"$DATA_DIR"` from `"$COMPOSE_DIR/data.bak.$TS"`, and verify the fingerprint (`docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint`) and LAN access. After `v1.8.1` starts (the production image excludes the built-in simulator), configure and verify your real controller, meter, control-mode, safety-limit, and readback settings in the web console before enabling `write_enabled`. To roll back to `v1.7.0` with preserved data (never run the `v1.7.0` Compose files alone, which lack a `/var/lib/missionpack` mount), follow **Troubleshooting → (B) Roll back to `v1.7.0`** below.

### Target {#hvac_local type=local config=devices/deploy.yaml default=true}

Deploy on the machine running SenseCraft Solution, for a dry run against a separately started simulator on the host/LAN or when this machine can reach the plant network. Modbus RTU is not available on this target.

### Wiring

> 📖 **Engineering Reference:** Siting constraints and on-site wiring guidelines are documented in the [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#how-to-deploy-on-site).

1. Put this machine on the same network as the HVAC controller and the meter or its Modbus TCP gateway.
2. Connect the meter over Modbus TCP; for direct RS-485 on a remote Linux host, follow the Remote Target wiring instructions below (which require adding `devices:` and the host device's numeric `group_add` GID manually, or using a Modbus TCP gateway).
3. Make sure port 8280 is free.

### Troubleshooting

> 💡 **Technical Parameters & Tuning:** For Modbus register maps, control cycle, and temperature response, see [Engineering Wiki · Measured Benchmarks](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#performance-and-measured-data).


| Symptom | Fix |
|---------|-----|
| Docker not running | Start Docker Desktop or Docker Engine, then retry |
| Port 8280 in use | Free the port |
| Container exits after starting | Run `docker logs missionpack_knn`; the last lines show the failure |
| Web page not loading | Wait about 30 s for the service to start |
| Meter points read but the values are nonsense | Byte or word order mismatch; see Step 3 |

### Target {#hvac_remote type=remote config=devices/deploy.yaml}

Deploy over SSH to a reComputer R1100 or another Linux device on the plant network. Use this when the meter is on RS-485 or your workstation cannot reach the controller network.

### Wiring

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#how-to-deploy-on-site).


1. Connect the device's Ethernet port to the controller network and note its IP address.
2. Connect the meter over Modbus TCP (or via an RS-485-to-Ethernet Modbus TCP gateway). Direct `/dev/ttyUSB0` RS-485 requires adding `devices:` and the host device's numeric GID (`group_add`, from `stat -c '%g' /dev/ttyUSB0`) to the active Compose file manually.
3. Match the meter's baud rate, parity, and unit id settings; a mismatch shows up as a timeout.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| SSH connection failed | Check the device IP, username, credentials and that sshd is running |
| Remote device has no Docker | Install Docker Engine on the device first |
| Deployment timeout | Check that the device can reach the image registry |
| Web page not loading | Open port 8280 through the device firewall; use `https://<device-ip>:8280` and verify the certificate fingerprint (`docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint`) before trusting it. For LAN/Tailscale SANs, disarm any active automatic control (switch to **Observe**) first, inspect `missionpack_knn` (`docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.project.working_dir"}} {{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack_knn`), edit `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES` in that active file, pass every comma-separated file from `config_files` as a separate `-f` in original order from that directory (`docker compose --project-directory <dir> -p <project> -f <file1> [-f <file2> ...] config -q`, preserving any custom shell env vars), then run `up -d` with the same flags, and verify control/safety settings before re-enabling writes |
| `/app/log/app.log` PermissionError on startup | Enter the active Compose directory first (`COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack_knn)" && cd "$COMPOSE_DIR" && test -n "$(ls -A .sensecraft-compose.yml docker-compose.yml 2>/dev/null)"`), then set ownership of `./data` and `./log` to the container's `missionpack` UID/GID (`sudo chown -R "$(docker run --rm --entrypoint id sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 -u):$(docker run --rm --entrypoint id sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 -g)" ./data ./log`) |
| Upgrading from `v1.7.0` loses accounts/TLS/audit or replacement fails | Follow **Recovering `v1.8.1` or Rolling Back to `v1.7.0`** directly below this table (and if no backup exists, re-commission via Step 2 `app_server.cli.commissioning` and restore from your config bundle) |
| `/dev/ttyUSB0` missing in the container | Disarm any active automatic control (switch to **Observe**) first, then use Modbus TCP (or an RS-485-to-Ethernet gateway), or add `devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` and `group_add` with the host device's numeric GID (`stat -c '%g' /dev/ttyUSB0`) to the active Compose file and recreate; verify the adapter, point mappings, and safety settings before re-enabling writes |

#### Recovering `v1.8.1` or Rolling Back to `v1.7.0` {#hvac-v170-recovery}

Before stopping any container or modifying `"$DATA_DIR"`, load your saved upgrade metadata (`set -a && test -f "<compose_dir>/upgrade-env.<ts>" && ! test -L "<compose_dir>/upgrade-env.<ts>" && . "<compose_dir>/upgrade-env.<ts>" && set +a && test -d "$COMPOSE_DIR" && ! test -L "$COMPOSE_DIR" && cd "$COMPOSE_DIR"`), verify the backup directory, marker, and nonempty data (`test -d "$COMPOSE_DIR/data.bak.<ts>" && ! test -L "$COMPOSE_DIR/data.bak.<ts>" && test -f "$COMPOSE_DIR/data.bak.<ts>/.snapshot-ok" && ! test -L "$COMPOSE_DIR/data.bak.<ts>/.snapshot-ok" && test -n "$(find "$COMPOSE_DIR/data.bak.<ts>" -type f ! -name '.snapshot-ok' -size +0c -print -quit)"`), and choose one of the two paths below:

- **(A) Recover `v1.8.1`:** Run `(2b)` with `APP_REPLACE=0 WRITE_V181_JSON=1 RESTORE_SRC="$COMPOSE_DIR/data.bak.<ts>" APP_DIR="<active_dir>" APP_PROJECT="<active_project>" RECOVERY_FILES="<comma_separated_active_v181_files>"` (`V181_COMPOSE_FILES` for manual cutover, or the active app Compose files; add `ALLOW_TLS_UPDATE=1` if intentionally updating TLS SANs/certs) — this validates and atomically writes `"$APP_DIR/docker-compose.v181.<ts>.json"` in one guarded operation **before** stopping any container or moving `"$DATA_DIR"`. Only after it succeeds, disarm any healthy running instance (skip if failed to start), stop/remove the broken container, move any existing `"$DATA_DIR"` aside after verifying it is a real non-symlink directory and the target path is fresh, restore `"$COMPOSE_DIR/data.bak.<ts>"`, fix ownership (`sudo chown -R 10001:10001 "$DATA_DIR" && sudo chmod 0700 "$DATA_DIR"` or `volume-init`), start `v1.8.1` with `-f "$APP_DIR/docker-compose.v181.<ts>.json"`, and confirm production `write_enabled` gates remain disabled after startup:
  ```bash
  ! test -e "$COMPOSE_DIR/data.recover.<retry_ts>" && ! test -L "$COMPOSE_DIR/data.recover.<retry_ts>" && ((! test -e "$DATA_DIR" && ! test -L "$DATA_DIR") || (test -d "$DATA_DIR" && ! test -L "$DATA_DIR" && mv "$DATA_DIR" "$COMPOSE_DIR/data.recover.<retry_ts>")) && ! test -e "$DATA_DIR" && ! test -L "$DATA_DIR" && cp -a "$COMPOSE_DIR/data.bak.<ts>" "$DATA_DIR" && rm -f "$DATA_DIR/.volume-owner-v1" "$DATA_DIR/.snapshot-ok" && sudo chown -R 10001:10001 "$DATA_DIR" && sudo chmod 0700 "$DATA_DIR"
  ```
- **(B) Roll back to `v1.7.0` (do not touch `"$DATA_DIR"` or `*.bak.<ts>`):** Prepare the isolated `v1.7.0` restore copy (removing `.snapshot-ok` before changing ownership/permissions), add a separate fresh override `-f` mounting `"$COMPOSE_DIR/data.v170.<retry_ts>:/var/lib/missionpack"`, and validate the rendered `config --format json` **before** stopping the container: confirm `services.app.image == "$OLD_IMG"`, `MISSIONPACK_DATA_DIR` (if set and non-empty on `services.app`) is an absolute path starting with `/` that canonicalizes to `/var/lib/missionpack` (rejecting relative paths and whitespace-only values), `/var/lib/missionpack` is a writable bind mount of `realpath("$COMPOSE_DIR/data.v170.<retry_ts>")` on `services.app` (and `services.volume-init` when present) with no `subpath`, nested `/var/lib/missionpack/` mounts, or `tmpfs` at/under `/var/lib/missionpack` on either `services.app` or `services.volume-init` (when present), and if `MISSIONPACK_TLS_CERT_INPUT` / `MISSIONPACK_TLS_KEY_INPUT` are configured outside `/var/lib/missionpack`, their host bind files still match `OLD_CERT_SHA` / `OLD_KEY_SHA` (restore the original cert/key files first if rotated in place):
  ```bash
  ! test -e "$COMPOSE_DIR/data.v170.<retry_ts>" && ! test -L "$COMPOSE_DIR/data.v170.<retry_ts>" && cp -a "$COMPOSE_DIR/data.bak.<ts>" "$COMPOSE_DIR/data.v170.<retry_ts>" && rm -f "$COMPOSE_DIR/data.v170.<retry_ts>/.snapshot-ok" && sudo chown -R 10001:10001 "$COMPOSE_DIR/data.v170.<retry_ts>" && sudo chmod 0700 "$COMPOSE_DIR/data.v170.<retry_ts>"
  ```
  Then disarm/stop/remove the broken container, start with all ordered `*.bak.<ts>` files + the override `-f` + sourced `upgrade-env.<ts>`, and verify disarmed/`write_enabled: false` state before re-enabling writes. If no backup exists, re-commission via Step 2 (`app_server.cli.commissioning`) and restore from your config bundle.

## Step 2: Open the Control Dashboard {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

Open `https://<host>:8280`, verify the TLS fingerprint on the host (`docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint`) before trusting it (see Troubleshooting above for SANs), create the first administrator (see below if `403 COMMISSIONING_REQUIRED`), and add and verify your controller and meter sources.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#how-to-deploy-on-site).


The service from Step 1 is healthy.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| First-run setup returns `403 COMMISSIONING_REQUIRED` | Non-loopback access (including LAN/Tailscale or `localhost` via Docker bridge port forwarding) requires a one-time link. Run on the deployment host with the exact scheme, host, port, and `/console/` base path your browser uses (e.g. `https://localhost:8280/console/` or `https://192.168.1.100:8280/console/`), then open the printed link within 10 minutes: `docker exec missionpack_knn python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| Page not loading | Confirm Step 1 finished |
| Wrong host/port | If you deployed remotely, use the device IP in the URL |
| A source shows offline | Check reachability and the unit id; for RS-485, also the baud rate and wiring polarity |

## Step 3: Commission the Meter, Control Path and Alarms {#commissioning type=manual required=true verify=true config=devices/commissioning.yaml}

Register the meter, run predictions in observe mode, run Auto write/readback and fault-injection rollback tests only against an isolated test controller or simulator (the Auto loop repeats until stopped or switched to Observe), and stop the run or return to Observe before handover.

### Prerequisites

> 📖 **Engineering Reference:** For site survey constraints and wiring details, see [Engineering Wiki · Deployment Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/#how-to-deploy-on-site).


- The administrator account from Step 2; a view of the meter's own display (or for a dry run without plant hardware, a separately started simulator from `Solution_HVAC_SmartControl` `tests/simulators/` — note that physical meter cross-check and plant interlock sign-off require real equipment); someone who operates this plant to review the recommendations.
- Run `docker inspect -f '{{.Config.Image}}' missionpack_knn` to check the image version. Confirm the tag is `v1.8.1`, which includes the SDM630 template, rollback, alarms, derived points engine, SI diagnostics & config bundle, gateway HH/H/L/LL threshold alarms & SQLite history, Observe/Auto prediction mode & archive-to-training, and `@suharvest/ui-kit` v0.2.0 Seeed Studio UI.

### Turn on write-back verification

Write-back verification is off by default. (All `POST`/`PUT` requests below require an authenticated session and an `X-CSRF-Token` header matching the `mp_csrf` cookie.) Stop any active prediction run first (`POST /system/prediction-run/stop` — `PUT /system/prediction-run/config` returns `409` while any run, including `Observe`, is active). Fetch `GET /system/prediction-run`, extract only the writable fields from `run_config` (`schema_version`, `model_version_id`, `model_artifact_sha256`, `dataset_contract_digest`, `interval_seconds`, `input_bindings`, `output_bindings`), and merge these fields into that JSON object (do not send this snippet by itself):

```json
"execution_mode": "observe",
"rollback": { "enabled": true, "settle_seconds": 2.5 }
```

Save via `PUT /system/prediction-run/config` and start via `POST /system/prediction-run/start` with that same full payload including `"execution_mode": "observe"` and `rollback` (the console's Start button omits `rollback` and resets it to disabled). Confirm `rollback_enabled` is `true` in `GET /system/prediction-run` before switching to `Auto` on an isolated Modbus-only test target (configure only eligible Modbus output bindings for the rollback test, because the runner dispatches all output bindings while rollback tracks only eligible Modbus outputs; reconcile command receipts and rollback journal entries against every test output). `settle_seconds` (0–30, default 1.0) must be longer than the source's collection interval, or readback reports a false mismatch. At `v1.8.1`, BACnet outputs are not covered by the prediction runner's rollback targets.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| Meter template import rejected | Templates are limited to 256 rows; trim the custom template |
| Voltage and frequency look plausible but wrong | Switch the float word order in the Modbus source/point settings in the web console and re-read |
| Imported energy jumps backwards | Switch word order; or check for two sources polling the same meter with different unit ids |
| A write is acknowledged but the readback never verifies | Check the point's quality; readback does not verify unless quality is good |
| A rollback itself fails | A critical compensation-failed alarm is raised. Restore the plant by hand and do not re-enable writes until the cause is found |
| The same fault opens a new alarm each time | Compare the source and point ids of the two alarms |

### Deployment Complete

### Next Steps
- [View Full Engineering Wiki and Integration Guide](https://wiki.seeedstudio.com/solutions/hvac-setpoint-control/)

#### Quick verification

1. `docker inspect -f '{{.Config.Image}}' missionpack_knn` returns the version you intend to run.
2. All ten SDM630 points read, and voltage, frequency and imported energy agree with the meter's own display.
3. Imported active energy only increases, and survives a restart of the source.
4. A full occupancy cycle of predictions has run in observe mode and the recommendations have been reviewed by the plant operator.
5. Commissioned write bounds and output-policy limits are configured in the console and signed off by the site engineer in the handover record.
6. On an isolated Modbus-only test controller or simulator (starting from a distinct initial setpoint), one Auto write produced a command receipt, a fresh post-ack readback within tolerance, and a point quality of good, and the run was returned to Observe / stopped afterward.
7. On an isolated Modbus-only test controller or simulator, disconnecting the source after acknowledged writes and before delayed readback (confirming a `bad` or missing sample instead of a cached `good` value) triggered `source-offline` (with compensation outcome recorded), readback mismatch triggered `readback-mismatch` and rollback, and a stale sample recorded `PREDICTION_SOURCE_SAMPLE_STALE` with no write dispatched, before returning to Observe / stopping.
8. If northbound publishing is enabled, `northbound.spool.queued` in `GET /system/runtime-metrics` is 0 with `dropped` unchanged.

#### Evidence to export

For the handover record: the image version; the meter template id and confirmed word order; the approved safety limits and approver; the command audit trail for the verified write; the rollback journal entries from the fault injection; the alarm history. Container logs (`docker logs missionpack_knn`) rotate, so copy what you need promptly.

#### Next steps

1. Enable writes on one zone only, and watch it for a full cycle before widening.
2. Set up notifications for the critical compensation-failed alarm.
3. Re-approve the safety limits whenever the plant is rebalanced.
