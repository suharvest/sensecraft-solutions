## 套餐: 多协议数据中枢 {#standard}

把 OPC UA、Modbus、BACnet/IP 和 MQTT 控制器接入同一套点位数据，在一个界面里读取和受控写入，并通过 MQTT 主题提供数据、命令和回执。

- **设备：** 运行服务的主机或 reComputer R1000 / R1100 / reTerminal DM；提供 OPC UA、Modbus、BACnet/IP 或 MQTT 数据的工业控制器。
- **软件：** Docker Engine 20.10 及以上，至少 4 GB 可用空间。
- **网络：** 主机能访问控制器网络和 `sensecraft-missionpack.seeed.cn`。

## 步骤 1: 部署多协议数据中枢 {#gateway type=docker_deploy required=true config=devices/gateway.yaml}

启动协议接入与数据服务。

### 部署目标 {#gateway_local type=local config=devices/gateway.yaml default=true}

部署到当前运行 SenseCraft Solution 的设备。在 Docker Desktop 上 BACnet/IP 广播发现可能不可用，需要手动填写 BACnet 地址，或改用远程部署。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/#现场怎么部署)。

![连接架构](gallery/architecture.svg)

1. 将当前设备接入控制器所在网络。
2. 保留默认管理界面（8280）和 MQTT（1883）端口，或在部署表单中改为未占用的端口。
3. 本机部署不挂载串口；需要 Modbus RTU 时可使用 Modbus TCP（或 RS-485 转以太网网关），或在部署后通过 Compose 覆盖文件映射 `devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` 及宿主机串口数字 GID（`stat -c '%g' /dev/ttyUSB0`）后重建，硬件验证完成前不要开启生产写控制。

### 故障排查

