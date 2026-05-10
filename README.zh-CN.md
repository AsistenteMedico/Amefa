# AMEFA - 家庭医学助手

## 什么是 AMEFA？

AMEFA 是一个智能医疗咨询系统，由以下部分组成：
- 🖥️ **后端**：处理医疗咨询的服务器（在 PC/服务器上运行）
- 📱 **客户端设备**：ESP32（硬件）或 Android 手机（应用）
- 📡 **连接**：可通过本地 WiFi 通信，或连接远程服务器（VPN/安全互联网）

⚠️ **关于互联网的重要说明** ：
- **首次设置**：是的，需要互联网下载 Docker、AI 模型等。
- **本地网络日常使用**：否，不需要外部互联网。
- **远程服务器日常使用**：是的，客户端与后端之间需要互联网或 VPN。

您可以：
- 🗣️ **说话**描述您的症状
- 📸 **拍照**皮肤状况、药物或处方
- 👂 **聆听**医学建议

完全**私密、安全且本地网络**。

## 功能特性

✅ **语音咨询** - 自然交流  
✅ **图像咨询** - 显示您的症状  
✅ **语音响应** - 聆听建议  
✅ **隐私保护** - 数据通过受控网络路径传输（LAN/VPN/HTTPS）  
✅ **拓扑灵活** - 后端可本地部署或远程部署
✅ **全天候可用** - 后端运行时随时准备就绪  

## 快速安装（无需技术经验）

### 在 Windows 上

1. **下载项目**
   - 向您的技术联系人要求 `AMEFA.zip`
   - 或从 GitHub 下载为 ZIP

2. **在 PC 上解压**
   - 右键单击 → 解压缩全部
   - 选择一个文件夹（例：`C:\AMEFA`）

3. **运行安装**
   - 打开解压缩的文件夹
   - 找到 `scripts` 文件夹
   - 双击 `setup.bat`
   - 等待完成

4. **启动系统**
   - 双击 `run_backend.bat`
   - 等待 1-2 分钟

5. **验证是否工作**
   - 打开浏览器：`https://localhost/health`
   - 如果看到 `{"status":"ok"}`，就成功了 ✅

### 在 Linux/macOS 上

```bash
# 下载
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# 安装
bash scripts/setup.sh

# 运行
bash scripts/run_backend.sh
```

## 日常使用工具

**在 Windows 上，这些是您的主要工具：**

| 文件 | 功能 |
|------|------|
| `run_backend.bat` | 启动系统 |
| `stop_backend.bat` | 停止系统 |
| `restart_backend.bat` | 重启（如有故障） |
| `view_logs.bat` | 查看发生的情况 |

只需**双击**您需要的。

## 在 Android 上安装（可选）

AMEFA 包含一个 Android 应用程序，可从您的手机进行咨询：

```bash
# 从项目根文件夹：
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

APK 将出现在：
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

然后将其安装在您的手机上。

## 硬件设置（可选）

如果您想使用物理设备：

### 所需组件
- 1x ESP32-S3（主板）
- 1x INMP441 麦克风（语音录制）
- 1x MAX98357A 放大器（音频响应）
- 1x 3W 扬声器（音频输出）
- 1x OV2640 摄像头（可选，用于照片）

### 接线图

**INMP441 麦克风：**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**MAX98357A 放大器：**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
扬声器 → MAX98357A 的 SPK+ 和 SPK-
```

## 第一次完整测试

### 1. 后端工作
```bash
curl -k https://localhost/health
# 应该响应：{"status":"ok"}
```

### 2. 连接 ESP32（如果您有）
- 通过 USB 连接 ESP32
- 打开 `esp32_firmware` 文件夹
- 在 VS Code 中安装 PlatformIO 扩展
- 编辑 `esp32_firmware/include/user_config.h`：
  ```c
  #define WIFI_SSID "your_wifi"
  #define WIFI_PASSWORD "your_password"
  #define BACKEND_BASE_URL "https://your_ip:8000"
  ```
- 点击 Build → Upload

### 3. 进行咨询
- 按下 ESP32 上的按钮
- 对着麦克风说话
- 等待响应

## 常见问题

| 问题 | 解决方案 |
|------|---------|
| "端口 80/443 被占用" | 另一个程序在使用。关闭 Docker 或 IIS |
| "无法连接到后端" | 检查后端是否正在运行（`run_backend.bat`） |
| "扬声器无声音" | 检查 MAX98357A 连接 |
| "首次运行缓慢" | 正常 - 下载 AI 组件（5-10 分钟） |

## 安全提示

⚠️ **AMEFA 有帮助但不能替代专业医生。**

紧急情况下，请拨打救护车：**120 或您当地的紧急号码。**

## 获得帮助

1. 查看日志：`view_logs.bat`
2. 查看文档：`docs/` 文件夹
3. 在 GitHub 上打开"Issue"描述您的问题
4. 联系您所在机构的技术团队

## 许可

AMEFA 是 MIT 许可证下的开源软件。
您可以自由使用、修改和分发。

## 下一步

现在运行：
```bash
scripts/run_backend.bat    # Windows
scripts/run_backend.sh     # Linux/macOS
```

并在浏览器中打开：**https://localhost/health**

您的系统已准备好！🎉
