## ESP32-S3 SDR · Windows 预发布版

- 修复 Windows 下探测固件后重新打开原生 USB 串口导致的通信超时。
- Git 克隆版包含上游 v1.0.0-rc4 的 RX、TX 镜像。此页的应用镜像和 wheel 由本次工作流从源码构建。
- Windows 用户安装 Python 3.12，将 .whl 和 install-windows.ps1 放入同一空目录，在 PowerShell 中运行 `.\install-windows.ps1`。校验值见 SHA256SUMS。
- [中文安装、SDR++ 接收及 FM 音源教程](https://github.com/z7z9z8/esp32-sdr-trx/blob/main/README.zh-CN.md) · [Flash 备份、写入与恢复](https://github.com/z7z9z8/esp32-sdr-trx/blob/main/docs/flash.zh-CN.md)

默认使用 RAM。Flash 启动建议选择 RX，TX 冷启动尚待实板验证。请仅在当地许可范围内发射。
