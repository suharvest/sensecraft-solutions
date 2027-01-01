## Preset: Linux Host + Voice Host (Jetson / RK3588) {#rpi_jetson}

An ARM64 Linux host runs Home Assistant, and a voice host understands speech and generates the spoken replies; questions other than device control are answered by an LLM. The two devices work together on the same local network.

| Device | Purpose |
|--------|---------|
| ARM64 Linux host (64-bit OS, 8GB RAM) | Runs Home Assistant |
| Voice host (any one from the table below) | Local speech recognition and speech synthesis |
| Home Assistant Connect ZBT-2 | Connects Zigbee devices |
| Home Assistant Voice Preview Edition | Voice terminal in the room |

| Voice host | Answers questions other than device control with |
|------|------|
| reComputer J40 (Jetson Orin NX 16GB) | An LLM running on the device |
| reComputer RK3588 (16GB) + RK1828 accelerator card | An LLM running on the card |
| reComputer J30 (Jetson Orin Nano 8GB) | The cloud LLM service you enter |

**What you'll get:**
- Control lights and other devices by voice in Chinese or English, with a median 0.12 s from end of speech to recognized text
- Ask questions such as "Is it a good day to open the windows?" and get an answer from the LLM; device commands are still executed locally by Home Assistant
- Zigbee sensors and switches in Home Assistant
- The same devices in the Home app and Siri on iPhone

**Requirements:** Both devices on the same local network · Internet access on the voice host's first start to download the models · For a cloud LLM: the address, model name and API key of an OpenAI-compatible LLM service

## Step 1: Deploy Home Assistant {#rpi_deploy type=docker_deploy required=true config=devices/ha_rpi.yaml}

Install Home Assistant on the ARM64 Linux host.

### Prerequisites

- The host runs a 64-bit Linux OS and has at least 8 GB of free disk
- The ZBT-2 can be added later: leave "ZBT-2 device path" empty, then fill in the path and deploy again once the ZBT-2 is plugged in

### Wiring

1. Connect the ARM64 Linux host to the local network and power it on
2. Plug the ZBT-2 into a USB port on the host; run `ls /dev/serial/by-id/` on the host and enter the listed path as "ZBT-2 device path"
3. The default port is 8123; if another program on the host already uses 8123, enter a different port
4. Click Deploy

### Deployment Complete

1. Open **http://\<host-ip\>:8123** in your browser (use your port if you changed it); the first start takes a moment
2. Follow the prompts to create the administrator account

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Port already in use | Enter another port in "Home Assistant port" and deploy again |
| Changed the port but Home Assistant still uses the old one | An existing Home Assistant installation keeps the port from its first install and ignores the deploy setting; keep using the original port |
| Home Assistant was installed by an earlier version of this solution and starts with a new, empty configuration after redeploying | Earlier versions stored the configuration in `/opt/ha-whole-home/ha-config`; it now lives in `~/ha-whole-home/ha-config` and is not moved automatically. On the host, run `docker stop $(docker ps -q --filter label=com.docker.compose.project=ha_whole_home_rpi)`, then `mkdir -p ~/ha-whole-home && sudo cp -a /opt/ha-whole-home/ha-config/. ~/ha-whole-home/ha-config/`, then deploy again |
| Page does not load | Wait a few minutes and refresh; make sure your computer and the host are on the same local network |
| ZBT-2 does not appear in Home Assistant | Make sure "ZBT-2 device path" is the full path under `/dev/serial/by-id/`, then deploy again |
| Cannot connect to the host | Check the IP address, username and password, and that the host is powered on and on the network |

### Target: Local Deployment {#rpi_local type=local device=external_raspberry_pi_5 device_name="ARM64 Linux host (64-bit OS, 8GB RAM)" config=devices/ha_rpi.yaml}

Install on this ARM64 Linux host.

### Target: Remote Deployment {#rpi_remote type=remote device=external_raspberry_pi_5 device_name="ARM64 Linux host (64-bit OS, 8GB RAM)" config=devices/ha_rpi.yaml default=true}

Install on the ARM64 Linux host over the network; you need its IP address, username and password.

---

---

## Step 2: Deploy the voice host {#jetson_deploy type=docker_deploy required=true config=devices/jetson_voice.yaml}

Install the speech recognition and speech synthesis services on the voice host for Home Assistant to use. The reComputer J40 and the RK3588 with an RK1828 card also install a local LLM; the other voice hosts use the cloud LLM service you enter.

### Prerequisites