> 💡 **参数与深度排障：** 采集点位上限、南向驱动轮询间隔与北向 MQTT 格式，详见 [工程 Wiki · 参数实测与已知退化](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/#性能与实测数据)。


| 现象 | 处理 |
|------|------|
| Docker 不可用 | 启动 Docker Desktop 或 Docker Engine 后重试 |
| 8280 或 1883 端口被占用 | 在部署表单中选择其他端口 |
| 镜像下载失败 | 确认设备能访问 `sensecraft-missionpack.seeed.cn`，至少有 4 GB 可用空间 |
| 健康检查一直等待 | 执行 `docker logs missionpack-industrial-gateway` 查看原因 |

### 部署目标 {#gateway_edge type=remote device_name="reComputer R1000 / R1100 / reTerminal DM" config=devices/gateway.yaml}

通过 SSH 部署到控制器网络中的 reComputer R1000 / R1100 或 reTerminal DM。reTerminal DM 可以直接在本机触控屏上操作。

### 接线

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/#现场怎么部署)。


![连接架构](gallery/architecture.svg)

1. 将设备网口接入控制器网络，记录设备 IP。
2. 需要 Modbus RTU 时，可使用 Modbus TCP（或 RS-485 转以太网网关），或接上 USB 转 RS-485 适配器并在部署后通过 Compose 覆盖文件映射 `devices: ["/dev/ttyUSB0:/dev/ttyUSB0"]` 与宿主机串口数字 GID（`stat -c '%g' /dev/ttyUSB0`）后重建；硬件验证完成前不要开启生产写控制。
3. 输入设备的 SSH 地址和凭据，开始部署。（部署完成后，打开远程 HTTPS 控制台前请先按下方故障排查为 `<主机IP>` 配置证书 SAN 并核对指纹。）

### 故障排查

| 现象 | 处理 |
|------|------|
| SSH 连接失败 | 检查设备 IP、用户名、凭据和 SSH 服务 |
| 无法访问镜像仓库 | 检查 DNS 与防火墙是否允许访问 `sensecraft-missionpack.seeed.cn` |
| 管理界面打不开 | 在设备防火墙放行管理端口并确认容器健康；局域网/Tailscale 访问时，若已切换到 HVAC 预测控制请先撤防自动控制（切回 **Observe**），再用 `docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.project.working_dir"}} {{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack-industrial-gateway` 查出当前容器的 Compose 项目名、工作目录与配置文件路径，编辑生效 Compose 文件/覆盖文件中的 `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES`，将 `config_files` 中逗号分隔的全部文件按原顺序分别传入 `-f`，先执行 `docker compose --project-directory <dir> -p <project> -f ... config -q` 校验后再重建（`up -d`）（若原部署通过外部环境变量传入了自定义 `MISSIONPACK_HTTP_PORT`、`TZ` 或桥接模式 `MISSIONPACK_MQTT_PORT` 需在命令前保留；host 网络的 MQTT 端口来自已保存的 Broker 配置），重建后核对控制与安全配置再开启写入 |
| 从 `v1.6.8` 升级 | 替换容器前请先按下方 **从 `v1.6.8` 升级** 步骤完成备份与快照 |
| 首次初始化被拒（403） | 从非本机回环地址访问时（包括局域网/Tailscale，以及 Docker 桥接端口转发下的 `localhost`），请在部署主机生成一次性初始化链接（将 `--url` 替换为浏览器实际访问的地址与端口，如 `https://localhost:8280/console/` 或 `https://192.168.1.100:8280/console/`）并在 10 分钟内打开：`docker exec missionpack-industrial-gateway python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| BACnet 发现不到设备 | 选择 BACnet 所在网段的网卡，确认广播没有被阻断 |

### 从 `v1.6.8` 升级

（升级脚本依赖 `Bash 4+`、`Python 3.6+` 与支持 `config --format json` 及 `!override` 的 `Docker Compose v2.24.4+`。）替换 `v1.6.8` 容器前：先在旧控制台撤防自动控制（切回 **Observe** 模式）并关闭生产点位 `write_enabled` 与远程 MQTT 控制权限，预拉取 `v1.8.1` 与恢复辅助镜像 `alpine:3.20`，并在停机前使用完整的有序 `-f`（`NEW_COMPOSE_FILE` + 兼容覆盖文件）完成 `config -q` 与下方 Python 校验，记录 Compose 项目名、目录、全部有序配置文件（`COMPOSE_FILES`）、`DATA_VOL`、`NETWORK_MODE`、`NET_NAMES`、`CMD_JSON`、`EP_JSON`、`DEV_JSON`、`GRP_JSON` 与按 shell 转义的生效端口/时区（同时读取 host 模式的 `.Config.Env` 与桥接模式的 `.HostConfig.PortBindings`），备份全部生效 Compose 文件（`*.bak.$TS`），停机并快照 `/var/lib/missionpack`：

```bash
TS="$(date +%Y%m%d%H%M%S)" && OLD_IMG="$(docker inspect -f '{{.Config.Image}}' missionpack-industrial-gateway)" && COMPOSE_PROJECT="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' missionpack-industrial-gateway)" && COMPOSE_DIR="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' missionpack-industrial-gateway)" && COMPOSE_FILES="$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' missionpack-industrial-gateway)" && DATA_VOL="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/missionpack"}}{{.Name}}{{end}}{{end}}' missionpack-industrial-gateway)" && NETWORK_MODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' missionpack-industrial-gateway)" && PORT_BINDINGS="$(docker inspect -f '{{json .HostConfig.PortBindings}}' missionpack-industrial-gateway)" && NET_NAMES="$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' missionpack-industrial-gateway)" && CMD_JSON="$(docker inspect -f '{{json .Config.Cmd}}' missionpack-industrial-gateway)" && EP_JSON="$(docker inspect -f '{{json .Config.Entrypoint}}' missionpack-industrial-gateway)" && IMG_CMD="$(docker image inspect -f '{{json .Config.Cmd}}' "$OLD_IMG")" && IMG_EP="$(docker image inspect -f '{{json .Config.Entrypoint}}' "$OLD_IMG")" && DEV_JSON="$(docker inspect -f '{{json .HostConfig.Devices}}' missionpack-industrial-gateway)" && GRP_JSON="$(docker inspect -f '{{json .HostConfig.GroupAdd}}' missionpack-industrial-gateway)" && MOUNTS_JSON="$(docker inspect -f '{{json .Mounts}}' missionpack-industrial-gateway)" && ENV_JSON="$(docker inspect -f '{{json .Config.Env}}' missionpack-industrial-gateway)" && HP="$(docker inspect -f '{{with index .HostConfig.PortBindings "8280/tcp"}}{{(index . 0).HostPort}}{{end}}' missionpack-industrial-gateway)" && MP="$(docker inspect -f '{{with index .HostConfig.PortBindings "1883/tcp"}}{{(index . 0).HostPort}}{{end}}' missionpack-industrial-gateway)" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_FILES" && test -n "$DATA_VOL" && test -n "$NETWORK_MODE" && printf '%s' "$ENV_JSON" | python3 -c "import json,os,sys; vs=[l.split('=',1)[1] for l in (json.load(sys.stdin) or []) if l.startswith('MISSIONPACK_DATA_DIR=')]; sys.exit(0 if all(v=='' or (v.startswith('/') and ('/'+os.path.normpath(v).lstrip('/'))=='/var/lib/missionpack') for v in vs) else 'unsupported MISSIONPACK_DATA_DIR')" && cd "$COMPOSE_DIR" && BACKUP_DIR="$COMPOSE_DIR/gw-data.bak.$TS" && ! test -e "./gw-env.$TS" && ! test -L "./gw-env.$TS" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "./gw-env.$TS" && (IFS=','; for f in $COMPOSE_FILES; do test -f "$f" && ! test -e "$f.bak.$TS" && ! test -L "$f.bak.$TS" && cp -pL "$f" "$f.bak.$TS" && test -f "$f.bak.$TS" && ! test -L "$f.bak.$TS" || exit 1; done) && (umask 077 && printf 'TS=%q\nOLD_IMG=%q\nCOMPOSE_PROJECT=%q\nCOMPOSE_DIR=%q\nCOMPOSE_FILES=%q\nDATA_VOL=%q\nBACKUP_DIR=%q\nNETWORK_MODE=%q\nexport NET_NAMES=%q\nexport PORT_BINDINGS=%q\nexport CMD_JSON=%q\nexport EP_JSON=%q\nexport IMG_CMD=%q\nexport IMG_EP=%q\nexport DEV_JSON=%q\nexport GRP_JSON=%q\nexport MOUNTS_JSON=%q\n' "$TS" "$OLD_IMG" "$COMPOSE_PROJECT" "$COMPOSE_DIR" "$COMPOSE_FILES" "$DATA_VOL" "$BACKUP_DIR" "$NETWORK_MODE" "$NET_NAMES" "$PORT_BINDINGS" "$CMD_JSON" "$EP_JSON" "$IMG_CMD" "$IMG_EP" "$DEV_JSON" "$GRP_JSON" "$MOUNTS_JSON" >> "./gw-env.$TS" && printf '%s' "$ENV_JSON" | HP="$HP" MP="$MP" python3 -c "import json,os,shlex,sys; env=dict(l.split('=',1) for l in (json.load(sys.stdin) or []) if '=' in l); [print(f'export {k}={shlex.quote(env[k])}\nexport OLD_{k}={shlex.quote(env[k])}') for k in ('MISSIONPACK_HTTP_PORT','MISSIONPACK_MQTT_PORT','TZ') if k in env]; hp=os.environ.get('HP') or env.get('MISSIONPACK_HTTP_PORT') or '8280'; mp=os.environ.get('MP') or env.get('MISSIONPACK_MQTT_PORT') or '1883'; print(f'export OLD_MISSIONPACK_HTTP_PORT={shlex.quote(hp)}\nexport OLD_MISSIONPACK_MQTT_PORT={shlex.quote(mp)}'); os.environ.get('HP') and print(f'export MISSIONPACK_HTTP_PORT={shlex.quote(hp)}'); os.environ.get('MP') and print(f'export MISSIONPACK_MQTT_PORT={shlex.quote(mp)}')" >> "./gw-env.$TS") && docker pull sensecraft-missionpack.seeed.cn/solution/missionpack-knn:v1.8.1 && (docker image inspect alpine:3.20 >/dev/null 2>&1 || docker pull alpine:3.20)
```

停机前，在 `"$COMPOSE_DIR"` 放入对应网络模式的 `v1.8.1` Compose 文件（桥接模式用 `docker-compose.yml`，host 模式用 `docker-compose.host.yml`）、设好 `NEW_COMPOSE_FILE`，并执行独立预检校验（`config -q` + Python 检查）。**手动切换**保持 `APP_REPLACE=0`（默认），使用原 `COMPOSE_PROJECT`、`COMPOSE_DIR` 与有序覆盖 `-f` 文件；若计划使用 **SenseCraft 应用内替换**（应用仅以 `APP_PROJECT=multi_protocol_gateway` 与目标目录部署所选目标对应的单个打包 Compose 文件——`APP_TARGET=bridge` 用 `assets/docker/docker-compose.yml`，`APP_TARGET=host` 用 `assets/docker/docker-compose.host.yml`——并传入表单填写的 `APP_HTTP_PORT`、`APP_MQTT_PORT`、`APP_TZ`，会丢弃原 `-f` 覆盖文件），请将 `NEW_COMPOSE_FILE` 设为对应目标的打包文件并设置 `APP_REPLACE=1 APP_TARGET=bridge|host APP_PROJECT=multi_protocol_gateway APP_DIR="<app_compose_dir>" APP_HTTP_PORT="<表单HTTP端口>" APP_MQTT_PORT="<表单MQTT端口>" APP_TZ="<表单时区>"`（默认 `8280`、`1883`、`Asia/Shanghai`）运行下方预检，使实际应用表单输入覆盖旧容器保存的环境变量，仅当该预检通过时方可使用应用内替换：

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

仅在预检通过后，先确认 `$BACKUP_DIR` 与 `${BACKUP_DIR}.tmp` 不存在（若上次失败遗留了 `${BACKUP_DIR}.tmp` 请先清理或移走），再停机并导出 `/var/lib/missionpack` 快照：

```bash
! test -e "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && ! test -e "${BACKUP_DIR}.tmp" && ! test -L "${BACKUP_DIR}.tmp" && docker stop -t 30 missionpack-industrial-gateway && mkdir -m 0700 "${BACKUP_DIR}.tmp" && docker cp missionpack-industrial-gateway:/var/lib/missionpack/. "${BACKUP_DIR}.tmp/" && test -n "$(find "${BACKUP_DIR}.tmp" -type f -size +0c -print -quit)" && ! test -e "${BACKUP_DIR}.tmp/.snapshot-ok" && ! test -L "${BACKUP_DIR}.tmp/.snapshot-ok" && python3 -c "import os,sys; os.close(os.open(sys.argv[1], os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600))" "${BACKUP_DIR}.tmp/.snapshot-ok" && mv "${BACKUP_DIR}.tmp" "$BACKUP_DIR" && ls -lhR "$BACKUP_DIR"
```

在执行**手动切换**或 **SenseCraft 应用内替换**中的任意一种方式前，先独立核验已完成备份的目录与 `.snapshot-ok` 标记：

```bash
test -d "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && test -f "$BACKUP_DIR/.snapshot-ok" && ! test -L "$BACKUP_DIR/.snapshot-ok" && test -n "$(find "$BACKUP_DIR" -type f -size +0c -print -quit)"
```

手动部署 `v1.8.1` 时（若在新 shell 中操作，请先 `cd` 进入原 `<compose_dir>` 并按 `gw-env.<ts>` 文件名设置 `TS=<ts>`），复跑上方有序 `-f` 预检校验、再次确认完整备份存在并写入限权持久化快照文件（`docker-compose.v181.$TS.json`）后再启动（仅当上方独立备份校验已通过，且使用所选目标对应的打包 Compose 文件与实际 SenseCraft 表单值（`APP_HTTP_PORT`、`APP_MQTT_PORT`、`APP_TZ`）跑通 `APP_REPLACE=1 APP_TARGET=bridge|host` 预检时，方可使用 SenseCraft 应用内替换）：

```bash
(set -a && test -n "$TS" && test -f "./gw-env.$TS" && ! test -L "./gw-env.$TS" && . "./gw-env.$TS" && set +a && test -n "$COMPOSE_DIR" && test -n "$COMPOSE_PROJECT" && test -n "$COMPOSE_FILES" && test -n "$NEW_COMPOSE_FILE" && test -f "$NEW_COMPOSE_FILE" && test -n "$V181_CFG_SHA" && test -d "$BACKUP_DIR" && ! test -L "$BACKUP_DIR" && test -f "$BACKUP_DIR/.snapshot-ok" && ! test -L "$BACKUP_DIR/.snapshot-ok" && test -n "$(find "$BACKUP_DIR" -type f -size +0c -print -quit)" && IFS=',' && first=0 && set -- && for f in $COMPOSE_FILES; do if [ "$first" -eq 0 ]; then first=1 && set -- -f "$NEW_COMPOSE_FILE"; else set -- "$@" -f "$f"; fi; done && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config -q && CFG_JSON="$(docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" "$@" config --format json)" && printf '%s' "$CFG_JSON" | V181_CFG_SHA="$V181_CFG_SHA" python3 -c "import hashlib,os,sys; sys.exit(0 if hashlib.sha256(sys.stdin.buffer.read()).hexdigest()==os.environ['V181_CFG_SHA'] else 'config changed since preflight')" && (umask 077 && ! test -d "$COMPOSE_DIR/docker-compose.v181.$TS.json" && ! test -L "$COMPOSE_DIR/docker-compose.v181.$TS.json" && TMP_V181="$(mktemp "$COMPOSE_DIR/.v181.$TS.XXXXXX")" && printf '%s' "$CFG_JSON" > "$TMP_V181" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_V181" "$COMPOSE_DIR/docker-compose.v181.$TS.json" && test -f "$COMPOSE_DIR/docker-compose.v181.$TS.json") && docker compose --project-directory "$COMPOSE_DIR" -p "$COMPOSE_PROJECT" -f "$COMPOSE_DIR/docker-compose.v181.$TS.json" up -d)
```

若替换失败（若在新 shell 中操作，请先 `cd` 进入原 `<compose_dir>` 并按 `gw-env.<ts>` 文件名设置 `TS=<ts>`）：从原编排中解析实际卷键名（`VOL_KEY`），用 `!override` 生成 `docker-compose.restore.${RETRY_TS}.yml`（完整保留原 `"$DATA_VOL"`），在创建或写入 `"$RESTORE_VOL"` **之前**先完成回滚编排校验（`config -q` + Python 检查），随后创建 `"$RESTORE_VOL"`、恢复 `"$BACKUP_DIR"`、确认容器已停止并移除，携带 `-f "$RESTORE_OVR"` 重启旧版 `*.bak.$TS` 编排（后续对该回退实例操作均需保留 `-f "$RESTORE_OVR"`），并核验原有 `http://` 客户端连通并确认生产 `write_enabled` 与远程 MQTT 控制权限在回退核验完成前保持关闭：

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

