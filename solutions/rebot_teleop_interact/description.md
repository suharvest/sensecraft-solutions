## Overview

Guide a **Star Arm 102** leader arm by hand once, and the **reBot B601-DM** follower arm learns the motion immediately—ready to replay, loop, or run unattended at a booth from any browser. When you want voice-driven booth interaction, add a **reSpeaker** microphone array or a wired **Reachy Mini Lite** on **reComputer J40** or **reComputer RK3588** so visitors can speak to trigger performances, call stop at any moment, and watch Reachy turn toward the arm in sync—completely offline with no cloud dependency.

### Interactive Walkthrough

The standby workbench brings live 7-axis joint angles, leader-follower alignment delta, teleop controls, and the motion library into one screen. Checking multiple actions builds a playlist queue with total runtime and one-click single or looped playback.

![Standby workbench with 7-axis joint telemetry, leader-follower delta preview, and chained playlist queue](gallery/workbench-standby.png)

During playback, the main stage highlights the active step, elapsed time, and live loop count. Booth staff can tap any clip in the quick-switch bar at the bottom to transition smoothly to the next gesture without stopping first.

![Looped sequence playback with live step indicators, loop counter, and quick action switching](gallery/workbench-playback.png)

The slide-over **Device & Settings** drawer keeps routine maintenance and exhibition setup out of the way until needed. Operators can park and relax the arm at the end of the day, reorder boot auto-play clips with a custom start countdown, and test the full sequence in one click.

![Device and settings drawer with boot auto-play ordering, park-to-rest homing, and safety controls](gallery/workbench-drawer.png)

## Key Benefits

### Teach by Hand in Minutes, Plus Built-In Ready-to-Run Actions

Every preset pairs **reBot B601-DM** with the **Star Arm 102** physical leader arm: press `T` to drive the follower in real time, or press `R` to record and `Space` to finish. Five safe built-in actions (`wave`, `nod`, `dance`, `clap`, and `lift`) are also included so you can demonstrate the arm right after deployment.

### Speak to Trigger Actions—With Optional Dual-Track AI Dialogue

In the voice presets, speech recognition and voice replies run locally on **reComputer J40** or **reComputer RK3588**. Say `"Hello robot, wave"` to greet visitors, `"dance"` to start a performance, or `"stop"` mid-motion to halt the arm immediately—action-only mode is enabled by default with zero cloud dependency. When visitors also ask open-ended questions, optionally enable the **J40 local `Qwen3.5-4B` LLM profile (`:8622`)** or hot-configure an **external OpenAI-compatible API** right inside the `:18000` console: deterministic arm commands stay strictly separated from chat replies so dialogue never overrides motion safety.

### Modern Voice Console on Port 18000

The `:18000` LAN voice console opens without a password by default (optional `OVS_CONTROL_API_KEY` bearer key for write APIs) and provides light/dark themes, bilingual Chinese/English UI switching, wake-word pill editing, speaker volume control with live sound-card hot-switching, three-tier acoustic noise presets (**Quiet / Normal / Noisy**), **XVF3800 DOA direction lock**, and a hot-configurable **AI Dialogue** card.

### Synchronized Reachy Mini Reactions for Crowded Booths

Pair the arm with a wired **Reachy Mini Lite** to turn a single robot arm into a two-robot interactive stage. Reachy listens through its built-in far-field microphone array, responds verbally, turns toward the arm while it performs, and centers cleanly once the gesture finishes.

### Live Phrase Editing and Built-In Safety Guardrails

Add a new motion or edit trigger phrases in the browser console and the voice director syncs automatically within 10 seconds with no restart required. Every motion enforces 7-axis soft limits, sudden-jump protection, and clean homing before and after voice runs, alongside a pinned red E-Stop button (`Esc`).

## Typical Scenarios

| Scenario | How It Works |
|---|---|
| Trade show and showroom booths | Visitors say `"Hello robot, wave"` or `"dance"`; the arm performs built-in or custom motions while Reachy Mini turns in sync and staff supervise from a tablet. |
| Hands-on robotics teaching | Guide the Star Arm 102 leader arm by hand to capture new 7-axis motions in minutes and inspect live joint angles and limit margins on screen. |
| System integration | Read live joint telemetry on port 5000, trigger keyed actions over HTTP on port 18000, or release the arm USB port cleanly to external workloads. |

## Usage Notes

| Item | Details |
|---|---|
| Robotic arms | All three presets require one 24 V DC **reBot B601-DM** follower arm (USB) and one **Star Arm 102** (reBot Arm 102) physical leader arm for hands-on teleoperation and custom motion recording. |
| Host requirements | Pure teleop runs on any Docker-capable Linux host. Voice presets require **reComputer J40** (16 GB: Super, Industrial, Mini, or Rugged running **JetPack 6.2**) or **reComputer RK3588** (16 GB with NPU driver `/dev/rknpu`), plus at least 10 GB free disk space for first-boot speech models (~3–4 GB download); reserve 20+ GB when enabling the optional J40 `local-llm` (`Qwen3.5-4B`) profile. Check whether your J40 kit includes a power adapter. |
| Audio and Reachy Mini wiring | The Voice Control preset pairs with either **reSpeaker XVF3800** or **reSpeaker Flex** (USB version, no MCU) plus a speaker. The Reachy Mini preset uses **Reachy Mini Lite**'s built-in XVF3800 microphone and speaker directly—no separate reSpeaker is needed. |
| Physical safety boundary | Always wire an accessible physical 24 V emergency stop switch in series with the arm supply. Voice stop and browser buttons are convenience controls only. Keep Reachy Mini, signage, and spectators outside the arm's reach envelope. |
| Local network ports | Port `5000` serves the web console and motion catalog; voice presets add local speech (`8621`), the passwordless LAN voice/button console (`18000`, optional `OVS_CONTROL_API_KEY`), Reachy control (`8000` in the Reachy preset), and optional local `Qwen3.5-4B` LLM (`8622`, loopback only, J40 `local-llm` profile). |

## Deployment Comparison

All three presets share the same browser workbench and motion library on port 5000—pick the one that matches your booth hardware.

![Three-preset deployment architecture: physical teleop, reSpeaker voice control, and Reachy Mini interaction](gallery/architecture.png)

| Preset | Interaction Experience | Required Hardware | Supported Hosts |
|---|---|---|---|
| **Physical Teleop & Motion Demo** | Browser console, hands-on teaching, looped playlists, unattended boot auto-play | reBot B601-DM + Star Arm 102 | reComputer J40, reComputer RK3588, or generic Linux host |
| **Voice Control with reSpeaker** | Local bilingual wake-word, voice action triggers, and voice stop | reBot B601-DM + Star Arm 102 + reSpeaker XVF3800 or reSpeaker Flex + speaker | reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) |
| **Voice & Motion Interaction with Reachy Mini** | Local voice triggering with synchronized Reachy Mini head-turning and replies | reBot B601-DM + Star Arm 102 + Reachy Mini Lite (built-in audio) | reComputer J40 (16 GB, JetPack 6.2) or reComputer RK3588 (16 GB) |