- Free disk: at least 40 GB on the reComputer J40, 20 GB on the J30, 16 GB on the RK3588 + RK1828, 10 GB on the RK3588 and RK3576
- Internet access on first start to download the models; the services are not available until the download finishes
- RK3588 + RK1828: the card is powered, its driver and firmware are installed (a `/dev/pcie-rkep-*` device exists), and no other LLM runs on the card
- Cloud LLM: the address of an OpenAI-compatible service (for example `https://api.deepseek.com`), a model name and an API key; the API key is entered only in Home Assistant in step 3
- Local LLM (J40, RK3588 + RK1828): the IP address of the Home Assistant host; the local LLM accepts connections only from that host and from the voice host itself

### Wiring

1. Connect the voice host to the same local network as the Home Assistant host and power it on
2. Keep the default ports: speech-to-text 10300, text-to-speech 10200, voice service 8623, local LLM 8000 (J40) or 1828 (RK1828); change one only if it is already in use
3. Local LLM: enter the Home Assistant host's IP address; cloud LLM: enter the LLM API address, and deployment first checks that the voice host can reach it
4. Note the voice host's IP address and ports for step 3
5. Click Deploy

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Not enough disk space | Free the space listed under Prerequisites and deploy again |
| Port already in use | Choose an unused port and deploy again; the ports must be different |
| Services do not become ready for a long time | The first start downloads the models first, and the time depends on your connection; make sure the voice host can reach the internet |
| NVIDIA container runtime missing | Make sure the reComputer J40 / J30 runs a full JetPack installation that includes the NVIDIA container runtime, then retry |
| RK1828 card not found | Check the card's power, driver and firmware; without the card, choose "RK3588 (cloud LLM)" instead |
| The LLM service cannot be reached | Check the API address and that the voice host can reach the internet |
| The address is not an OpenAI-compatible API | Enter the provider's "OpenAI-compatible" address from its documentation |
| curl is missing | Install curl on the voice host and deploy again |
| iptables is missing | Install iptables on the voice host and deploy again; it limits the local LLM to the Home Assistant host |
| The local LLM does not start after the voice host or Docker restarts | The local LLM starts only after its access rule is in place (re-applied automatically when the voice host or Docker restarts); on the voice host run `sudo systemctl status ha-whole-home-llm` to see why, fix it, then run `sudo systemctl restart ha-whole-home-llm` |
| Cannot connect to the device | Check the IP address, username and password, and that the device is powered on and on the network |

### Target: Local Deployment {#jetson_local type=local device=recomputer_j40 device_name="reComputer J40 (Jetson Orin NX 16GB)" config=devices/jetson_voice.yaml}

Install on this reComputer J40; the LLM runs on the device.

### Target: Remote Deployment {#jetson_remote type=remote device=recomputer_j40 device_name="reComputer J40 (Jetson Orin NX 16GB)" config=devices/jetson_voice.yaml default=true}

Install on the reComputer J40 over the network; the LLM runs on the device. You need its IP address, username and password.

### Target: RK3588 + RK1828 (local LLM) {#rk3588_rk1828_local type=local device=recomputer_rk3588 device_name="reComputer RK3588 (16GB) + RK1828" config=devices/rk3588_rk1828_voice.yaml}

Install on this reComputer RK3588 with an RK1828 card; the LLM runs on the card.

### Target: RK3588 + RK1828 (local LLM) {#rk3588_rk1828_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588 (16GB) + RK1828" config=devices/rk3588_rk1828_voice.yaml}

Install on a reComputer RK3588 with an RK1828 card over the network; the LLM runs on the card. You need its IP address, username and password.

### Target: J30 (cloud LLM) {#j30_local type=local device=recomputer_j30 device_name="reComputer J30 (Jetson Orin Nano 8GB)" config=devices/jetson_nano_voice.yaml}

Install on this reComputer J30; questions other than device control are answered by the cloud LLM you enter.

### Target: J30 (cloud LLM) {#j30_remote type=remote device=recomputer_j30 device_name="reComputer J30 (Jetson Orin Nano 8GB)" config=devices/jetson_nano_voice.yaml}

Install on a reComputer J30 over the network; questions other than device control are answered by the cloud LLM you enter.

The voice services need more than 2.5 GB of free memory while they start; do not run other AI services on the J30 at the same time.

---

## Step 3: Connect local voice and verify {#rpi_verify type=web_dashboard required=true config=devices/verify_ha.yaml}

Add the voice services and the LLM conversation agent to Home Assistant, then test.

### Deployment Complete

