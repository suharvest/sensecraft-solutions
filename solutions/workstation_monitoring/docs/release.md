# 生产工位工时与物料监测：镜像发布与离线交付

发布日期：2026-12-23。版本：`0.1.0-ippfix`（基于 `0.1.0-rc1-jp62-r36.4.3` 叠加 IPP 修复层）。

当前 Solution ID 为 `workstation_monitoring`。运行标识与原部署目录的对应关系见[运维说明](operations.md#solution-naming)。

镜像仓库：`sensecraft-missionpack.seeed.cn/solution/jetson-worktime`。

```sh
docker pull --platform=linux/arm64 sensecraft-missionpack.seeed.cn/solution/jetson-worktime:0.1.0-ippfix
```

固定内容的镜像引用：

```text
sensecraft-missionpack.seeed.cn/solution/jetson-worktime@sha256:cbaecb34ca46965f46a5a03d8e2c7c799c14a171fb50dbd530e826688f601b15
```

`release-manifest.json` 固定了该版本的 `image_id`（`sha256:39c57511cfdd05c282d7cf71d43f995e9b983b166044b8d4306657c88b2259b6`）、全部 14 个根文件系统层摘要与 `registry_digest`，供 `release.py prepare` 校验。

离线部署可通过 `package.py export` 或 `solution-cli stage` 从已拉取的 `0.1.0-ippfix` 镜像生成离线包，并通过 `package.py install` 在无网设备导入（校验归档 SHA256、内部镜像 SHA256 与镜像层摘要）。（历史基线 `0.1.0-rc1-jp62-r36.4.3` 离线归档 `jetson-worktime-0.1.0-rc1-jp62-r36.4.3-arm64.tar.gz` 大小 2,934,038,936 字节，SHA256 `9fc3449479f33adf6747065895264f90a4ae63a91a250079d93266d415881416`。）

容器镜像未内置 `tzdata`：Web UI 使用浏览器本地时区；如需修改容器内系统日志时间偏移，可在 `TZ` 输入 POSIX 时区字符串（如 `CST-8`）。

在线一键部署使用本方案 guide 中的入口；首次部署不安装 Python 包或编译源码。兼容条件、数据备份、端口设置和故障恢复见 [运维文档](operations.md)；已验证范围与待补齐测试见 [验证记录](validation.md)。当前仍为 RC，不应将目标设备列表视为已经逐台验收。
