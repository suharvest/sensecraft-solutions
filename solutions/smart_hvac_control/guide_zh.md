## 套餐: 标准部署 {#default}

部署暖通设定值预测与控制服务，接入 Eastron SDM630 电能表，先在观察模式下调试；请在隔离的测试控制器或模拟器上完成 Auto 写入读回与主动故障注入回滚验证，并经工程师批准输出策略限值后再在现场机组开启写入。

- **设备：** reComputer R1100 或任意 Docker 主机；Eastron SDM630 电能表（Modbus TCP 或 RS-485）；暖通控制器（OPC UA、Modbus 或 BACnet/IP），演练时可在宿主机或局域网另行启动上游仓库 `Solution_HVAC_SmartControl` 的 `tests/simulators/`（OPC UA `4842`、Modbus TCP SDM630 `5502`、BACnet/IP `47809`），并使其监听容器可达的网卡（如 `--host 0.0.0.0`），控制台填写宿主机局域网 IP（打包的 `docker-compose.yml` 在 Linux 下未配置 `extra_hosts: ["host.docker.internal:host-gateway"]`，除非通过覆盖文件显式添加）；完整投产调试（电表本机显示核对、PLC 变幅与联锁核验、独立 Modbus 目标回滚验证）仍需真实设备或专用 Modbus 测试目标。
- **软件：** Docker Engine 20.10 及以上，约 1 GB 可用磁盘，主机 8280 端口空闲。
- **数据：** 至少一周的历史运行数据（需导出为 CSV；如原为 Excel 请先另存为 CSV）。
- **限制：** 本系统不是安全认证的控制系统，机组自身的联锁与安全控制仍然生效。请在网页控制台中为可写点位配置输出策略（写允许 `write_enabled`、最小/最大上下限或模式白名单），在控制器/PLC 侧核验现场所需的变幅速率限制与联锁保护，并在为任何生产点位开启 `write_enabled` 前完成现场工程师签字确认（即使预测处于 **Observe**，已认证的手动写命令仍可执行）。本方案不提供节能率数据。

## 步骤 1: 部署暖通控制服务 {#hvac type=docker_deploy required=true config=devices/deploy.yaml}

部署预测与控制服务容器；实际控制器、电表、控制模式、安全限值与告警参数需在步骤 2 网页控制台中完成配置与核验后再开启写入。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#现场怎么部署)。