1. Open Home Assistant, go to **Settings → Devices & services → Add integration** and search for **Wyoming Protocol**; enter the voice host's IP address as host and the speech-to-text port from step 2 (default 10300) as port
2. Add a second **Wyoming Protocol** integration with the same host and the text-to-speech port (default 10200)
3. Add a **LiteLLM** integration:
   - reComputer J40 or RK3588 + RK1828: enter `http://<voice-host-ip>:<local LLM port>` (default 8000 or 1828) as the URL and leave the API key empty
   - Other voice hosts: enter the LLM API address from step 2 and the API key from your LLM provider
4. In the LiteLLM integration, add a conversation agent: choose the model name from step 2 (a local LLM lists only one model), leave "Control Home Assistant" unchecked, replace "Instructions" with the text below, and save:

   ```
   You are the home voice assistant. Answer briefly in spoken language. You cannot control devices in the home and cannot see their state. When the user asks you to switch or adjust a device, do not say it is done; ask them to say it again using the device's exact name.
   ```
5. Go to **Settings → Voice assistants**, open the assistant and set the language to Chinese or English; choose the new LiteLLM agent as "Conversation agent" and turn on "Prefer handling commands locally"; select the two new Wyoming services for "Speech-to-text" and "Text-to-speech", and save
6. Click the conversation button at the top right and say or type "Turn on the living room light"; the light turns on and you get a reply. Then ask "Is it a good day to open the windows?" and you get an answer from the LLM


Home Assistant and the local voice services are ready.

### Initial Setup

1. **Add Zigbee devices**: go to **Settings → Devices & services → Add integration**, choose **Zigbee Home Automation** and select the ZBT-2 serial port; then click "Add device" in that integration and put the Zigbee device into pairing mode
2. **Add to Apple Home**: a HomeKit Bridge pairing QR code appears in the Home Assistant notifications; scan it with the Home app on iPhone
3. **Add the voice terminal**: follow the Home Assistant Voice Preview Edition instructions to connect it to Wi-Fi and add it to Home Assistant, then select the voice assistant configured in step 3 on its device page

### Quick Verification

- Say "Turn on the living room light" to the voice terminal; the light turns on and you hear a reply
- The same devices are visible and controllable in the Home app on iPhone
- Zigbee sensor readings update in Home Assistant

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Adding the integration fails to connect | Make sure step 2 is ready, the IP address and port are correct, and the Home Assistant host can reach the voice host |
| Adding LiteLLM fails to connect or reports an invalid key | Local LLM: wait until step 2 is ready and retry, and check that the Home Assistant host IP entered in step 2 is correct (deploy step 2 again after an IP change); cloud LLM: check the address and key, and that the Home Assistant host can reach the internet |
| Device commands are answered by the LLM | Turn on "Prefer handling commands locally" in the voice assistant |
| A light command was not carried out but the LLM says it was | The device name was misheard and the command went to the LLM; set the "Instructions" as in item 4 and the LLM asks you to repeat the exact name |
| Other questions only get "I don't understand" | Choose the LiteLLM agent as the voice assistant's "Conversation agent" |
| The voice services are not listed in the voice assistant | Make sure both Wyoming Protocol integrations were added successfully |
| Voice stopped working after redeploying step 2 with different ports | Delete both Wyoming Protocol integrations and add them again with the new ports |
| The command is recognized but nothing happens | Make sure the name in the command matches the device or area name in Home Assistant |

---

## Preset: Linux Host + RK3588 / RK3576 (Cloud LLM) {#rpi_rk_cloud}

An ARM64 Linux host runs Home Assistant, and a voice host understands speech and generates the spoken replies; questions other than device control are answered by an LLM. The two devices work together on the same local network.

| Device | Purpose |
|--------|---------|
| ARM64 Linux host (64-bit OS, 8GB RAM) | Runs Home Assistant |
| Voice host (any one from the table below) | Local speech recognition and speech synthesis |
| Home Assistant Connect ZBT-2 | Connects Zigbee devices |
| Home Assistant Voice Preview Edition | Voice terminal in the room |

| Voice host | Answers questions other than device control with |
|------|------|
| reComputer RK3588 (without RK1828 card) | The cloud LLM service you enter |
| reComputer RK3576 (8GB) | The cloud LLM service you enter |

**What you'll get:**
- Control lights and other devices by voice in Chinese or English, with a median 0.12 s from end of speech to recognized text
- Ask questions such as "Is it a good day to open the windows?" and get an answer from the LLM; device commands are still executed locally by Home Assistant
- Zigbee sensors and switches in Home Assistant
- The same devices in the Home app and Siri on iPhone

