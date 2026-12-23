# esp32-sdr-trx 中文介绍与 Windows 快速测试

[English](README.md) · [接收指南](docs/receiver.md) · [发射指南](docs/transmitter.md) · [底层原理](docs/internals.md)

一块 ESP32-S3 开发板就能把板载 Wi-Fi 射频前端采集到的信号送到 SDR++。芯片负责采样和数字滤波，电脑上的 Python 程序通过 USB 读取 I/Q 数据，再通过本机 `rtl_tcp` 服务交给 SDR++ 显示频谱和解调。无需外接 FPGA。

| 功能 | 能做什么 | 使用限制 |
|---|---|---|
| RX 接收 | 约 1.84～2.79 GHz，输出 8 位 I 和 8 位 Q | 具体调谐范围取决于开发板，板载天线主要针对 2.4 GHz |
| 默认采样 | 250 kS/s，中心两侧各约 100 kHz 可用 | 适合窄带信号，只能看到 Wi-Fi 信道的一小部分 |
| `--decim 3` | 333.3 kS/s，中心两侧各约 133 kHz 可用 | USB 数据量从约 0.50 增加到 0.67 MB/s |
| TX 发射（实验性） | 2320～2450 MHz，支持窄带 FM、USB/LSB 单边带语音和 RTTY | 与 RX 使用不同固件，单板无法同时收发。输出功率未校准 |

![上游使用 HackRF 和 SDR++ 接收 ESP32-S3 发出的单边带语音](docs/images/esp32-SSB-transmit.png)

*图中接收端为 HackRF，ESP32-S3 担任发射端。下面的快速测试只做软件自检和接收，不发射无线电信号。*

## 1. 无开发板也能先跑自检

准备 Windows PowerShell、Git 和 Python 3.12。项目支持 Python 3.10 及以上，使用其他版本时请调整 `py -3.12`。已下载本仓库的用户可直接进入含 `pyproject.toml` 的目录，从创建虚拟环境开始。

```powershell
git clone https://github.com/z7z9z8/esp32-sdr-trx.git
Set-Location .\esp32-sdr-trx
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\espdr-rx.exe --selftest
.\.venv\Scripts\espdr-tx.exe --selftest
```

两条命令末尾均应显示 **SELFTEST PASSED**。这说明电脑端的模拟测试通过。USB 通信和真实射频性能要另行验证。后续命令均在仓库根目录执行，无需激活虚拟环境。

## 2. 准备 RAM 固件

本分支的 Python 代码包含 Windows 串口修复。Git 源码默认不含预编译的 `src/espdr/images/*.bin`。**只做自检可跳过这一步，连接开发板前请准备固件。**