- 电表的通讯方式与站号；待在步骤 2 网页控制台中配置的控制器地址（OPC UA、Modbus 或 BACnet/IP，`v1.8.1` 生产镜像不含内置模拟器，演练请指向另行启动的模拟器或实际控制器）。
- 在步骤 2 网页控制台中完成控制器、电表、输出策略上下限、PLC 变幅与联锁、读回校验及现场工程师签字确认前，保持所有生产点位的 `write_enabled` 关闭（且预测保持 **Observe** 模式）——一旦开启 `write_enabled`，即使预测处于 **Observe**，已认证的手动写命令仍可执行。
- **从 `v1.7.0` 升级前必做：**（升级脚本依赖 `Bash 4+`、`Python 3.6+` 与支持 `config --format json` 及 `!override` 的 `Docker Compose v2.24.4+`。）`v1.7.0` 的 `/var/lib/missionpack` 保存在容器内，替换部署会先删除旧容器，且 MissionPack 会在重启后保留原运行意图（`Auto`）。执行步骤 1 替换前，务必先：(1) 在 `v1.7.0` 控制台停止自动控制、切回 **Observe** 模式，并关闭所有生产点位的 `write_enabled`；(2) 预拉取 `v1.8.1`（`docker pull sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1`），记录生效 Compose 项目名、目录、全部有序配置文件（`COMPOSE_FILES`）、`DATA_DIR`（`$COMPOSE_DIR/data`）、`NETWORK_MODE`、`NET_NAMES`、`PORT_BINDINGS`、`DEV_JSON`、`GRP_JSON`、`TZ` 与 `MISSIONPACK_TLS_*` 环境变量至 `./upgrade-env.$TS`，并备份全部生效 Compose 文件（`*.bak.$TS`）：
  ```bash
  TS="$(date +%Y%m%d%H%M%S)" && OLD_IMG="$(docker inspect -f '{{.Config.Image}}' missionpack_knn)" && case "$OLD_IMG" in *:v1.7.0) ;; *) echo "expected v1.7.0, got $OLD_IMG" >&2; exit 1;; esac && COMPOSE_PROJECT="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' missionpack_knn)" && COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack_knn)" && COMPOSE_FILES="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack_knn)" && NETWORK_MODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' missionpack_knn)" && PORT_BINDINGS="$(docker inspect -f '{{json .HostConfig.PortBindings}}' missionpack_knn)" && NET_NAMES="$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' missionpack_knn)" && DEV_JSON="$(docker inspect -f '{{json .HostConfig.Devices}}' missionpack_knn)" && GRP_JSON="$(docker inspect -f '{{json .HostConfig.GroupAdd}}' missionpack_knn)" && ENV_JSON="$(docker inspect -f '{{json .Config.Env}}' missionpack_knn)" && DATA_DIR="$COMPOSE_DIR/data" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_FILES" && test -n "$NETWORK_MODE" && printf '%s' "$ENV_JSON" | python3 -c "import json,os,sys; vs=[l.split('=',1)[1] for l in (json.load(sys.stdin) or []) if l.startswith('MISSIONPACK_DATA_DIR=')]; sys.exit(0 if all(v=='' or (v.startswith('/') and ('/'+os.path.normpath(v).lstrip('/'))=='/var/lib/missionpack') for v in vs) else 'unsupported MISSIONPACK_DATA_DIR')" && cd "$COMPOSE_DIR" && ! test -e "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./upgrade-env.$TS" && (umask 077 && printf 'TS=%q\nOLD_IMG=%q\nCOMPOSE_PROJECT=%q\nCOMPOSE_DIR=%q\nCOMPOSE_FILES=%q\nDATA_DIR=%q\nexport NETWORK_MODE=%q\nexport PORT_BINDINGS=%q\nexport NET_NAMES=%q\nexport DEV_JSON=%q\nexport GRP_JSON=%q\n' "$TS" "$OLD_IMG" "$COMPOSE_PROJECT" "$COMPOSE_DIR" "$COMPOSE_FILES" "$DATA_DIR" "$NETWORK_MODE" "$PORT_BINDINGS" "$NET_NAMES" "$DEV_JSON" "$GRP_JSON" >> "./upgrade-env.$TS") && (IFS=','; for f in $COMPOSE_FILES; do test -f "$f" && ! test -e "$f.bak.$TS" && ! test -L "$f.bak.$TS" && cp -pL "$f" "$f.bak.$TS" && test -f "$f.bak.$TS" && ! test -L "$f.bak.$TS" || exit 1; done) && (umask 077 && printf '%s' "$ENV_JSON" | python3 -c "import json,shlex,sys; ks={'MISSIONPACK_TLS_GENERATE','MISSIONPACK_TLS_HOSTNAMES','MISSIONPACK_TLS_IP_ADDRESSES','MISSIONPACK_TLS_CERT_INPUT','MISSIONPACK_TLS_KEY_INPUT','TZ'}; [print(f'export {k}={shlex.quote(v)}\nexport OLD_{k}={shlex.quote(v)}') for l in (json.load(sys.stdin) or []) if '=' in l for k,v in [l.split('=',1)] if k in ks]" >> "./upgrade-env.$TS" && docker exec missionpack_knn python3 -c "import hashlib,os; [print(f'export OLD_{t}={hashlib.sha256(open(os.environ[k],\"rb\").read()).hexdigest()}') for k,t in (('MISSIONPACK_TLS_CERT_INPUT','CERT_SHA'),('MISSIONPACK_TLS_KEY_INPUT','KEY_SHA')) if os.environ.get(k,'').strip()]" >> "./upgrade-env.$TS")
  ```
  (2b) **停机前**，在 `"$COMPOSE_DIR"` 放入 `NEW_COMPOSE_FILE` 并运行独立预检校验。**手动切换**保持 `APP_REPLACE=0`（默认），使用原 `COMPOSE_PROJECT`、`COMPOSE_DIR` 与完整有序 `-f` 文件列表（恢复场景可传入 `RECOVERY_FILES` / `APP_DIR` / `APP_PROJECT` 与 `WRITE_V181_JSON=1` 一次完成校验并原子写入 `docker-compose.v181.$TS.json`）；若计划使用 **SenseCraft 应用内替换**（应用仅使用自身目标项目名/目录部署单个打包 `assets/docker/docker-compose.yml`、仅传入 `TZ` 与默认 `MISSIONPACK_TLS_*`、会丢弃原 `-f` 覆盖），请设置 `APP_REPLACE=1 APP_PROJECT=missionpack_knn APP_DIR="<app_compose_dir>"` 运行下方预检，使其**仅**渲染 `-f "$NEW_COMPOSE_FILE"` 且清除原 TLS 环境变量，单文件预检通过方可使用 SenseCraft 替换（否则请走下方手动有序 `-f` 切换）。此外，若原覆盖文件曾将宿主机 `4841` 端口映射到容器 `8280`，请先将该宿主机端口改为允许端口如 `8280`（或 `8281`）：
  ```bash
  (set -a && test -n "$TS" && test -f "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && . "./upgrade-env.$TS" && set +a && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "${RECOVERY_FILES:-$NEW_COMPOSE_FILE}" && if [ "${APP_REPLACE:-0}" = "1" ]; then test -f "$NEW_COMPOSE_FILE" && TGT_DIR="${APP_DIR:-$COMPOSE_DIR}" && TGT_PROJ="${APP_PROJECT:-missionpack_knn}" && python3 -c "import hashlib,sys; sys.exit(0 if hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest()=='2a9b393cef916583a566d031c1399be0c53600a06c85393b676d14d654ecd84e' else 1)" "$NEW_COMPOSE_FILE" && unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT && export TZ="${APP_TZ:-Asia/Shanghai}" && set -- -f "$NEW_COMPOSE_FILE" && V181_LIST="$NEW_COMPOSE_FILE"; else TGT_DIR="${APP_DIR:-$COMPOSE_DIR}" && TGT_PROJ="${APP_PROJECT:-$COMPOSE_PROJECT}" && IFS=',' && set -- && V181_LIST="" && if [ -n "${RECOVERY_FILES:-}" ]; then for f in $RECOVERY_FILES; do test -f "$f" || exit 1; set -- "$@" -f "$f" && V181_LIST="${V181_LIST:+$V181_LIST,}$f"; done; else test -f "$NEW_COMPOSE_FILE" && first=0 && for f in $COMPOSE_FILES; do if [ "$first" -eq 0 ]; then first=1 && set -- -f "$NEW_COMPOSE_FILE" && V181_LIST="$NEW_COMPOSE_FILE"; else set -- "$@" -f "$f" && V181_LIST="$V181_LIST,$f"; fi; done; fi; fi && if [ "${ALLOW_TLS_UPDATE:-0}" = "1" ]; then unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT; fi && docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$TGT_DIR" -p "$TGT_PROJ" "$@" config --format json)" && printf '%s' "$CFG_JSON" | DATA_DIR="$DATA_DIR" ALLOW_TLS_UPDATE="${ALLOW_TLS_UPDATE:-0}" RESTORE_SRC="${RESTORE_SRC:-}" python3 -c "import json,os,sys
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
  (2c) 仅在预检通过后，先确认 `./data.stage.$TS` 不存在，再检查遗留挂载、停机并将 `/var/lib/missionpack` 导出到该暂存目录：
  ```bash
  ! test -L ./data && ! test -e "./data.stage.$TS" && ! test -L "./data.stage.$TS" && (find ./configs ./uploads ./models -type f 2>/dev/null | head -n 20) && docker stop -t 30 missionpack_knn && mkdir -m 0700 "./data.stage.$TS" && docker cp missionpack_knn:/var/lib/missionpack/. "./data.stage.$TS/" && test -n "$(find "./data.stage.$TS" -type f -size +0c -print -quit)" && ls -lhR "./data.stage.$TS"
  ```
  (3) 若 `./configs`、`./uploads`、`./models` 下存在文件，先备份（`! test -e "./legacy-mounts.bak.$TS" && ! test -L "./legacy-mounts.bak.$TS" && mkdir -m 0700 "./legacy-mounts.bak.$TS" && cp -a ./configs ./uploads ./models "./legacy-mounts.bak.$TS/" && test -n "$(find "./legacy-mounts.bak.$TS" -type f -print -quit)"`）并将自定义上传/模型/配置并入 `./data.stage.$TS/`。人工核对上方 `ls -lhR` 输出，确认账号库、TLS 证书/私钥与审计库均存在且大小非零（停机后空的 `-wal`/`-shm` 属于正常现象），再校验所有目标路径未被占用、原子发布备份并将已校验的快照落盘到 `./data`（写入 `.promoted-$TS`）：
  ```bash
  test -n "$(find "./data.stage.$TS" -type f -size +0c -print -quit)" && ! test -L ./data && ! test -e "./data.bak.$TS" && ! test -L "./data.bak.$TS" && ! test -e "./data.bak.$TS.tmp" && ! test -L "./data.bak.$TS.tmp" && ! test -e "./data.pre.$TS" && ! test -L "./data.pre.$TS" && ! test -e "./data.stage.$TS/.promoted-$TS" && ! test -L "./data.stage.$TS/.promoted-$TS" && ! test -e "./data.stage.$TS/.snapshot-ok" && ! test -L "./data.stage.$TS/.snapshot-ok" && cp -a "./data.stage.$TS" "./data.bak.$TS.tmp" && test -n "$(find "./data.bak.$TS.tmp" -type f -size +0c -print -quit)" && ! test -e "./data.bak.$TS.tmp/.snapshot-ok" && ! test -L "./data.bak.$TS.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./data.bak.$TS.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./data.stage.$TS/.promoted-$TS" && mv "./data.bak.$TS.tmp" "./data.bak.$TS" && ((! test -e ./data && ! test -L ./data) || mv ./data "./data.pre.$TS") && mv "./data.stage.$TS" ./data && chmod 0700 ./data && ls -la ./data
  ```
  确认 `./data` 已完成落盘（`test -d "./data.bak.$TS" && ! test -L "./data.bak.$TS" && test -f "./data.bak.$TS/.snapshot-ok" && ! test -L "./data.bak.$TS/.snapshot-ok" && test -d ./data && ! test -L ./data && test -f "./data/.promoted-$TS" && ! test -L "./data/.promoted-$TS"`）且 `(2b)` 预检通过后再执行切换。注意 SenseCraft 步骤 1 替换**仅**部署打包的 `assets/docker/docker-compose.yml`（不带原自定义 `-f` 覆盖文件、仅传入 SenseCraft 的 `TZ` 与默认 `MISSIONPACK_TLS_*`）：仅当使用 `APP_REPLACE=1 APP_PROJECT=missionpack_knn APP_DIR="<app_compose_dir>"`（单文件、无原覆盖）跑通 `(2b)` 预检时方可使用 SenseCraft 步骤 1 替换；否则请使用下方手动有序 `-f` 部署流程。若在新 shell 中继续操作，请先 `cd` 进入原 `$COMPOSE_DIR` 并按 `upgrade-env.<ts>` 文件名设置 `TS`：可先复跑上方 `(2b)` 预检校验再写入限权持久化快照文件并手动启动（`(set -a && test -n "$TS" && test -f "./upgrade-env.$TS" && ! test -L "./upgrade-env.$TS" && . "./upgrade-env.$TS" && set +a && test -n "$V181_CFG_SHA" && test -d "$COMPOSE_DIR/data.bak.$TS" && ! test -L "$COMPOSE_DIR/data.bak.$TS" && test -f "$COMPOSE_DIR/data.bak.$TS/.snapshot-ok" && ! test -L "$COMPOSE_DIR/data.bak.$TS/.snapshot-ok" && test -d "$DATA_DIR" && ! test -L "$DATA_DIR" && test -f "$DATA_DIR/.promoted-$TS" && ! test -L "$DATA_DIR/.promoted-$TS" && IFS=',' && set -- && for f in $V181_COMPOSE_FILES; do set -- "$@" -f "$f"; done && if [ "${ALLOW_TLS_UPDATE:-0}" = "1" ]; then unset MISSIONPACK_TLS_GENERATE MISSIONPACK_TLS_HOSTNAMES MISSIONPACK_TLS_IP_ADDRESSES MISSIONPACK_TLS_CERT_INPUT MISSIONPACK_TLS_KEY_INPUT; fi && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json)" && printf '%s' "$CFG_JSON" | V181_CFG_SHA="$V181_CFG_SHA" python3 -c "import hashlib,os,sys; sys.exit(0 if hashlib.sha256(sys.stdin.buffer.read()).hexdigest()==os.environ['V181_CFG_SHA'] else 'config changed since preflight')" && (umask 077 && ! test -d "$COMPOSE_DIR/docker-compose.v181.$TS.json" && ! test -L "$COMPOSE_DIR/docker-compose.v181.$TS.json" && TMP_V181="$(mktemp "$COMPOSE_DIR/.v181.$TS.XXXXXX")" && printf '%s' "$CFG_JSON" > "$TMP_V181" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_V181" "$COMPOSE_DIR/docker-compose.v181.$TS.json" && test -f "$COMPOSE_DIR/docker-compose.v181.$TS.json") && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" -f "$COMPOSE_DIR/docker-compose.v181.$TS.json" up -d)`）；若通过 SenseCraft 替换导致 Compose 被覆盖并轮换了证书，请直接按下方 **故障排查 → （A）恢复 `v1.8.1`**（追加 `ALLOW_TLS_UPDATE=1`）执行校验、从 `"$COMPOSE_DIR/data.bak.$TS"` 恢复 `"$DATA_DIR"`，并核对指纹（`docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint`）与局域网访问。`v1.8.1` 启动后（生产镜像不含内置模拟器），请在控制台核对并配置实际控制器、电表、控制模式、安全限值与读回参数，然后再开启 `write_enabled`。若需带数据回退至 `v1.7.0`（切勿直接单独启动无 `/var/lib/missionpack` 挂载的 `v1.7.0` Compose），请直接按下方 **故障排查 → （B）回退 `v1.7.0`** 执行。

