# AMEFA - 新手用户指南

本指南用简单的话解释 AMEFA，面向没有技术背景的人。
如果有些内容听起来很复杂，可以把 AMEFA 想成由 3 部分组成的系统：

- 一个负责思考和回答的中心服务器
- 一个用于 ESP32 板子的固件，负责采集音频、图像并播放回复
- 一个 Android 应用，用手机来使用这个系统

如果你想看完整的技术版本，请查看 [README.zh-CN.md](README.zh-CN.md)。

如果你需要一份简单的部署和生产流程指南，请查看 [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md)。

如果你需要进阶安装详情（环境变量、CI/CD），请查看 [SETUP.md](SETUP.md)。

## 1. AMEFA 的作用

AMEFA 帮助通过语音或图像收集信息，把它们发送到后端，再返回结果。
基本流程如下：

1. 设备采集音频或图像。
2. 后端处理这些信息。
3. 系统生成文字或语音回复。
4. 如果你使用 ESP32 板子，扬声器可以播放回复。
5. 如果你使用 Android 应用，可以在屏幕上看到结果并听到它。

## 2. 开始前你需要准备什么

### 使用后端

- Windows、Linux 或 macOS
- 如果想要最简单的安装方式，使用 Docker Desktop
- 如果你想不使用 Docker 运行后端，需要 Python 3.9+
- Git 用于下载项目

### 使用 ESP32 固件

- 兼容的 ESP32 板子
- USB 数据线
- 安装了 PlatformIO 的 Visual Studio Code，或者 PlatformIO CLI
- 设备要连接的 Wi-Fi 网络

### 使用 Android 应用

- 一台 Android 手机
- 如果你想编译 APK，需要 Android SDK 和 Java 17
- USB 数据线或 ADB，用于把应用安装到手机上

## 3. 安装后端

对于新手来说，最简单的方法是使用 Docker。

### 推荐方式：Docker

1. 安装 Docker Desktop。
2. 在项目文件夹中打开终端。
3. 运行准备脚本：

```powershell
scripts\setup.bat
```

4. 启动后端：

```powershell
start.bat
```

5. 打开浏览器，检查系统是否有响应：

```text
https://localhost/health
```

如果一切正常，你会看到类似下面的结果：

```json
{"status":"ok"}
```

### 高级方式：不使用 Docker 运行

如果你想更自由地修改后端，可以使用这个方式。

1. 创建 Python 虚拟环境。
2. 安装后端依赖。
3. 用 Uvicorn 启动 FastAPI。

Windows 示例：

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# 可选 (~500MB)：仅当需要高级AI OCR时安装 (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA 使用 Tesseract OCR（已包含）可以在不安装可选软件包的情况下运行。仅当您需要更高级的基于AI的文本识别时才安装 `requirements-optional.txt`。

### 每一步的作用

- `setup.bat` 准备基础配置文件。
- `start.bat` 启动容器。
- `/health` 用来检查后端是否正常运行。

## 4. 后端基础配置

在使用 AMEFA 之前，请检查 `.env` 文件。

最重要的值有：

- `JWT_SECRET`：保护身份验证。
- `JWT_EXPIRES_SECONDS`：访问有效时间。
- `CORS_ALLOWED_ORIGINS`：允许你的应用或浏览器与后端通信。
- `RATE_LIMIT_PER_MINUTE`：请求限制。
- `STORAGE_PERSIST`：决定数据只保存在内存里，还是也写入磁盘。

如果不确定该填什么，先使用示例文件里的值，只修改你设备的 IP 或域名。

## 5. 安装和加载 ESP32 固件

固件就是安装在 ESP32 板子里的程序。
它主要做三件事：

- 连接 Wi-Fi
- 采集音频或图像
- 把信息发送到后端并播放回复

### 第 1 步：打开正确的文件夹

在 Visual Studio Code 或终端中打开 `esp32_firmware/`。

### 第 2 步：配置网络和后端

编辑 [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) 并填写：

- Wi-Fi 名称
- Wi-Fi 密码
- 后端地址
- 设备凭据（如果需要）

### 第 3 步：编译固件

如果你使用 PlatformIO CLI，可运行：

```bash
pio run -e esp32s3
```

如果你的板子是 legacy 变体，项目也支持 `esp32cam` 环境。

### 第 4 步：把固件烧录到板子上

编译完成后，通过 USB 上传固件：

```bash
pio run -e esp32s3 -t upload
```

### 第 5 步：检查是否工作正常

板子启动正常时，通常会：

- 连接到 Wi-Fi
- 向后端请求 token
- 录制一小段音频
- 把请求发送到后端
- 如果一切正常，播放回复

### 如果一切正常，你应该看到

- 状态灯不再像错误那样闪烁
- 控制台显示连接成功消息
- 后端收到来自板子的请求

## 6. 安装 Android APK

Android 应用可以让你在手机上使用 AMEFA。

### 第 1 步：准备环境

在 Windows 上，最简单的方法是使用自动脚本：

```text
scripts\setup_android_tools.bat
```

这个脚本会帮助准备 Java、Android SDK 和必要工具。

### 第 2 步：构建 APK

环境准备好后，编译应用：

```text
scripts\build_android_apk.bat
```

在 Linux 或 macOS 上，使用：

```bash
bash scripts/build_android_apk.sh
```

### 第 3 步：找到生成的 APK

文件通常在这里：

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### 第 4 步：安装到手机上

有两种简单方式：

#### 方式 A：把文件复制到手机

1. 通过 USB 连接手机。
2. 把 APK 复制到手机存储。
3. 在文件管理器中打开 APK。
4. 确认安装。

#### 方式 B：使用 ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### 第 5 步：在应用中设置后端地址

打开应用后：

1. 进入设置。
2. 输入后端的 IP 或域名。
3. 保存更改。
4. 检查应用是否能连接。

## 7. 日常如何使用 AMEFA

### 如果你在浏览器中使用后端

1. 启动后端。
2. 检查 `/health`。
3. 使用应用或板子发送音频或图像。

### 如果你使用 ESP32 板子

1. 打开板子。
2. 等待 Wi-Fi 连接完成。
3. 对着麦克风说话，或开始采集。
4. 等待语音或 LED 回复，取决于配置。

### 如果你使用 Android

1. 打开应用。
2. 检查后端是否已配置。
3. 点击音频或图像功能。
4. 阅读或收听回复。

## 8. 常见问题和简单处理

### 后端无法打开

- 检查 Docker 是否正在运行。
- 检查后端容器是否正确启动。
- 打开 `https://localhost/health`。

### ESP32 无法连接

- 检查 Wi-Fi 名称和密码。
- 检查后端地址。
- 如果修改了配置，请重新编译固件。

### Android 应用无法连接

- 检查后端 IP 或域名。
- 确认手机在正确的网络中。
- 确认后端正在运行。

### 去哪里寻求帮助

- 如果问题是技术问题，请打开你所用语言的技术 README。
- 如果你只需要部署步骤，请打开 [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md)。