从[上游 v1.0.0-rc4 发布页](https://github.com/jochenhammes/esp32-sdr-trx/releases/tag/v1.0.0-rc4)下载 `esp32_sdr_trx-1.0.0rc4-py3-none-any.whl`，放在仓库根目录。下面只提取两个固件，保留本分支的 Python 代码。已有同名镜像会被覆盖，自编译用户可跳过提取步骤。

```powershell
@'
from pathlib import Path
from zipfile import ZipFile

with ZipFile("esp32_sdr_trx-1.0.0rc4-py3-none-any.whl") as wheel:
    for name in ("rx.bin", "tx.bin"):
        path = wheel.extract("espdr/images/" + name, "src")
        print(path, Path(path).stat().st_size, "bytes")
'@ | .\.venv\Scripts\python.exe -
```

确认运行时使用的是当前仓库和刚才的镜像。

```powershell
.\.venv\Scripts\python.exe -c "from espdr import board; print(board.__file__); print(board.image_path(board.RX)); print(board.image_path(board.TX))"
```

三个路径应指向本仓库的 `src\espdr`。如果指向旧环境中的 `site-packages`，请检查工作目录并重新执行 `pip install -e .` 的完整命令。直接安装上游 wheel 会替换本分支的程序。

## 3. 接线并启动 RX

双 USB 开发板推荐同时连接两根数据线。关闭串口助手和 IDE 串口监视器，再列出设备。

```powershell
.\.venv\Scripts\python.exe -m serial.tools.list_ports -v
```

| 开发板接口 | 示例 | 用途 |
|---|---|---|
| UART / COM | CH343，COM23 | `--bridge-port`，复位并加载 RAM 固件 |
| USB / OTG | Espressif `303A:1001`，COM11 | `--port`，控制命令和 I/Q 数据 |

**把下文的 COM23 和 COM11 换成你的实际端口。** 第一次测试建议强制加载接收固件。

```powershell
.\.venv\Scripts\espdr-rx.exe --bridge-port COM23 --port COM11 --reload -v
```

看到 `rtl_tcp server on 127.0.0.1:1234` 后保持窗口打开。默认加载到 RAM，不写 Flash。断电或复位后按原来的 Flash 程序启动。只有原生 USB 的开发板可先按住 BOOT、点按 RESET、松开 BOOT，再尝试 `espdr-rx.exe --native --reload -v`，此路径未经本分支实机验证。

## 4. 用 SDR++ 验证接收

1. 打开 [SDR++](https://www.sdrpp.org/)，在 Source 中选择 **RTL-TCP**，主机填 `127.0.0.1`，端口填 `1234`。
2. 选择 250 kS/s。如果列表没有该值，可用 1.024 MS/s。桥接程序会插值，实际可用带宽不变。
3. 点击播放，调到附近已知有活动的 2.4 GHz Wi-Fi 信道，例如信道 6 的 2437 MHz。可在中心附近偏移 1～3 MHz 观察局部能量变化。
4. 确认终端显示客户端连接、没有持续的 `no response` 错误，瀑布图持续刷新。看到 Wi-Fi 能量不代表能听到语音。测试完成后先停止 SDR++，再在终端按 Ctrl+C。

## 5. Windows 串口排错

| 现象 | 处理方法 |
|---|---|
| `Stub flasher is resident` | 手动加载时必须使用 `--no-stub`，避免下载辅助程序与固件占用同一段 SRAM。项目内置加载器已经包含该参数 |
| `no native USB port` | 确认原生 USB 数据线和 `303A:1001`，只接 UART 无法传输 I/Q |
| 第一次探测成功，再打开报 `no response to op 1` 或 `op 19` | 检查是否使用本分支代码，关闭其他串口程序，重新执行第 3 步。不要在加载和运行之间单独打开串口 |
| `no rx firmware image found` | 回到第 2 步检查镜像路径，或用 `--image` 指定接收固件 |
| `Exiting immediately` | 若前面已显示 `Loaded ... segments`，表示 esptool 已退出。继续检查服务器启动及实际通信 |

### 手动分步验证 RAM 加载

仅在需要排查自动加载时使用。先停止正在运行的服务，下面两条命令之间不要复位或拔线。

```powershell
.\.venv\Scripts\python.exe -m esptool --chip esp32s3 --port COM23 --no-stub --after no-reset load-ram .\src\espdr\images\rx.bin
.\.venv\Scripts\espdr-rx.exe --port COM11 --no-load -v
```

本分支让 RX 和 TX 复用固件探测成功时打开的串口，避免同一进程在第一条业务命令前关闭并重开串口。程序退出后仍会关闭串口。如果下次启动无响应，重新加载 RAM 固件。无需额外的 `tx_windows.py`。

### 验证修复与测试边界

Windows 11、Python 3.12、esptool 5.7.0、ESP32-S3 v0.1 的实机调试中，保持连接连续查询 10 次均成功，早期 TX 复用脚本运行 82 秒，记录到 0 次缓冲欠载和 0 次延迟更新。该结果仅验证了上述测试中的数据链路。合入后的两个 CLI 使用模拟串口做回归测试，仍需更多 Windows 实机验证。

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest -q tests/test_board.py
```

## 进一步阅读

- [RX 命令参考](docs/espdr-rx.md) · [TX 命令参考](docs/espdr-tx.md) · [Linux 安装](docs/install.md)
- 实际发射前请阅读[发射许可与测试限制](docs/transmitter.md)，确认当地频率、设备和用途许可。软件可调范围不代表允许发射的范围。
