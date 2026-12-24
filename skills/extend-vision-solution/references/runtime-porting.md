# 运行时移植细节

SKILL.md Phase 2 讲原则，这里是具体的坑和配置。

## 1. 厂商库从宿主挂载，不要 baked 进镜像

NPU 用户态库必须和板子上的内核驱动版本匹配。镜像里固定一份，换块板子就崩。

```yaml
volumes:
  - /usr/lib/librknnrt.so:/usr/lib/librknnrt.so:ro     # RK
  - /usr/lib/libhailort.so.4.21.0:/usr/lib/...:ro      # Hailo，ABI 锁版本
```

**Python 包不要直接挂载到镜像的 site-packages。** 厂商包常以 wheel 形式装在 venv 或
`~/.local`，源路径不存在时 **Docker 会创建一个空目录**并覆盖掉镜像自带的包，容器崩溃循环。
正确做法：部署时把需要的包**拷贝**到一个暂存目录再挂载。

## 2. PYTHONPATH 要追加，不要覆盖

镜像若把 apt 装的模块靠 `PYTHONPATH` 串起来，你覆盖它就切断了所有 apt 模块：

```yaml
PYTHONPATH: /host-pysite:/usr/lib/python3/dist-packages   # 追加
```

## 3. GStreamer 硬件解码的三个坑

硬件解码源放在基座里维护。下面三条用于给基座新增解码源，或排查镜像里基座的解码源起不来。

1. **`h264parse` 在 `gstreamer1.0-plugins-bad` 里**，基础镜像通常没有。装整个包会拉 ~300 个
   依赖（+500 MB），用 builder stage 只拷 `libgstvideoparsersbad.so` + `libgstcodecparsers`。
2. **厂商插件（如 `mppvideodec`）要连同它链接的 soname 一起拷**，`find | head -1` 可能抓到
   `.so.0` 而插件要的是 `.so.1`——拷全部版本。
3. **GStreamer 会缓存插件扫描结果**（`/root/.cache`），新暂存的插件不会被重新发现。
   给该目录挂 tmpfs。

## 4. 镜像瘦身：先看依赖链再删

用 `docker history` 找大层，用 `apt-cache rdepends --installed` 追依赖链。本项目实测：
`gir1.2-gst-plugins-base-1.0` 经 `libgstreamer-gl1.0-0 → libgl1 → mesa → libllvm15` 拖进
**150 MB OpenGL 栈**，而应用只把视频解成 RGB 数组，从不碰 OpenGL。

另一个常见浪费：`COPY /wheels` 后 `RUN pip install && rm -rf /wheels`——**删除只是新层标记
不可见，wheel 仍在镜像里**。改用 BuildKit 的 `RUN --mount=type=bind,from=builder`。

## 5. Jetson：不要用推理框架跑 engine

用 ultralytics 执行 `.engine` 会把 torch 750 MB + polars 154 MB + scipy 109 MB +
onnx 77 MB + sympy 57 MB 拖进镜像——**1.15 GB 依赖，只为执行一个宿主 TensorRT 本来就能执行的
plan**，而 compose 通常早就把宿主的 TRT 绑定挂进容器了。直连 TRT 后镜像 2.4 GB → 233 MB，
吞吐反而升了（少了张量往返），检测结果逐框相同。

直连时的四个非显然点：

- **显存管理用 ctypes 绑宿主 `libcudart`**（约 100 行）。pycuda 要现场编译，
  cuda-python 又是一个要钉版本的 wheel，torch 正是要去掉的东西
- **ultralytics 导出的 `.engine` 不是裸 plan**，是 `<4字节小端长度><JSON元数据><plan>`，
  整个文件喂给 `deserializeCudaEngine` 会挂在 magic-tag 断言上
- **输出头是原始 `[1,84,8400]`**，解码和 NMS 要自己写（约 40 行 numpy）。
  别信"输出已经是解码好的框"这类注释，**先把 binding 形状打出来确认**
- **base 镜像 Python 版本必须匹配宿主 TRT 绑定**（JetPack 6 = CPython 3.10 → `ubuntu:22.04`），
  且要显式 `ENV NVIDIA_VISIBLE_DEVICES=all`——CUDA base 会继承，裸 ubuntu 不会，
  缺了它 nvidia runtime 不注入 `/dev/nvmap`，即使传了 `--runtime nvidia` 也会 CUDA error 999

**多路时还有两条**（单路看不出来，加第二台摄像头才暴露）：
stream 要 `cudaStreamCreateWithFlags(cudaStreamNonBlocking)`，否则各路会因与 legacy default
stream 隐式同步而互相串行化，**不报错、只是吞吐消失**；主机暂存要 `cudaHostAlloc` 页锁定内存，
可分页内存会让"异步"拷贝退化成走驱动暂存路径。

## 6. 两个会咬人的通用坑

- **`cv2.VideoCapture.read()` 不是线程安全的。** FFmpeg 后端上并发调用会触发
  `Assertion fctx->async_lock failed at libavcodec/pthread_frame.c:175` 并**直接 abort 进程**
  （不是抛异常，catch 不住）。基座的 `cv2_ffmpeg` 源已用单线程独占 read 处理；方案仓库不要再写一份
- **registry 有请求体上限。** 实测某 Tengine 反代在 268 MB（过）和 921 MB（413 拒绝）之间。
  镜像单层过大推不上去，这会反过来影响架构决策——**提前问清楚上限**，
  不要等做完才发现发布不了