### 部署目标 {#hvac_local type=local config=devices/deploy.yaml default=true}

部署到当前运行 SenseCraft Solution 的设备，用于连接另行启动的模拟器演练，或本机能访问机组网络时使用。本目标不支持 Modbus RTU。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#现场怎么部署)。

1. 把本机接入暖通控制器和电表（或其 Modbus TCP 网关）所在网络。
2. 电表走 Modbus TCP；若需在远程 Linux 主机直连 RS-485，请按下方远程目标接线说明操作（需手动添加 `devices:` 与宿主机串口数字 `group_add` GID，或改用 Modbus TCP 网关）。
3. 确认 8280 端口空闲。

### 故障排查

> 💡 **参数与深度排障：** Modbus 点位映射、控制周期与回风温差调控实测，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#性能与实测数据)。


| 现象 | 处理 |
|------|------|
| Docker 未运行 | 启动 Docker Desktop 或 Docker Engine 后重试 |
| 端口 8280 被占用 | 释放该端口 |
| 容器启动后退出 | 执行 `docker logs missionpack_knn`，最后几行是失败原因 |
| 网页打不开 | 等待约 30 s 服务启动完成 |
| 电表点位能读但数值明显不对 | 字节序或字序不匹配，见步骤 3 |

### 部署目标 {#hvac_remote type=remote config=devices/deploy.yaml}