**Requirements:** Both devices on the same local network · Internet access on the voice host's first start to download the models · The address, model name and API key of an OpenAI-compatible LLM service

## Step 1: Deploy Home Assistant {#rk_ha_deploy type=docker_deploy required=true config=devices/ha_rpi.yaml}

Install Home Assistant on the ARM64 Linux host.

### Prerequisites

- The host runs a 64-bit Linux OS and has at least 8 GB of free disk
- The ZBT-2 can be added later: leave "ZBT-2 device path" empty, then fill in the path and deploy again once the ZBT-2 is plugged in

### Wiring

1. Connect the ARM64 Linux host to the local network and power it on
2. Plug the ZBT-2 into a USB port on the host; run `ls /dev/serial/by-id/` on the host and enter the listed path as "ZBT-2 device path"
3. The default port is 8123; if another program on the host already uses 8123, enter a different port
4. Click Deploy

### Deployment Complete

1. Open **http://\<host-ip\>:8123** in your browser (use your port if you changed it); the first start takes a moment
2. Follow the prompts to create the administrator account

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Port already in use | Enter another port in "Home Assistant port" and deploy again |
| Changed the port but Home Assistant still uses the old one | An existing Home Assistant installation keeps the port from its first install and ignores the deploy setting; keep using the original port |
| Home Assistant was installed by an earlier version of this solution and starts with a new, empty configuration after redeploying | Earlier versions stored the configuration in `/opt/ha-whole-home/ha-config`; it now lives in `~/ha-whole-home/ha-config` and is not moved automatically. On the host, run `docker stop $(docker ps -q --filter label=com.docker.compose.project=ha_whole_home_rpi)`, then `mkdir -p ~/ha-whole-home && sudo cp -a /opt/ha-whole-home/ha-config/. ~/ha-whole-home/ha-config/`, then deploy again |
| Page does not load | Wait a few minutes and refresh; make sure your computer and the host are on the same local network |
| ZBT-2 does not appear in Home Assistant | Make sure "ZBT-2 device path" is the full path under `/dev/serial/by-id/`, then deploy again |
| Cannot connect to the host | Check the IP address, username and password, and that the host is powered on and on the network |

### Target: Local Deployment {#rk_ha_local type=local device=external_raspberry_pi_5 device_name="ARM64 Linux host (64-bit OS, 8GB RAM)" config=devices/ha_rpi.yaml}

Install on this ARM64 Linux host.

### Target: Remote Deployment {#rk_ha_remote type=remote device=external_raspberry_pi_5 device_name="ARM64 Linux host (64-bit OS, 8GB RAM)" config=devices/ha_rpi.yaml default=true}

Install on the ARM64 Linux host over the network; you need its IP address, username and password.

---

---

## Step 2: Deploy the voice host {#rk_voice_deploy type=docker_deploy required=true config=devices/rk3588_voice.yaml}

Install the speech recognition and speech synthesis services on the RK3588 or RK3576 voice host for Home Assistant to use. Questions other than device control are answered by the cloud LLM service you enter.

### Prerequisites

- Free disk: at least 10 GB on the reComputer RK3588 or reComputer RK3576
- Internet access on first start to download the models; the services are not available until the download finishes
- Cloud LLM: the address of an OpenAI-compatible service (for example `https://api.deepseek.com`), a model name and an API key; the API key is not entered here, but in step 3

### Wiring

1. Connect the voice host to the same local network as the Home Assistant host and power it on
2. Keep the default ports: speech-to-text 10300, text-to-speech 10200, voice service 8623; change one only if it is already in use
3. Enter the cloud LLM API address; deployment first checks that the voice host can reach it
4. Step 3 fills in the voice host's IP address and ports from this step
5. Click Deploy

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Not enough disk space | Free at least 10 GB of disk space and deploy again |
| Port already in use | Choose an unused port and deploy again; the ports must be different |
| Services do not become ready for a long time | The first start downloads the models first, and the time depends on your connection; make sure the voice host can reach the internet |
| The LLM service cannot be reached | Check the API address and that the voice host can reach the internet |
| The address is not an OpenAI-compatible API | Enter the provider's "OpenAI-compatible" address from its documentation |
| curl is missing | Install curl on the voice host and deploy again |
| Cannot connect to the device | Check the IP address, username and password, and that the device is powered on and on the network |

### Target: RK3588 (cloud LLM, local) {#rk3588_local type=local device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_voice.yaml}

Install on this reComputer RK3588 without the card; questions other than device control are answered by the cloud LLM you enter.

