## 这个方案能帮你做什么

这个方案用 AI 摄像头记录顾客走动轨迹，生成人流分布图，显示门店哪些区域人流多、哪些区域人流少。

硬件有两条路径：单台 reCamera，或 IP 摄像头 + AI 盒子覆盖更多路数。两者跑同一套算法。

## 核心价值

| 好处 | 具体说明 |
|------|---------|
| 找出热门区域 | 直接看图就知道哪个货架前人多，不用调监控一帧帧看 |
| 发现冷清死角 | 哪条过道没人走、哪个角落被忽略，一目了然 |
| 对比不同时段 | 早中晚客流分布不同，周末和工作日也有差异，历史数据随时调取 |
| 设备灵活选 | reCamera 单台即用，IP 摄像头 + AI 盒子多路覆盖——按预算和路数需求自由搭配 |

## 适用场景

| 场景 | 怎么用 |
|------|--------|
| 零售门店 | 看哪个货架前顾客停留最久，把主推商品放到热门位置 |
| 连锁门店扩展 | 先用 reCamera 在一家店验证效果，再用 IP 摄像头 + AI 盒子铺开到其他门店 |
| 已有摄像头升级 | 手上有 IP 摄像头，加个 AI 盒子就能开启热力图分析，不用换设备 |
| 展厅展馆 | 找出最热门的展品和参观路线，优化下次布展方案 |

## 使用须知

### 安装位置

- 摄像头需架高俯拍，覆盖要统计的区域
- 所有设备需连接同一局域网

### 单路部署建议

- 摄像头距离目标物 3-5 米
- 目标物在画面中尺寸建议 >30×30 像素

