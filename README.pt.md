# AMEFA (Assistente Medico Familiar) — Documentacao Tecnica

Se voce precisa apenas de um guia para iniciantes, comece por [GUIA_USUARIO_PT.md](GUIA_USUARIO_PT.md).

## Percurso Recomendado

- Usuario final: [GUIA_USUARIO_PT.md](GUIA_USUARIO_PT.md)
- Deploy/operacoes: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Setup e testes: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Portal principal da documentacao: [README.md](README.md)

## Visao Geral da Arquitetura

AMEFA é uma plataforma inteligente de consulta medica conectando:

- **Dispositivos edge** (ESP32-CAM ou clientes Android)
- **Backend FastAPI** (processamento audio, imagem, OCR, LLM, TTS)
- **Stack de observabilidade** (Prometheus, Alertmanager, Grafana)
- **Infraestrutura Docker** (Docker Compose com profiles)

## Componentes Principais

### 1. Backend FastAPI (backend/)

**Stack de Seguranca:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, rotacao de chave com `JWT_PREVIOUS_SECRET`
- Rate limiting: 60 req/min global (slowapi), 20 req/min em `/auth/token`
- CORS validado contra `CORS_ALLOWED_ORIGINS`
- Validacao Pydantic v2: `extra="forbid"`, `str_strip_whitespace=True`

**Rotas Principais (app/routers/):**

| Rota | Metodo | Entrada | Saida | Notas |
|------|--------|---------|-------|-------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**Servicos (app/services/):**

| Servico | Responsabilidade | Fluxo |
|---------|------------------|-------|
| input_validation.py | Decodificar base64, validacao MIME, precompress | Validacao → Decodificacao → Armazenamento |
| audio_processor.py | PCM → WAV, normalizacao energia | Validacao → Preprocessamento |
| stt_service.py | Speech-to-text (fallback Whisper OpenAI) | Bytes audio → transcricao |
| ocr_service.py | Tesseract + cadeia fallback | Imagem → texto |
| rag_service.py | Busca vetorial documentos (stub) | Query → documentos relevantes |
| llm_service.py | Geracao resposta (LLaMA via ollama/vLLM + fallback) | Contexto → texto resposta |
| tts_service.py | Sintese de fala (MusicGen / TTS HTTP) | Texto → audio WAV |
| guardrails_service.py | Deteccao emergencia, flagging | Resposta → urgency_level |
| consult_service.py | Orquestrador principal | Audio/Imagem → ConsultResult |

**Orcamentos e Degradacao:**

Cada etapa tem orcamento de latencia e pode degradar:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # segundos
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

### 2. Dispositivo ESP32 (esp32_firmware/)

**Hardware:**
- Micro: ESP32-S3 (Dual-core 240MHz, PSRAM 8MB)
- Sensor audio: INMP441 (I2S RX 16kHz PCM 16-bit)
- Camera: OV2640 (JPEG 320x240)
- Saida: MAX98357A + alto-falante 3W (I2S TX)
- Controle: Servo FS5106R (PWM 50Hz)

**Fluxo Principal (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // Reconexao WiFi
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // com backoff exponencial
  }
  
  // Atualiza token em 80% TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // Captura audio (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "fala diagnostica");
  
  // Se resposta contem "activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "analisar foto");
  }
  
  delay(2000);
}
```

### 3. Stack de Observabilidade

**Componentes (docker-compose.observability.yml):**

| Servico | Porta | Responsabilidade |
|---------|-------|-------------------|
| Prometheus | 9090 | Scraping metricas FastAPI @ :8000/metrics (protegido por JWT) |
| Alertmanager | 9093 | Avaliacao e roteamento alertas |
| Grafana | 3000 | Dashboards + regras alertas |

**Regras de Alerta (Staging vs Producao):**

| Alerta | Staging | Producao | Acao |
|--------|---------|----------|------|
| p95 latencia etapa | > 8s por 15m | > 6s por 10m | Aviso |
| Razao degradacao audio | > 15% em 10m | > 8% em 10m | Aviso |
| Circuit breaker aberto | por 5m | por 3m | Critico |

Arquivos:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Configuracao Tecnica (Variaveis de Ambiente)

**.env File**

```bash
# ── Seguranca JWT ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── Rede / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Armazenamento ──
STORAGE_PERSIST=false

# ── Logging ──
LOG_LEVEL=INFO

# ── Servicos IA ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── Observabilidade ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry e Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Testes e Validacao

### 1. Testes Unitarios (backend/tests/)

```bash
python -m pytest backend/tests -v

# Cobertura:
# - test_api_contract.py: Validacao request/response
# - test_consult.py: Orquestracao e orcamentos
# - test_input_validation.py: Decodificacao e precompress
```

### 2. Testes de Integracao (sem hardware real)

```bash
bash scripts/test_integration.sh

# Etapas:
# 1. docker-compose up
# 2. Aguarda /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. Sintonia de Desempenho

**Dashboard:** `docs/observability/grafana_consult_tuning_dashboard.json`

**Playbook:** `docs/observability/promql_tuning_playbook.md`

## Troubleshooting Tecnico

### JWT Expira Rapidamente

**Diagnostico:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**Solucao:**

- Sincronizar NTP em ESP32
- Aumentar `JWT_EXPIRES_SECONDS`
- Verificar deployment de `JWT_PREVIOUS_SECRET`

### Circuit Breaker Aberto (LLM)

**Diagnostico:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**Causas Frequentes:**

- Timeout LLM muito baixo: aumentar `AI_LLM_TIMEOUT_SECONDS`
- Ollama inacessivel: verificar conectividade
- Rate limit: revisar backoff exponencial

## Referencias Rapidas

- Codigo: `backend/app/main.py`
- Configuracao: `.env.example`
- Testes: `backend/tests/`
- Metricas: `backend/observability/metrics.py`