通过 SSH 部署到机组网络中的 reComputer R1100 或其他 Linux 设备。电表接 RS-485，或工作机访问不到控制器网络时使用。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#现场怎么部署)。


1. 把设备网口接入控制器网络，记录 IP 地址。
2. 通过 Modbus TCP（或 RS-485 转以太网 Modbus TCP 网关）接入电表；若需容器直连 `/dev/ttyUSB0` 串口，需先在生效 Compose 文件中手动添加 `devices:` 映射与宿主机串口设备的数字 GID（可用 `stat -c '%g' /dev/ttyUSB0` 查看后填入 `group_add`）。
3. 串口/网关的波特率、校验位和站号与电表设置一致；不一致时表现为超时。

### 故障排查

| 现象 | 处理 |
|------|------|
| SSH 连接失败 | 检查设备 IP、用户名、凭据，以及 sshd 是否在运行 |
| 远程设备无 Docker | 先在设备上安装 Docker Engine |
| 部署超时 | 检查设备能否访问镜像仓库 |
| 网页打不开 | 在设备防火墙上放行 8280 端口；使用 `https://<设备IP>:8280` 访问，信任证书前先在主机核对指纹（`docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint`）。如需匹配局域网/Tailscale SAN，请先在控制台撤防自动控制（切回 **Observe**），再用 `docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.project.working_dir"}} {{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack_knn` 查出实际项目名、目录与配置文件，编辑该文件中的 `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES`，并在该目录将 `config_files` 中逗号分隔的所有文件按原顺序分别作为 `-f` 传入（先执行 `docker compose --project-directory <dir> -p <project> -f <file1> [-f <file2> ...] config -q`，保留自定义环境变量）后再执行 `up -d` 重建，重新开启写入前核对控制与安全配置 |
| 容器启动报 `/app/log/app.log` PermissionError | 先进入生效 Compose 目录（`COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack_knn)" && cd "$COMPOSE_DIR" && test -n "$(ls -A .sensecraft-compose.yml docker-compose.yml 2>/dev/null)"`），再将宿主机 `./data` 与 `./log` 属主设为容器内 `missionpack` 用户的 UID/GID（`sudo chown -R "$(docker run --rm --entrypoint id sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 -u):$(docker run --rm --entrypoint id sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 -g)" ./data ./log`） |
| 从 `v1.7.0` 升级后账号/TLS/审计丢失或替换启动失败 | 请按本表下方的 **恢复 `v1.8.1` 或回退 `v1.7.0`** 执行（若无备份，请按步骤 2 `app_server.cli.commissioning` 重新初始化并导入配置备份包） |
| 容器内看不到 `/dev/ttyUSB0` | 先在控制台撤防自动控制（切回 **Observe**），再改用 Modbus TCP（或 RS-485 转以太网网关），或在生效 Compose 文件中手动添加 `devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` 与宿主机串口设备的数字 GID（`group_add` 中填入 `stat -c '%g' /dev/ttyUSB0` 的值）后重建；重新开启写入前核对串口、点位映射与安全配置 |