升级成功后：按上方故障排查配置 `MISSIONPACK_TLS_IP_ADDRESSES` / `MISSIONPACK_TLS_HOSTNAMES`，在部署主机核对指纹（`docker exec missionpack-industrial-gateway python -m app_server.cli.tls status --fingerprint`），导出当前生效的公钥证书并导入客户端信任库（`! test -d ./gateway.crt && ! test -L ./gateway.crt && TMP_CRT="$(mktemp ./.gateway.crt.XXXXXX)" && docker exec missionpack-industrial-gateway python -c "from pathlib import Path; from app_server.security.tls_material import load_active_bundle; print(Path(load_active_bundle().cert_path).read_text())" > "$TMP_CRT" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_CRT" ./gateway.crt && test -f ./gateway.crt`），将 `http://` 地址更新为 `https://`；若现场此前使用了预测功能，请在 **系统管理 → 工作模式** 中切回 **HVAC 预测控制**（无已保存工作模式时 `v1.8.1` 默认为 **Data Hub**、预测控制关闭；若已有已保存的工作模式则优先沿用该保存值），并在核对控制、安全配置并确认 `write_enabled` 与远程 MQTT 控制权限在升级核验完成前保持关闭后，再开启写入。

## 步骤 2: 配置统一接入与数据服务 {#dashboard type=web_dashboard required=true config=devices/dashboard.yaml}