### Target: RK3588 (cloud LLM) {#rk3588_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588" config=devices/rk3588_voice.yaml default=true}

Install on a reComputer RK3588 without the card over the network; questions other than device control are answered by the cloud LLM you enter.

### Target: RK3576 (cloud LLM, local) {#rk3576_local type=local device=recomputer_rk3576 device_name="reComputer RK3576" config=devices/rk3576_voice.yaml}

Install on this reComputer RK3576; questions other than device control are answered by the cloud LLM you enter.

### Target: RK3576 (cloud LLM) {#rk3576_remote type=remote device=recomputer_rk3576 device_name="reComputer RK3576 (8GB)" config=devices/rk3576_voice.yaml}

Install on a reComputer RK3576 over the network; questions other than device control are answered by the cloud LLM you enter.

---

## Step 3: Connect the voice host to Home Assistant {#rk_ha_connect type=ha_integration required=true config=devices/ha_connect_cloud.yaml}

Add the speech services from step 2 and the LLM to Home Assistant and set up the voice assistant. Check the connection parameters, choose the assistant language, and click Deploy. Nothing is installed on the devices in this step.

### Prerequisites

- Steps 1 and 2 are deployed, and you have created the Home Assistant administrator account
- To finish the setup in this step: the API key and model name from your LLM provider

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Wrong username or password | Enter the Home Assistant administrator account created after step 1 |
| Cannot connect to Home Assistant | Check the IP address and port, and that Home Assistant has finished starting |
| No service answered at that address and port | Make sure step 2 is ready and the voice host's IP address and ports are correct |
| The service rejected the API key | Check the API key; also check the LLM address, and that the Home Assistant host can reach the internet |
| Check the model name | Enter a model name your LLM provider offers, for example `deepseek-flash` |
| The speech service does not support the language | Choose the other language |

---

## Step 4: Verify {#rk_verify type=web_dashboard required=true config=devices/verify_ha.yaml}

Test the voice assistant in Home Assistant.

### Deployment Complete

**Only if you left the API key empty in step 3**, add the LLM in Home Assistant first:

1. Go to **Settings → Devices & services → Add integration** and add a **LiteLLM** integration: enter the LLM API address from step 2 and the API key from your LLM provider
2. In the LiteLLM integration, add a conversation agent: choose your model, leave "Control Home Assistant" unchecked, replace "Instructions" with the text below, and save:

   ```
   You are the home voice assistant. Answer briefly in spoken language. You cannot control devices in the home and cannot see their state. When the user asks you to switch or adjust a device, do not say it is done; ask them to say it again using the device's exact name.
   ```
3. Go to **Settings → Voice assistants**, open "Home Voice", choose the new LiteLLM agent as "Conversation agent", and save

**Test:**

1. Open Home Assistant, click the conversation button at the top right and say or type "Turn on the living room light"; the light turns on and you get a reply
2. Ask "Is it a good day to open the windows?" and you get an answer from the LLM

Home Assistant and the local voice services are ready.

### Initial Setup

1. **Add Zigbee devices**: go to **Settings → Devices & services → Add integration**, choose **Zigbee Home Automation** and select the ZBT-2 serial port; then click "Add device" in that integration and put the Zigbee device into pairing mode
2. **Add to Apple Home**: a HomeKit Bridge pairing QR code appears in the Home Assistant notifications; scan it with the Home app on iPhone
3. **Add the voice terminal**: follow the Home Assistant Voice Preview Edition instructions to connect it to Wi-Fi and add it to Home Assistant, then select the voice assistant on its device page ("Home Voice" if Home Assistant was connected automatically)

### Quick Verification

- Say "Turn on the living room light" to the voice terminal; the light turns on and you hear a reply
- The same devices are visible and controllable in the Home app on iPhone
- Zigbee sensor readings update in Home Assistant

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Adding LiteLLM fails to connect or reports an invalid key | Check the address and key, and that the Home Assistant host can reach the internet |
| Device commands are answered by the LLM | Turn on "Prefer handling commands locally" in the voice assistant |
| A light command was not carried out but the LLM says it was | The device name was misheard and the command went to the LLM; set the agent's "Instructions" as shown above and the LLM asks you to repeat the exact name |
| Other questions only get "I don't understand" | The API key was left empty in step 3: add the LLM as described above, or deploy step 3 again with the key |
| Voice stopped working after redeploying step 2 with different ports | Deploy step 3 again with the new ports |
| The command is recognized but nothing happens | Make sure the name in the command matches the device or area name in Home Assistant |



---

## Preset: RK3588 Single-Host (Cloud LLM) {#rk3588_allinone}