> 📖 **工程与技术参考：** 完整架构、实测基准与退化边界，详见 [工程 Wiki · 人流热力图与 Grafana 看板](https://wiki.seeedstudio.com/cn/solutions/retail-heatmap-grafana/)。

### 进店人数怎么数

| 做法 | 怎么算 | 实测 |
|------|--------|------|
| 画进出线 | 走过线才算一人，方向决定进或出 | 商场走廊录像 24 分钟，真实过线 112 次：数对 108 次，漏 4 次，多数 23 次 |
| 不画线 | 画面里每出现一条新轨迹算一人 | 65 秒货架通道，6 个人互相遮挡：数出 8～11 人 |

- **要准确的进店人数，请画进出线。** 不画线时，互相遮挡的人会被重复计数。
- 在 reCamera 和 reCamera Pro 上，进出线在应用设置页里画。
- 在 AI 盒子上，进出线写在检测端机器的文件里，写完重启检测端容器。重新部署会保留它：
  - 瑞芯微：`~/retail-vision-rknn/rk_deploy/rknn-config/config.json`，加一项 `"entry_line": {"a": [x1, y1], "b": [x2, y2], "ab_in": true}`
  - Jetson：`~/retail-vision-jetson/jetson_deploy/jetson-config/config.json`，写法相同
  - Hailo：compose 文件旁边的 `.env`，写 `ENTRY_LINE=x1,y1,x2,y2,true`
  - 坐标是 0～1 的比例，按上下补边后的正方形画面算：16:9 画面里高度为 `h` 的点，写成 `0.219 + 0.5625 × h`，横坐标不变。a 在画面左边、b 在右边、`ab_in` 为 `true` 时，从画面下方走到上方算进店；方向反了就把 `ab_in` 改成 `false`
- 看板上的 `Entries Today` 从现场时区的零点开始累加。检测端离线期间：没重启的，恢复后补上；重启过的，重启前没上报的部分会丢失。离线跨过零点超过 1 小时的，从恢复后开始算。
- `speed_m_s` 是按画面位移估算的速度，人正对或背对镜头走时会严重偏低。看板不使用它。

### 从旧版本更新

- 看板装在运行本应用的这台电脑上时，先停掉旧看板再部署，否则会提示端口被占用：`docker stop recamera-influxdb recamera-grafana recamera-heatmap recamera-go2rtc recamera-mosquitto recamera-telegraf`。历史数据、标定和看板设置会保留。
- 进出线附近徘徊不再反复计数，进店人数会变少；`Entries Today` 不再包含前几天的累计。
- 速度和驻足状态的算法有调整，**更新前后的数据不能直接对比**，历史数据不会重算。请记下更新日期，对比客流时分开看。
- 更新会重启检测端，进店累计从零开始，`Entries Today` 不受影响。
- **瑞芯微和 Jetson 以前把进和出弄反了**，这次改正。手动写过 `entry_line` 的：通过本方案更新时，`ab_in` 会自动取反，计数方向和更新前一致；自己换镜像的，请手动把 `ab_in` 取反。
- reCamera Pro 的这些改进稍后随应用更新提供，本次不变。

## 方案对比

| 方案 | 核心设备 | 摄像头路数 | 适合谁 |
|------|----------|------------|--------|
| **AI 摄像头（`ai_camera`）** | reCamera Pro（应用中心 `retail-vision`）或 reCamera 2002（原生 `retail-vision`）+ reComputer R1100（或 Linux Docker 主机） | 每台 1 路 | 快速单点位客流进出统计、浏览/驻足/求助状态监测与 Grafana 热力图看板（reCamera Pro 留空 `mqtt_host` 时亦可在设备页面预览） |
| **IP 摄像头 + AI 盒子（`rk` / `hailo` / `jetson`）** | 现有 IP 摄像头 + 瑞芯微 NPU / Hailo-8 / Jetson 盒子 | 每台盒子多路 | 大面积覆盖，利旧现有 RTSP 摄像头 |

> **Home Assistant / MQTT 对接说明：** `ai_camera` 套餐（覆盖 reCamera Pro 与 reCamera 2002）默认包含必选的 InfluxDB + Grafana + Mosquitto 后端部署步骤（步骤 1）与看板验证。由于 `retail-vision` 在 1883 端口发布标准 MQTT JSON，包含区域计数（`zone.entry_count`、`zone.exit_count`、`zone.browsing_count`、`zone.engaged_count`、`zone.assist_count`）与单人状态（`persons[].state`），Home Assistant 或其他业务系统可直接订阅同一 broker，与 Grafana 并行消费数据。如果现场仅需单机摄像头而不部署后端 Docker 栈，可直接通过 reCamera 2002 控制台画廊（`recamera_ecosystem`）或 reCamera Pro 应用中心安装 `retail-vision`，并将其 MQTT 指向已有 broker。

## 数据契约

所有检测端——reCamera、reCamera Pro、Jetson、瑞芯微、树莓派 + Hailo——都把结果发到后端的 MQTT broker，自己不写 InfluxDB。Telegraf 是唯一的写入方，所以一个看板覆盖所有来源，新增一类设备只需要实现一种消息格式。

| 通道 | 主题 | 内容 |
|------|------|------|
| 分析数据 | `<安装点>/retail-vision/results/<摄像头编号>` | 每个发布周期（默认 1 秒）一条批量 JSON：区域计数 + 每个跟踪对象一条记录 |
| 在线状态 | `<安装点>/retail-vision/status` | `online` / `offline`，retained |

Payload 就是 VisionPayload——reCamera 上 `retail-vision` C++ 应用已经在发的格式：

```json
{
  "timestamp": 1709500000000, "frame_width": 1280, "frame_height": 720,
  "zone": {"occupancy_count": 3, "browsing_count": 1, "engaged_count": 1,
           "assist_count": 0, "avg_dwell_time": 8.5,
           "entry_count": 12, "exit_count": 10},
  "persons": [{"slot": 0, "track_id": 7, "state": "engaged",
               "cx_pct": 41.2, "cy_pct": 63.8, "dwell_duration": 5.2}]
}
```

`<安装点>` 只是主题的第一段，用来在同一个 broker 上区分多个站点，填门店名、楼层名或房间名都可以。批量发送是必要的：按"每个检测框一条消息"发，broker 的消息速率等于 人数 × 摄像头数 × 帧率，一个站点接入多台设备后最先扛不住的就是这里。

有三个字段是为具体问题存在的。`slot` 是这个人在批次里的下标——同一条消息里所有人共享一个时间戳，没有区分标签的话 InfluxDB 会把它们覆盖成每帧一条；用下标而不是 `track_id`，是为了让标签基数被"单帧人数"限制住，而不是随部署时长无限增长。`cx_pct` / `cy_pct` 是归一化中心点，这样一次平面图校准对任何分辨率的传感器都成立。

### 算力与成本说明

- 算力消耗轻：每个盒子本地计算，服务器只做数据汇总
- IP 摄像头 + AI 盒子方案的路数能力取决于盒子推理性能（按算力弹性扩展）
- 全本地运行，无云费用