打开管理界面，创建管理员账号，接入第一台控制器。

1. 远程或局域网访问前，请先按上方故障排查为设备 IP/主机名配置证书 SAN、在部署主机核对指纹（`docker exec missionpack-industrial-gateway python -m app_server.cli.tls status --fingerprint`）并信任证书，再打开 `https://<主机IP>:<端口>` 创建首个管理员账号（若返回 403 请按上方故障排查生成初始化链接）。
2. 打开 **接入**，点击 **添加**，选择 OPC UA、Modbus、BACnet/IP 或 MQTT，配置控制器。
3. 运行自动发现，只确认需要的点位；发现不可用或不完整时手动添加点位。
4. 打开 **点位**，确认实时值与数据质量后再授予写权限。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/#现场怎么部署)。


步骤 1 的服务处于健康状态。

### 故障排查

| 现象 | 处理 |
|------|------|
| 首次初始化返回 `403` | 从非本机回环地址访问时（含局域网/Tailscale 或 Docker 桥接端口转发下的 `localhost`），请在部署主机按浏览器实际协议、主机、端口和 `/console/` 路径生成一次性链接并在 10 分钟内打开：`docker exec missionpack-industrial-gateway python -m app_server.cli.commissioning --url "https://192.168.1.100:8280/console/" --ttl 600` |
| 首次访问提示自签名证书 | 先在部署主机核对指纹（`docker exec missionpack-industrial-gateway python -m app_server.cli.tls status --fingerprint`）并导出公钥证书导入信任库（`! test -d ./gateway.crt && ! test -L ./gateway.crt && TMP_CRT="$(mktemp ./.gateway.crt.XXXXXX)" && docker exec missionpack-industrial-gateway python -c "from pathlib import Path; from app_server.security.tls_material import load_active_bundle; print(Path(load_active_bundle().cert_path).read_text())" > "$TMP_CRT" && python3 -c "import os,sys; os.replace(sys.argv[1],sys.argv[2])" "$TMP_CRT" ./gateway.crt && test -f ./gateway.crt`，详见上方 **从 `v1.6.8` 升级**） |
| 页面无法加载 | 等步骤 1 报告健康，再核对管理界面端口 |
| 发现结果里缺少某个点位 | 手动添加该点位并核对协议地址 |
| 控制命令被拒绝 | 检查点位写权限、数据质量、安全规则和命令回执 |
| MQTT 控制不可用 | 启用 TLS 并配置有控制权限的身份；明文模式只允许遥测 |