#### 恢复 `v1.8.1` 或回退 `v1.7.0` {#hvac-v170-recovery}

在停机或改动 `"$DATA_DIR"` 之前，先加载保存的升级元数据并进入 `$COMPOSE_DIR`（`set -a && test -f "<compose_dir>/upgrade-env.<ts>" && ! test -L "<compose_dir>/upgrade-env.<ts>" && . "<compose_dir>/upgrade-env.<ts>" && set +a && test -d "$COMPOSE_DIR" && ! test -L "$COMPOSE_DIR" && cd "$COMPOSE_DIR"`）、确认备份目录、标记与非空数据有效（`test -d "$COMPOSE_DIR/data.bak.<ts>" && ! test -L "$COMPOSE_DIR/data.bak.<ts>" && test -f "$COMPOSE_DIR/data.bak.<ts>/.snapshot-ok" && ! test -L "$COMPOSE_DIR/data.bak.<ts>/.snapshot-ok" && test -n "$(find "$COMPOSE_DIR/data.bak.<ts>" -type f ! -name '.snapshot-ok' -size +0c -print -quit)"`），并二选一执行：

- **（A）恢复 `v1.8.1`：** 传入 `APP_REPLACE=0 WRITE_V181_JSON=1 RESTORE_SRC="$COMPOSE_DIR/data.bak.<ts>" APP_DIR="<生效目录>" APP_PROJECT="<生效项目名>" RECOVERY_FILES="<逗号分隔的生效v1.8.1文件>"`（手动切换用 `V181_COMPOSE_FILES`，应用内替换用实际生效的 Compose 文件；若需修改 TLS SAN/证书则追加 `ALLOW_TLS_UPDATE=1`）运行 `(2b)`——在停掉容器或移走 `"$DATA_DIR"` **之前**一次完成校验并原子生成 `"$APP_DIR/docker-compose.v181.<ts>.json"`。确认成功后再将健康实例切回 **Observe**（若未能启动则跳过）、停掉/移除异常容器，确认目标路径未被占用且若 `"$DATA_DIR"` 存在则须为非符号链接的真实目录后将其移走、整目录恢复 `"$COMPOSE_DIR/data.bak.<ts>"` 并修正权限（`sudo chown -R 10001:10001 "$DATA_DIR" && sudo chmod 0700 "$DATA_DIR"` 或 `volume-init`），使用 `-f "$APP_DIR/docker-compose.v181.<ts>.json"` 启动 `v1.8.1` 并在启动后确认生产 `write_enabled` 仍为关闭：
  ```bash
  ! test -e "$COMPOSE_DIR/data.recover.<retry_ts>" && ! test -L "$COMPOSE_DIR/data.recover.<retry_ts>" && ((! test -e "$DATA_DIR" && ! test -L "$DATA_DIR") || (test -d "$DATA_DIR" && ! test -L "$DATA_DIR" && mv "$DATA_DIR" "$COMPOSE_DIR/data.recover.<retry_ts>")) && ! test -e "$DATA_DIR" && ! test -L "$DATA_DIR" && cp -a "$COMPOSE_DIR/data.bak.<ts>" "$DATA_DIR" && rm -f "$DATA_DIR/.volume-owner-v1" "$DATA_DIR/.snapshot-ok" && sudo chown -R 10001:10001 "$DATA_DIR" && sudo chmod 0700 "$DATA_DIR"
  ```
