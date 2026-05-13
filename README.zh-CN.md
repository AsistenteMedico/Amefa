# AMEFA（家庭医疗助手）— 技术文档

如果你只需要一份新手指南，请先阅读 [GUIA_USUARIO_ZH-CN.md](GUIA_USUARIO_ZH-CN.md)。

## 推荐阅读路径

- 最终用户: [GUIA_USUARIO_ZH-CN.md](GUIA_USUARIO_ZH-CN.md)
- 部署与运维: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- 安装与测试: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- 文档总入口: [README.md](README.md)

## 架构概述

AMEFA是一个智能医疗咨询平台，连接：

- **边缘设备** (ESP32-CAM或Android客户端)
- **FastAPI后端** (音频/图像处理、OCR、LLM、TTS)
- **可观测性堆栈** (Prometheus、Alertmanager、Grafana)
- **Docker基础设施** (Docker Compose带profiles)

## 主要组件

### 1. FastAPI后端 (backend/)

**安全堆栈：**
- JWT HS256 (python-jose 3.3.0): TTL 900s，用`JWT_PREVIOUS_SECRET`实现密钥轮换
- 速率限制: 60 req/min全局(slowapi)，20 req/min on `/auth/token`
- CORS验证`CORS_ALLOWED_ORIGINS`
- Pydantic v2验证: `extra="forbid"`，`str_strip_whitespace=True`

**主要路由 (app/routers/):**

| 路由 | 方法 | 输入 | 输出 | 说明 |
|------|------|------|------|------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**服务 (app/services/):**

| 服务 | 职责 | 流程 |
|------|------|------|
| input_validation.py | Base64解码、MIME验证、预压缩 | 验证→解码→存储 |
| audio_processor.py | PCM→WAV、能量归一化 | 验证→预处理 |
| stt_service.py | 语音转文本(OpenAI Whisper备选) | 音频字节→转录 |
| ocr_service.py | Tesseract + 备选链 | 图像→文本 |
| rag_service.py | 向量文档搜索(stub) | 查询→相关文档 |
| llm_service.py | 响应生成(LLaMA via ollama/vLLM + 备选) | 上下文→响应文本 |
| tts_service.py | 语音合成(MusicGen / TTS HTTP) | 文本→audio WAV |
| guardrails_service.py | 紧急情况检测、标记 | 响应→紧急程度 |
| consult_service.py | 主协调器 | 音频/图像→ConsultResult |

**预算和降级：**

每个阶段都有延迟预算，可以降级：

```python
_STAGE_BUDGETS = {
    "stt": 15,       # 秒
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

### 2. ESP32设备 (esp32_firmware/)

**硬件：**
- 微控制器: ESP32-S3 (双核240MHz, PSRAM 8MB)
- 音频传感器: INMP441 (I2S RX 16kHz PCM 16-bit)
- 摄像头: OV2640 (JPEG 320x240)
- 输出: MAX98357A + 3W扬声器 (I2S TX)
- 控制: Servo FS5106R (PWM 50Hz)

**主流程 (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // WiFi重新连接
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // 指数退避
  }
  
  // 在80% TTL时刷新令牌
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // 捕获音频 (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "诊断语音");
  
  // 如果响应包含"activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "分析照片");
  }
  
  delay(2000);
}
```

### 3. 可观测性堆栈

**组件 (docker-compose.observability.yml):**

| 服务 | 端口 | 职责 |
|------|------|------|
| Prometheus | 9090 | 抓取FastAPI指标@ :8000/metrics (JWT保护) |
| Alertmanager | 9093 | 告警评估和路由 |
| Grafana | 3000 | 仪表板+告警规则 |

**告警规则(Staging vs 生产):**

| 告警 | Staging | 生产 | 操作 |
|------|---------|------|------|
| p95阶段延迟 | > 8s per 15m | > 6s per 10m | 警告 |
| 音频降级比例 | > 15% in 10m | > 8% in 10m | 警告 |
| 断路器打开 | 5m | 3m | 关键 |

文件:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## 技术配置(环境变量)

**.env文件**

```bash
# ── JWT安全 ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── 网络 / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── 速率限制 ──
RATE_LIMIT_PER_MINUTE=60

# ── 存储 ──
STORAGE_PERSIST=false

# ── 日志 ──
LOG_LEVEL=INFO

# ── AI服务 ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── 可观测性 ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── 重试和断路器 ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## 测试和验证

### 1. 单元测试 (backend/tests/)

```bash
python -m pytest backend/tests -v

# 覆盖范围:
# - test_api_contract.py: 请求/响应验证
# - test_consult.py: 编排和预算
# - test_input_validation.py: 解码和预压缩
```

### 2. 集成测试(无真实硬件)

```bash
bash scripts/test_integration.sh

# 步骤:
# 1. docker-compose up
# 2. 等待 /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. 性能调优

**仪表板:** `docs/observability/grafana_consult_tuning_dashboard.json`

**手册:** `docs/observability/promql_tuning_playbook.md`

## 技术故障排除

### JWT快速过期

**诊断:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**解决方案:**

- 在ESP32上同步NTP
- 增加`JWT_EXPIRES_SECONDS`
- 验证`JWT_PREVIOUS_SECRET`部署

### 断路器打开(LLM)

**诊断:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**常见原因:**

- LLM超时过低: 增加`AI_LLM_TIMEOUT_SECONDS`
- Ollama不可达: 验证连接性
- 速率限制: 检查指数退避

## 快速参考

- 代码: `backend/app/main.py`
- 配置: `.env.example`
- 测试: `backend/tests/`
- 指标: `backend/observability/metrics.py`