Run Home Assistant, local speech recognition, and local speech synthesis together on a single reComputer RK3588 (16GB). Questions outside local device control go to the cloud OpenAI-compatible LLM you enter. Because all services share one host, Home Assistant connects to the local Wyoming speech services over `127.0.0.1` without entering a separate voice-host IP.

> **Hardware note:** This single-host preset requires a **reComputer RK3588 with 16GB RAM**. Do **not** run Home Assistant and the local voice stack on the same **reComputer RK3576 (8GB)** board — 8GB leaves insufficient memory headroom alongside Home Assistant, suffers from W4A16 cold-start latency and recognition drift, and can hit USB hub lockups under continuous capture. Use the split-host preset for RK3576 (8GB).

| Device | Purpose | Required |
|--------|---------|----------|
| reComputer RK3588 (16GB) | Runs Home Assistant and local speech services on one box | Required |
| reSpeaker XVF3800 4-Mic Array 44mm (wired USB `100020767` or wireless XIAO ESP32-S3 Plus `100065276`) + 5W Speaker Expansion (`100052499`), or Home Assistant Voice Preview Edition | Voice terminal for wake word, capture, and spoken replies | Required |
| Home Assistant Connect ZBT-2 | Optional USB Zigbee coordinator (can be omitted or added later) | Optional |

**What you'll get:**
- One-box deployment on reComputer RK3588 (16GB) with Home Assistant (`8123`), OpenVoiceStream (`8623`), and Wyoming STT/TTS (`10300`/`10200`) pre-separated by port
- Choice of wired USB reSpeaker XVF3800 44mm (`wyoming-satellite` + `openWakeWord` with 48 kHz ALSA resampling and 85% mixer udev rule) or wireless Wi-Fi reSpeaker XVF3800 44mm + XIAO ESP32-S3 Plus (ESPHome `micro_wake_word` satellite)
- Automatic loopback (`127.0.0.1`) Wyoming + LiteLLM + "Home Voice" Assist pipeline wiring in step 2

**Requirements:** reComputer RK3588 (16GB) with at least 18 GB free disk · Internet access on first start to download voice models · Cloud OpenAI-compatible LLM API URL, model name, and API key · For wireless ESPHome satellite: 2.4 GHz Wi-Fi on the same LAN

## Step 1: Deploy Home Assistant and local voice {#rk3588_allinone_deploy type=docker_deploy required=true config=devices/rk3588_allinone.yaml}

Install Home Assistant, OpenVoiceStream, and the Wyoming adapter on the reComputer RK3588 (16GB), plus your chosen voice terminal profile.

### Prerequisites

- reComputer RK3588 (16GB RAM) running 64-bit Linux with Docker and at least 18 GB of free disk
- Internet access on first start so OpenVoiceStream downloads its models into persistent volumes (`OVS_AUTO_DOWNLOAD_ARTIFACTS=1`). `Qwen3-ASR` is licensed under **Apache-2.0**; third-party Matcha TTS weights (`matcha-icefall-zh-en`) are not pre-installed and are fetched directly by your device from third-party Hugging Face / mirror sources subject to upstream model terms. For commercial deployments with a custom Matcha voice (`model-steps-3.onnx`), override `RK_TTS_MODELS_SOURCE`, `MATCHA_ONNX_PATH`, `SHERPA_TTS_MODEL_DIR`, and `RK_ENSURE_MATCHA_RESOURCES=0` (or `OVS_PROFILE`) without code changes
- OpenAI-compatible cloud LLM API address (for example `https://api.deepseek.com`); the API key is entered only in step 2
- **Wired USB mode (`usb-mic`)**: plug the reSpeaker XVF3800 44mm USB (`100020767`) into the RK3588 and connect the 5W speaker (`100052499`) to its JST header or 3.5 mm jack
- **Wireless Wi-Fi mode (`esphome`)**: verify the XVF3800 44mm runs Seeed's 48 kHz I2S firmware (`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`) and connect the 5W speaker; keep the XIAO ESP32-S3 Plus USB-C cable handy if flashing locally
- **Optional ZBT-2**: leave "ZBT-2 device path" empty if you do not use Zigbee yet; plug it in and redeploy later when needed

### Wiring

