# Windows 下将 ESP32-S3 SDR 固件写入 Flash

[返回中文教程](../README.zh-CN.md) · [引导程序来源](../firmware/flash/README.md)

希望上电就能接收，选 **RX**。偶尔切换 TX 时仍可临时加载 RAM 固件，复位后恢复 RX。希望专门测试 TX 从 Flash 启动，选下文的实验方案。两种固件共用一个应用分区，写入后会替换原应用。TX 上电后等待电脑下发数据，音乐文件不会写入单片机。

> 写入会覆盖原有启动程序、分区表和应用，可能使原数据不可用。只连接目标板，关闭串口助手及 SDR 服务。以下适用于未启用安全启动或 Flash 加密的四线 Flash 开发板。八线 Flash 需要匹配的引导程序。不要根据 PSRAM 容量推断 Flash 接口。

## 1. 从仓库根目录开始

先按[安装指南](../README.zh-CN.md#install)准备环境。两根 USB 数据线分别连接 UART 和原生 USB。按实际编号修改下面的变量，后续命令在同一 PowerShell 窗口执行。

```powershell
$py = '.\.venv\Scripts\python.exe'
$uart = 'COM23'
$usb = 'COM11'
& $py -m serial.tools.list_ports -v
& $py -m esptool --chip esp32s3 --port $uart flash-id
& $py -m esptool --chip esp32s3 --port $uart get-security-info
```

确认设备型号、Flash 类型和安全配置。示例板为 ESP32-S3 v0.1，16 MB Quad Flash、8 MB PSRAM。若配置不明或启用了保护，先停止。

## 2. 备份并检查镜像

```powershell
$backup = Join-Path $HOME ("esp32s3-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".bin")
& $py -m esptool --chip esp32s3 --port $uart --baud 460800 read-flash 0 ALL $backup
if ($LASTEXITCODE) { throw 'Backup failed' }
Get-Item $backup
Get-FileHash $backup -Algorithm SHA256
```

16 MB 板的完整备份应为 16,777,216 字节。备份可能含 Wi-Fi 凭据，请妥善保管。克隆版使用下表的相对路径，Release 用户也可以下载同一版本的四个附件，用对应文件路径替换命令中的路径。

| 地址 | 仓库文件 | Release 附件 |
|---|---|---|
| 0x0000 | `firmware/flash/bootloader.bin` | `bootloader.bin` |
| 0x8000 | `firmware/flash/partition-table.bin` | `partition-table.bin` |
| 0x10000 | `src/espdr/images/rx.bin` 或 `tx.bin` | `esp32-sdr-trx-rx.bin` 或 `esp32-sdr-trx-tx.bin` |

通常无需整片擦除。确实需要彻底清空时，先确认备份有效且三个待写文件齐全，再单独执行 `& $py -m esptool --chip esp32s3 --port $uart erase-flash`。这会删除全部 Flash 数据，包括 NVS 和文件系统。

## 3. 写入固件，以下方案二选一

### RX（推荐）

```powershell
.\.venv\Scripts\espdr-rx.exe --flash --bridge-port $uart --port $usb -v
```

确认提示后程序自动写入三个文件并启动接收服务。写入完成后按 Ctrl+C 退出，再进行断电测试。

### TX（实验性）

`espdr-tx` 没有 `--flash`。下面沿用项目的 DIO 80 MHz 引导配置。镜像结构检查不能代替开发板冷启动测试。

```powershell
$boot = '.\firmware\flash\bootloader.bin'
$part = '.\firmware\flash\partition-table.bin'
$app = '.\src\espdr\images\tx.bin'
foreach ($file in $boot,$part,$app) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}
& $py -m esptool --chip esp32s3 image-info $app
if ($LASTEXITCODE) { throw 'Image check failed' }
& $py -m esptool --chip esp32s3 --port $uart --baud 460800 --after hard-reset write-flash --flash-mode dio --flash-freq 80m --flash-size detect 0x0 $boot 0x8000 $part 0x10000 $app
if ($LASTEXITCODE) { throw 'Flash write failed' }
```

## 4. 断电验证，避免 RAM 加载掩盖启动失败

拔掉全部供电，再只接原生 USB。等几秒，重新枚举串口，如有变化请更新 `$usb`。不要执行 `load-ram` 或 `--reload`。

- **RX** 直接启动服务，连接 SDR++ 验证瀑布图。

```powershell
.\.venv\Scripts\espdr-rx.exe --port $usb --no-load -v
```

- **TX** 只查询固件，不启动射频发射。

```powershell
& $py -c "import sys; from espdr import board; print(board.kind_of(board.probe(sys.argv[1])))" $usb
```

返回 `tx` 表示冷启动后固件能响应查询。若返回 `None`，先确认端口，再通过 UART 以 115200 波特率查看复位日志。Windows 上单独查询会关闭端口，后续连接失败可先复位。实际使用已写入的固件时，将[主教程](../README.zh-CN.md)中的 `--reload` 换成 `--no-load`。

## 5. 恢复

要恢复接收机，重新执行 RX 步骤。要还原原应用和数据，在相同开发板、原安全配置未改变的前提下，核实 `$backup` 指向刚才的完整备份，接回 UART，再执行以下覆盖写入。

```powershell
& $py -m esptool --chip esp32s3 --port $uart --baud 460800 write-flash 0x0 $backup
```