- **（B）回退 `v1.7.0`（切勿改动 `"$DATA_DIR"` 或 `*.bak.<ts>`）：** 先准备独立的 `v1.7.0` 恢复副本（在修改属主与权限前移除 `.snapshot-ok`），另建一个全新的覆盖文件 `-f` 挂载 `"$COMPOSE_DIR/data.v170.<retry_ts>:/var/lib/missionpack"`，并在停机前校验渲染后的 `config --format json`：确认 `services.app.image == "$OLD_IMG"`、`services.app` 上的 `MISSIONPACK_DATA_DIR`（若设置且非空）必须是以 `/` 开头且规范化后为 `/var/lib/missionpack` 的绝对路径（拒绝相对路径与纯空白值）、`/var/lib/missionpack` 为 `services.app`（及存在的 `services.volume-init`）上指向 `realpath("$COMPOSE_DIR/data.v170.<retry_ts>")` 的可写绑定挂载，且 `services.app` 与（若存在）`services.volume-init` 均无 `subpath`、`/var/lib/missionpack/` 下嵌套挂载或 `/var/lib/missionpack`（及其子路径）上的 `tmpfs`，若在 `/var/lib/missionpack` 之外配置了 `MISSIONPACK_TLS_CERT_INPUT` / `MISSIONPACK_TLS_KEY_INPUT` 则须确认其宿主机绑定文件仍与 `OLD_CERT_SHA` / `OLD_KEY_SHA` 一致（若原地轮换过请先恢复原证书/私钥文件）：
  ```bash
  ! test -e "$COMPOSE_DIR/data.v170.<retry_ts>" && ! test -L "$COMPOSE_DIR/data.v170.<retry_ts>" && cp -a "$COMPOSE_DIR/data.bak.<ts>" "$COMPOSE_DIR/data.v170.<retry_ts>" && rm -f "$COMPOSE_DIR/data.v170.<retry_ts>/.snapshot-ok" && sudo chown -R 10001:10001 "$COMPOSE_DIR/data.v170.<retry_ts>" && sudo chmod 0700 "$COMPOSE_DIR/data.v170.<retry_ts>"
  ```
  随后停掉/移除异常容器，加载 `upgrade-env.<ts>` 并传入所有有序 `*.bak.<ts>` 与该覆盖文件启动，确认处于撤防/`write_enabled: false` 状态后再开启写入。若无备份，请按步骤 2 重新初始化（`app_server.cli.commissioning`）并导入配置备份包。