1. Connect the reComputer RK3588 (16GB) to the local network and power it on
2. Attach your microphone hardware: plug in the wired USB reSpeaker XVF3800 44mm (for `usb-mic` mode), or power the wireless XVF3800 44mm + XIAO ESP32-S3 Plus on the same 2.4 GHz LAN
3. Optionally plug the ZBT-2 into a USB port, run `ls /dev/serial/by-id/`, and paste the path into "ZBT-2 device path"
4. Select your **Voice terminal mode** (`usb-mic`, `esphome`, or core stack only), enter your cloud LLM API address, keep the default ports (`8123`, `8623`, `10300`, `10200`), and click Deploy

### Deployment Complete

1. Open **http://\<rk3588-ip\>:8123** in your browser and create the Home Assistant administrator account
2. **Wired USB mode (`usb-mic`)**: deployment installs the 85% playback mixer udev rule (for both `2886:0024` and `2886:001a`) and starts `openwakeword` (`10400`) + `wyoming-satellite` (`10700`) with ALSA 48 kHz-to-16 kHz resampling
3. **Wireless Wi-Fi mode (`esphome`)**: deployment copies `respeaker-44mm-voice-assistant.yaml` to `~/ha-whole-home/esphome/` and starts ESPHome Device Builder at **http://\<rk3588-ip\>:6052** (skip compiling if your unit is pre-flashed)

### Troubleshooting

| Issue | Solution |
|-------|----------|
| `INSUFFICIENT_RAM_FOR_ALLINONE` error | This single-host stack requires a 16GB reComputer RK3588; on an 8GB board such as reComputer RK3576, switch to the split-host preset |
| Port already in use | Choose an unused port for Home Assistant (`8123`), voice (`8623`), STT (`10300`), or TTS (`10200`), and ensure `10400`/`10700` (USB mode) or `6052` (ESPHome mode) are free |
| Wired USB mic has no audio or sounds distorted | Confirm `arecord -l` lists card `r44mm` (`2886:0024`) or `Array` (`2886:001a`), verify no desktop PipeWire/GNOME app holds the card exclusively (`wpctl status`), and keep mixer volume at 85% |
| First start takes several minutes | OpenVoiceStream downloads speech models on first boot; check container logs and confirm internet connectivity |
| Cannot connect to the RK3588 | Check the IP address, SSH username (`recomputer` by default), and password |

### Target {#rk3588_allinone_local type=local device=recomputer_rk3588 device_name="reComputer RK3588 (16GB)" config=devices/rk3588_allinone.yaml}

Install Home Assistant and the local voice services directly on this reComputer RK3588 (16GB).

### Target {#rk3588_allinone_remote type=remote device=recomputer_rk3588 device_name="reComputer RK3588 (16GB)" config=devices/rk3588_allinone.yaml default=true}

Install Home Assistant and the local voice services on a reComputer RK3588 (16GB) over SSH (default user `recomputer`).

---

## Step 2: Connect local voice to Home Assistant {#rk3588_allinone_connect type=ha_integration required=true config=devices/ha_connect_allinone.yaml}

Register the local Wyoming speech services (`127.0.0.1`), optional wired USB Wyoming Satellite (`127.0.0.1:10700`), and LiteLLM conversation agent in Home Assistant, and configure the "Home Voice" Assist pipeline automatically.

### Prerequisites

- Step 1 finished and you created the Home Assistant administrator account at `http://<rk3588-ip>:8123`
- Prepare your cloud LLM API key and model name (or leave the API key empty to configure LiteLLM manually in step 3)
- **Wired USB mode (`usb-mic`)**: enter `10700` in "USB voice satellite port" to register the local satellite automatically; leave it empty for wireless ESPHome or Voice Preview Edition

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Wrong username or password | Use the Home Assistant administrator account you created after step 1 |
| Cannot connect to Home Assistant | Confirm the RK3588 IP address and port (`8123`) and wait until Home Assistant finishes booting |
| Wyoming connection refused on `127.0.0.1` | Confirm `voice` and `wyoming-adapter` containers are running on the RK3588; if you entered `10700`, confirm step 1 used the `usb-mic` mode |
| LLM API key or model rejected | Verify the cloud API key, OpenAI-compatible base URL, model name, and internet access from the RK3588 |

---

## Step 3: Pair voice terminal and verify {#rk3588_allinone_verify type=web_dashboard required=true config=devices/verify_ha_allinone.yaml}

Finish pairing your wired or wireless voice terminal and test voice control in Home Assistant.

### Deployment Complete

**Only if you left the API key empty in step 2**, add LiteLLM manually in Home Assistant:

1. Go to **Settings → Devices & services → Add integration** → **LiteLLM**, enter your LLM API URL and API key, and create a conversation agent with "Control Home Assistant" unchecked
2. Go to **Settings → Voice assistants** → **Home Voice**, pick that LiteLLM agent as "Conversation agent", ensure "Prefer handling commands locally" is enabled, and save