### 部署完成

#### 后续步骤
- [查看完整工程 Wiki 与二次开发指南](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/)

- 打开 **北向数据服务**，配置内置 MQTT Broker，查看点位、在线状态、命令与回执主题。
- 需要预测时，先在 **系统管理 → 工作模式** 中切换为 **HVAC 预测控制**，再打开 **预测控制** 导入 CSV 数据并配置输入/输出点位。

## 步骤 3: 北向上云并验证断网补传 {#northbound type=manual required=false}

把网关数据发到外部或云端 MQTT Broker，Broker 断网时数据缓存在本地，重连后按序补传。只用步骤 2 的内置 Broker 时跳过本步骤。

### 前置条件

> 📖 **工程与技术参考：** 现场工勘约束与物理接线细节，请参阅 [工程 Wiki · 现场部署规范](https://wiki.seeedstudio.com/cn/solutions/industrial-protocol-gateway/#现场怎么部署)。


- 步骤 2 的管理员账号。
- 一个可访问的外部 MQTT Broker 及其 CA 证书。需要 TLS 1.2 及以上；生产环境不允许明文连接。
- 在管理接口中完成配置和启动：`PUT /system/northbound-publish/config`（Broker 地址、主题前缀、缓存上限、TLS 证书），`POST /system/northbound-publish/start`。

### 故障排查

| 现象 | 处理 |
|------|------|
| `/system/northbound-publish/status` 返回 404 | 确认运行中的镜像为 `v1.8.1`（`missionpack-knn:v1.8.1` 已包含北向上云功能） |
| 启动时报传输错误 | 提供 TLS 证书，生产环境不允许明文 |
| 状态显示 running 但未 connected | 检查 Broker 可达性、凭据，以及 CA 证书是否匹配 Broker 证书 |
| `queued_bytes` 持续增长且不排空 | 链路仍未恢复，或缓存已满开始丢弃旧数据；查看 `dropped` 与 `oldest_age_seconds` |
| Broker 重启后云端缺消息 | 使用带持久化的 Broker 和持久订阅会话 |

### 部署完成

#### 快速验证

1. `GET /system/northbound-publish/status` 返回 running、connected。
2. 云端订阅 `<前缀>/{gateway}/telemetry`，能收到含 `message_id`、`gateway_id` 和 `samples` 的消息。
3. 停掉 Broker，`/system/runtime-metrics` 中的 `northbound.spool.queued` 持续增长。
4. 重启 Broker，`northbound.spool.queued` 回到 0，`dropped` 没有增加。
5. `<前缀>/{gateway}/status` 主题恢复为 online。

#### 运行容量 soak

在目标设备上克隆上游仓库后执行：

```
uv run python scripts/r14_capacity_soak.py --profile release \
  --evidence-root log/r14-capacity-evidence --run-id "release-$(date -u +%Y%m%dT%H%M%SZ)"
```

`release` 档运行 24 小时，`capacity-smoke` 档运行 180 s。`verdict.json` 报告 `passed=true` 即通过。

#### 下一步

1. 按最长断网时长设置缓存上限。
2. 云端消费方按 `message_id` 去重，补传的消息可能重复。
3. 对 `northbound.spool.dropped` 与 `oldest_age_seconds` 设告警。

#### 协议能力边界

| 协议 | 当前边界 |
|------|----------|
| OPC UA | 数据源配置、浏览/手动点位、实时读取和受控写入 |
| Modbus TCP | 手动点位、站号扫描、实时读取和受控写入 |
| BACnet/IP | Who-Is 发现、手动点位、ReadProperty，以及带优先级的 WriteProperty 与 Null 释放。**不支持** COV 订阅、BBMD/外部设备注册和 MS-TP |
| MQTT 数据源 | 明确的主题映射与有界的主题观察 |
| Modbus RTU/RS-485 | 需通过 Compose 覆盖文件映射 `/dev/ttyUSB0` 与宿主机串口数字 GID（`group_add`）——或改用 Modbus TCP / RS-485 转以太网网关——并完成 USB 硬件验证 |
| 北向 MQTT 上云 | 批量遥测、健康与状态、心跳、断网缓存与有序补传（`v1.8.1` 已包含） |
| 北向主题契约 | MissionPack v1 主题；不支持 Sparkplug B |
