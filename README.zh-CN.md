# ESP32-S3 SDR 收发机 Windows 使用教程

[English](README.md) · [下载安装](#install) · [RX 接收](#rx) · [TX 发送 MP3](#tx) · [故障排查](#faq)

用一块 ESP32-S3 和一台 Windows 电脑，可以在 SDR++ 上看频谱，也可以把电脑里的 MP3 转成窄带 FM 信号。本文从 `git clone` 开始，使用本仓库修复过串口重开问题的 Python 程序。固件按需加载到 RAM，**不清空 Flash、不用 Arduino IDE 或 ESP-IDF，也不用额外的 `tx_windows.py`**。

| 你想做什么 | 准备什么 | 操作顺序 |
|---|---|---|
| 看频谱、接收信号 | 一块 ESP32-S3、两根 USB 数据线、SDR++ | 第 1～3 节 |
| 把 MP3 作为 FM 音源 | 一块 ESP32-S3、两根 USB 数据线、FFmpeg | 第 1、2、4 节 |
| 听到自己发送的音乐 | 上述 TX 设备，另加一台覆盖目标频率的独立 SDR 接收机 | 第 4、5 节 |

同一块板在 RX 和 TX 之间切换，不能同时收发。TX 工作在 **2320～2450 MHz**，普通 88～108 MHz 收音机收不到。这个频率范围是硬件实验范围，实际使用须符合当地许可。

<a id="install"></a>

## 1. 从 GitHub 下载并安装

先安装 [Git for Windows](https://git-scm.com/download/win) 和 [Python 3.12](https://www.python.org/downloads/windows/)。在准备存放项目的目录打开 **Windows PowerShell**，依次执行以下命令。

```powershell
git clone https://github.com/z7z9z8/esp32-sdr-trx.git
Set-Location .\esp32-sdr-trx
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

最后的点代表当前仓库。后面的命令都在这个有 `pyproject.toml` 的目录执行，无需激活虚拟环境。已经克隆过本仓库的用户可在项目目录运行 `git pull --ff-only`，再执行安装命令。

### 下载 RX 和 TX 固件

Git 默认不包含编译好的镜像。下面从[上游 v1.0.0-rc4 发布页](https://github.com/jochenhammes/esp32-sdr-trx/releases/tag/v1.0.0-rc4)下载两个文件，按程序查找的文件名保存。已有自编译镜像请先备份。

```powershell
$base = 'https://github.com/jochenhammes/esp32-sdr-trx/releases/download/v1.0.0-rc4'
$images = '.\src\espdr\images'
New-Item -ItemType Directory -Force -Path $images | Out-Null
Invoke-WebRequest -UseBasicParsing "$base/esp32-sdr-trx-rx.bin" -OutFile "$images\rx.bin"
Invoke-WebRequest -UseBasicParsing "$base/esp32-sdr-trx-tx.bin" -OutFile "$images\tx.bin"
```

如果 PowerShell 下载失败，在发布页的 **Assets** 手动下载这两个文件，分别重命名为 `rx.bin` 和 `tx.bin`，放进 `src\espdr\images\`。已有上游 wheel 的用户也可以从其中的 `espdr/images/` 复制这两个文件。请保留本仓库的 Python 程序，安装原版 wheel 会替换串口修复。

### 检查安装

```powershell
.\.venv\Scripts\python.exe -c "from espdr import board; print(board.__file__); print(board.image_path(board.RX)); print(board.image_path(board.TX))"
.\.venv\Scripts\espdr-rx.exe --selftest
.\.venv\Scripts\espdr-tx.exe --selftest
```

第一条应显示仓库中的 `board.py`、`rx.bin`、`tx.bin` 路径。后两条应分别显示 `SELFTEST PASSED`。自检只验证电脑端，接下来再接板子。

## 2. 连接开发板，确认两个 COM 口

推荐使用 ESP32-S3 双 USB 开发板。两根线都要支持传输数据。关闭串口助手和 IDE 串口监视器，再执行以下命令。

```powershell
.\.venv\Scripts\python.exe -m serial.tools.list_ports -v
```

| 开发板接口 | 设备示例 | 参数 | 用途 |
|---|---|---|---|
| UART / COM | CH343，COM23 | `--bridge-port COM23` | 复位、下载固件 |
| USB / OTG | Espressif，VID:PID 为 `303A:1001`，COM11 | `--port COM11` | 控制命令和实时数据 |

**下文的 COM23、COM11 是示例，请换成你电脑显示的编号。** 每次用 `--reload` 启动时，程序会自动下载对应固件。下载结束后不要按 RESET，也不要另开串口工具探测设备。

<a id="rx"></a>

## 3. RX 接收，用 SDR++ 看频谱

### 3.1 启动接收机

```powershell
.\.venv\Scripts\espdr-rx.exe --bridge-port COM23 --port COM11 --reload -v
```

看到 `rtl_tcp server on 127.0.0.1:1234` 后保持窗口运行。接收机在客户端连接后才开始采集。

### 3.2 连接 SDR++

下载 [SDR++ Windows x64](https://www.sdrpp.org/)，解压并打开 `sdrpp.exe`。在左侧 **Source** 设置以下参数。

| 选项 | 设置 |
|---|---|
| Source | RTL-TCP |
| Host / Port | `127.0.0.1` / `1234` |
| Sample Rate | 有 250 kS/s 就选它，否则可选 1.024 MS/s |
| Gain | 可从 25 dB 起步，强信号削顶时降低 |
| Frequency | 附近有 Wi-Fi 信道 6 时，可先输入 `2437000000` Hz |

点击 **Play**。终端应显示客户端已连接，瀑布图应持续刷新。想观察自己的 Wi-Fi，可以让手机连接该 2.4 GHz 网络并下载文件，对比空闲和传输时的频谱。信道 1、6、11 的中心频率分别是 2412、2437、2462 MHz。中心附近变化不明显时，可偏移 1～3 MHz 再观察。

**能看到 Wi-Fi 能量就可以验证接收活动，不能用 NFM 听到 Wi-Fi 数据。** RX 可调范围约 1.84～2.79 GHz，实际取决于板卡。默认一次约能看 200 kHz，SDR++ 提高显示采样率只会插值。需要更宽的视野时，停止原程序并运行以下命令，获得约 266 kHz 有效带宽。

```powershell
.\.venv\Scripts\espdr-rx.exe --bridge-port COM23 --port COM11 --reload --decim 3 -v
```

切换到 TX 前，先停止 SDR++ 播放，再回到 RX 终端按 **Ctrl+C** 释放串口。

<a id="tx"></a>

## 4. TX 发射，把 MP3 转成窄带 FM

电脑负责解码和调制，ESP32-S3 通过 USB 接收实时控制数据。MP3 留在电脑上，发射期间电脑必须保持连接。音频通带约 300～3000 Hz，听感接近对讲机的单声道语音。

### 4.1 将整首 MP3 转成 WAV

安装 [FFmpeg](https://ffmpeg.org/download.html) 并确保 PowerShell 能找到 `ffmpeg`。也可以用以下命令安装。安装后重新打开 PowerShell，回到仓库目录。

```powershell
winget install --id Gyan.FFmpeg -e
```

将音乐文件放到仓库根目录，命名为 `music.mp3`。文件名有空格时保留引号。

```powershell
ffmpeg -i ".\music.mp3" -ac 1 -ar 16000 -c:a pcm_s16le ".\music.wav"
```

这会转换完整音频，输出 16 kHz、单声道、16 位 PCM WAV。项目直接读取 WAV，不需要安装麦克风依赖。PowerShell 5.1 建议使用中间文件，避免二进制音频经过文本管道。

### 4.2 先模拟运行，不发射

以下 2425 MHz 仅用作参数示例。先阅读[项目发射说明](docs/transmitter.md)。首次运行若提示确认声明，请在阅读且同意后使用 `--accept-licence`。该参数会记录确认，不能代替无线电许可。

```powershell
.\.venv\Scripts\espdr-tx.exe --accept-licence -f 2425 -m fm -i ".\music.wav" --power -17.9 --duration 5 --dry-run -v
```

看到 `dry run: would send .\music.wav (16000 Hz)` 或类似信息就说明程序能识别音源。此时程序未访问开发板。

### 4.3 下载 TX 到 RAM，先发 5 秒

**下一条命令会实际发射。** 仅在已确认设备、频率和音频内容符合当地规定的测试条件下使用。建议使用经验证的射频屏蔽测试环境。项目的输出功率未校准，谐波与杂散未完成测量。请勿将 Wi-Fi 频段视为任意波形或音乐广播的许可。

先准备好第 5 节的独立接收机。按提示输入获准的测试中心频率，单位 MHz。以下命令自动加载 `tx.bin`，从文件开头发射 5 秒后停止。

```powershell
$freqMHz = Read-Host '输入获准的测试频率，单位 MHz'
.\.venv\Scripts\espdr-tx.exe --bridge-port COM23 --port COM11 --reload -f $freqMHz -m fm -i ".\music.wav" --deviation 2500 --power -17.9 --duration 5 -v
```

如果还没在本环境确认许可声明，请先完成上一步。看到 `on air` 后，留意 `underruns` 和 `late` 是否保持为 0。它们反映数据供应和更新时序，天线实际输出需要独立接收机验证。

### 4.4 播放完整文件

在同一个 PowerShell 窗口中继续使用上一步的 `$freqMHz`，去掉 `--duration 5` 即可播到文件结束。随时按 **Ctrl+C** 停止。

```powershell
.\.venv\Scripts\espdr-tx.exe --bridge-port COM23 --port COM11 --reload -f $freqMHz -m fm -i ".\music.wav" --deviation 2500 --power -17.9 -v
```

| 参数 | 作用 |
|---|---|
| `-f` | 载波频率，单位 MHz |
| `-m fm` | 窄带调频 |
| `--deviation 2500` | 峰值频偏 ±2.5 kHz |
| `--power -17.9` | 最低相对输出设置，范围 −17.9～0 dB，0 是最大值，单位并非 dBm |
| `--reload` | 重新加载 RAM 固件，适合切换 RX/TX 或排查串口问题 |
| `--no-load` | 仅当所需固件已运行时使用，和 `--reload` 二选一 |

## 5. 在 SDR++ 里听到音乐

![HackRF 和 SDR++ 接收 ESP32-S3 的上游 SSB 实验截图](docs/images/esp32-SSB-transmit.png)

*上图是上游的 SSB 演示。接收本教程的 FM 音乐时请选择 NFM。*

1. 使用覆盖目标频率的独立接收机，或者用另一块 ESP32-S3 按第 3 节启动 RX。双板建议分接两台电脑。当前自动加载后会寻找第一个原生 USB 端口。若共用一台电脑，请分别确认两组串口，按第 6 节手动加载各自的固件，再用各自的 `--port` 和 `--no-load` 启动。
2. SDR++ 选择接收机对应的 Source。只有通过 RX 桥接程序接收时才选 RTL-TCP。
3. 将接收频率设成 TX 输入的 MHz 值，选择 **NFM**，带宽 **12.5 kHz**，先关闭静噪 Squelch。
4. 先开始接收，再启动 5 秒 TX 测试。如果看到偏离中心的窄带信号，用鼠标将解调窗口对准它。普通晶振在 2.4 GHz 附近可能产生数十 kHz 的偏差。

<a id="faq"></a>

## 6. Windows 常见问题

| 现象 | 解决办法 |
|---|---|
| `no native USB port` | 检查第二根数据线，确认能找到 `303A:1001`。UART 能下载不代表原生 USB 已连接 |
| `no rx firmware image found` 或找不到 TX 镜像 | 回到第 1 节，检查两个文件名和 `board.__file__` 路径 |
| `Stub flasher is resident` | 手动下载时加入 `--no-stub`，避免辅助下载程序与固件占用同一段 SRAM |
| `no response to op 1` 或 `op 19` | 关闭串口助手，确认运行的是 fork 源码，使用 `--reload`。本分支在探测后复用串口，减少 Windows 重开端口导致的超时 |
| `Exiting immediately` | 若前面已有 `Loaded ... segments`，说明 esptool 已经退出，继续看上位机后续日志 |
| `thermal drift correction is off` | 未找到该板的温漂模型，基础通信仍可运行 |
| 有 `on air` 却听不到 | 检查独立接收机调谐范围、实际频偏、NFM 模式和静噪。不要在同一块板上同时运行 RX 与 TX |

### 手动下载 RAM 固件（仅排错用）

自动加载正常时可跳过。停止占用串口的程序，下面两条下载命令按用途选一条，后下载的固件会替换前一个。

```powershell
# RX
.\.venv\Scripts\python.exe -m esptool --chip esp32s3 --port COM23 --no-stub --after no-reset load-ram .\src\espdr\images\rx.bin
```

```powershell
# TX
.\.venv\Scripts\python.exe -m esptool --chip esp32s3 --port COM23 --no-stub --after no-reset load-ram .\src\espdr\images\tx.bin
```

下载后保持连接，不要按 RESET。回到第 3 或第 4 节，将对应启动命令中的 `--reload` 换成 `--no-load`。程序退出后如果再次无响应，重新加载 RAM 固件。

更多资料见 [RX 参数](docs/espdr-rx.md)、[TX 参数](docs/espdr-tx.md)、[底层原理](docs/internals.md)和 [Linux 安装](docs/install.md)。