## 步骤 2: 打开控制面板 {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

使用 `https://<主机IP>:8280` 打开控制台，信任证书前先在部署主机执行 `docker exec missionpack_knn python -m app_server.cli.tls status --fingerprint` 核对证书指纹（SAN 配置见上方故障排查），创建首个管理员账号（若返回 `403 COMMISSIONING_REQUIRED` 请按下方故障排查生成初始化链接），并在控制台中添加及核对控制器与电表数据源。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#现场怎么部署)。


步骤 1 的服务处于健康状态。

### 故障排查

| 现象 | 处理 |
|------|------|
| 首次初始化返回 `403 COMMISSIONING_REQUIRED` | 非本机回环访问（含局域网/Tailscale 或 Docker 桥接端口转发下的 `localhost`）需生成一次性链接。请在部署主机按浏览器实际协议、主机、端口和 `/console/` 路径执行（如 `https://localhost:8280/console/` 或 `https://192.168.1.100:8280/console/`），并在 10 分钟内打开输出的链接：`docker exec missionpack_knn python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| 页面无法加载 | 确认步骤 1 已完成 |
| 主机/端口错误 | 远程部署时把地址换成设备 IP |
| 某个数据源显示离线 | 检查可达性与站号；走 RS-485 时检查波特率和接线极性 |

## 步骤 3: 电表、控制链路与告警调试 {#commissioning type=manual required=true verify=true config=devices/commissioning.yaml}

注册电表，在观察模式下运行预测；仅在隔离的测试控制器或模拟器上执行 Auto 写入、读回与故障回滚测试（Auto 循环在停止或切回 Observe 前会持续执行），测试后立即停止运行或切回 Observe。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/#现场怎么部署)。


- 步骤 2 的管理员账号；能看到电表本机显示（若仅用上游仓库 `Solution_HVAC_SmartControl` `tests/simulators/` 演练则指向模拟器，但电表本机核对与现场联锁签字仍需真实设备）；一位熟悉本机组的操作人员审阅推荐值。
- 执行 `docker inspect -f '{{.Config.Image}}' missionpack_knn` 查看镜像版本。确认版本为 `v1.8.1`，包含完整 SDM630 模板、回滚、告警、自定义中间变量、SI 诊断与配置包、网关 HH/H/L/LL 阈值告警与 SQLite 历史、Observe/Auto 预测模式与归档训练及 `@suharvest/ui-kit` v0.2.0 Seeed Studio UI。

### 打开写后核实（回滚）

写后核实默认关闭。（以下 `POST`/`PUT` 接口均需携带已登录会话 Cookie 以及与 `mp_csrf` Cookie 一致的 `X-CSRF-Token` 请求头。）请先停止当前预测运行（`POST /system/prediction-run/stop`——只要有运行中的任务，包括 `Observe` 模式，`PUT /system/prediction-run/config` 都会返回 `409`）。通过 `GET /system/prediction-run` 读取 `run_config` 中的可写字段（仅保留 `schema_version`、`model_version_id`、`model_artifact_sha256`、`dataset_contract_digest`、`interval_seconds`、`input_bindings`、`output_bindings`，剔除 `desired_enabled`、`reason` 等只读字段），并将以下字段合并进该 JSON 对象中（切勿单独发送此片段，且切勿在此复用 `"auto"`）：

```json
"execution_mode": "observe",
"rollback": { "enabled": true, "settle_seconds": 2.5 }
```

随后通过 `PUT /system/prediction-run/config` 保存，并通过 `POST /system/prediction-run/start` 传入包含 `"execution_mode": "observe"` 与 `rollback` 的同一份完整请求体启动（控制台的启动按钮不会携带 `rollback`，会将其重置为关闭）。在隔离的仅 Modbus 测试目标上切到 `Auto` 前，先在 `GET /system/prediction-run` 确认 `rollback_enabled` 为 `true`（回滚测试请仅配置合规的 Modbus 输出绑定，因为运行器会下发全部输出绑定而回滚仅跟踪合规的 Modbus 输出；请将命令回执与回滚日志逐点对账）。`settle_seconds`（0–30，默认 1.0）必须大于数据源的采集间隔，否则会误报读回不一致。在 `v1.8.1` 版本下，预测运行器的回滚目标不包含 BACnet 输出。

### 故障排查

| 现象 | 处理 |
|------|------|
| 电表模板导入被拒绝 | 模板最多 256 行，精简自定义模板 |
| 电压和频率看着合理但数值不对 | 在网页控制台的 Modbus 数据源/点位配置中切换浮点字序后重新读取 |
| 进口电能出现倒退 | 切换字序；或检查是否有两个数据源用不同站号轮询同一台电表 |
| 写入有 ACK 但读回始终不通过 | 检查点位质量，质量不为 good 时读回不会通过 |
| 回滚本身失败 | 会产生 critical 级 compensation-failed 告警。人工恢复机组，查清原因前不要重新开启写入 |
| 同一故障每次都开出新告警 | 对比两条告警的数据源与点位 id |

### 部署完成

### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/hvac-setpoint-control/)

#### 快速验证

1. `docker inspect -f '{{.Config.Image}}' missionpack_knn` 返回的是你打算运行的版本。
2. SDM630 的十个点位全部可读，电压、频率和进口电能与电表本机显示一致。
3. 进口有功电能只增不减，数据源重启后保持累计值。
4. 观察模式下跑完一个完整人流周期的预测，推荐值经机组操作人员审阅。
5. 控制台内已配置实际调试后的写入限值与输出策略，并在交接记录中完成现场工程师签字确认。
6. 在隔离的仅 Modbus 测试控制器或模拟器上（从不同的初始设定值出发），一次 Auto 写入产生了命令回执、写入确认后的新读回落在容差内且点位质量为 good，随后已切回 Observe 或停止运行。
7. 在隔离的仅 Modbus 测试控制器或模拟器上，写入已确认且延迟读回完成前断连（确认核验器收到 `bad` 或缺失样本而非缓存 `good` 值）触发 `source-offline`（并记录补偿结果）、读回不一致触发 `readback-mismatch` 与回滚、样本过期记录 `PREDICTION_SOURCE_SAMPLE_STALE` 且未下发写入，随后已切回 Observe 或停止运行。
8. 启用了北向上云时，`GET /system/runtime-metrics` 中的 `northbound.spool.queued` 为 0 且 `dropped` 未增加。

#### 需要导出的证据

交接记录包括：镜像版本；电表模板 id 与确认后的字序；批准的安全限值与批准人；已核实写入的命令审计记录；故障注入产生的回滚日志；告警历史。容器日志（`docker logs missionpack_knn`）会轮转覆盖，及时拷出。

#### 下一步

1. 先只在一个区域开启写入，观察满一个周期再扩大范围。
2. 为 critical 级 compensation-failed 告警配置通知。
3. 机组每次再平衡后重新批准安全限值。