**Test the Assist pipeline:**

1. Open Home Assistant at **http://\<rk3588-ip\>:8123**, click the Assist icon at the top right, and say or type "Turn on the living room light" to confirm local execution
2. Ask "Is it a good day to open the windows?" to confirm cloud LLM replies

### Initial Setup

1. **Wired USB reSpeaker XVF3800 44mm (`100020767` + `100052499`)**:
   - In Home Assistant, open **Settings → Devices & services → Wyoming Protocol**, select the `reSpeaker XVF3800` satellite (`127.0.0.1:10700`), and assign the **Home Voice** pipeline
   - Say **"Okay Nabu"** followed by a command; verify wake-word trigger, echo cancellation during playback, and clear speech from the 5W speaker at 85% mixer level
2. **Wireless Wi-Fi reSpeaker XVF3800 44mm + XIAO ESP32-S3 Plus (`100065276` + `100052499`)**:
   - **Option A — Pre-flashed unit**: power on the board and connect it to your 2.4 GHz Wi-Fi via its setup hotspot if prompted
   - **Option B — Build and flash with ESPHome**: open **http://\<rk3588-ip\>:6052**, edit `respeaker-44mm-voice-assistant.yaml` to replace `YOUR_WIFI_SSID`, `YOUR_WIFI_PASSWORD`, `CHANGE_ME_BASE64_API_KEY` (`openssl rand -base64 32`), `CHANGE_ME_OTA_PASSWORD`, and `CHANGE_ME_AP_PASSWORD`, compile the factory image, and flash over the XIAO's USB-C port (via ESPHome USB or [web.esphome.io](https://web.esphome.io/)); see the [reSpeaker 44mm Home Assistant Wiki](https://wiki.seeedstudio.com/respeaker_44mm_ha_ma/) for 48 kHz XMOS I2S firmware (`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`) Safe Mode flashing. Confirm in ESPHome logs that `i2c` finds `0x2C` and `0x18`, `I2S_INPUT_PACKED` is set to `0`, and `BLD_MSG` shows `inthost-lr48`
   - **Pair with Home Assistant (both options)**: go to **Settings → Devices & services → Add integration → ESPHome**, select the discovered `respeaker-44mm.local` device (or enter its IP) and enter your base64 API encryption key if configured, then open its device page and select **Home Voice** as its voice assistant pipeline; say **"Okay Nabu"** to check wake word, speech recognition, and 5W speaker playback in your room
3. **Optional Zigbee (ZBT-2) & Apple Home**: add **Zigbee Home Automation** if ZBT-2 is attached, and scan the HomeKit Bridge QR code in Home Assistant notifications to sync devices to Apple Home

### Quick Verification

- Say "Okay Nabu, turn on the living room light" to your reSpeaker XVF3800 44mm (wired or wireless) and confirm local execution and spoken reply
- Ask a general question and confirm the cloud LLM answers without claiming device state changes
- Measure acoustic wake distance and speaker volume in your own room and adjust speaker level (keep within 85% to prevent clipping)

### Troubleshooting

| Issue | Solution |
|-------|----------|
| Wireless XVF3800 44mm plays garbled audio or logs `I2S bus write failed` | Flash the 48 kHz I2S XMOS firmware (`respeaker_44mm_i2s_c48k2ch_v1.0.0.bin`) via Safe Mode and press the **Fix I2S input packing** button in Home Assistant (`I2S_INPUT_PACKED = 0`) |
| Wireless XVF3800 44mm cannot join Wi-Fi | Ensure the SSID is 2.4 GHz (XIAO ESP32-S3 Plus has no 5 GHz radio) and on the same LAN/VLAN with mDNS enabled |
| Wake word does not trigger on wired USB mic | Check `docker logs` for `openwakeword` and `wyoming-satellite`, confirm `127.0.0.1:10700` is added under Wyoming Protocol, and verify `arecord -l` shows `r44mm` or `Array` |
| Wake word does not trigger on wireless satellite | Check that the Microphone mute switch is off and the device is connected to the Home Assistant ESPHome API |
| Speaker distorts at high volume | Keep volume at or below 85% (LM48511 amp + 5W speaker expansion) |

### Next Steps
- [Engineering Wiki](https://wiki.seeedstudio.com/solutions/home-assistant-local-voice/)
- [reSpeaker XVF3800 44mm Home Assistant Guide](https://wiki.seeedstudio.com/respeaker_44mm_ha_ma/)
