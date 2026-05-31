# PromQL Tuning Playbook (Consult Pipeline)

Guia practica para calibrar budgets y politicas de degradacion en `/consult/audio` y `/consult/image`.

## Grafana quick import

- Dashboard JSON listo para importar: `docs/observability/grafana_consult_tuning_dashboard.json`
- En Grafana: Dashboards > New > Import > Upload JSON file.
- Selecciona tu datasource Prometheus y guarda.

## Observability stack quick start (Prometheus + Alertmanager + Grafana)

Archivos base del stack:
- `docker-compose.observability.yml`
- `docs/observability/stack/prometheus/prometheus.yml`
- `docs/observability/stack/alertmanager/alertmanager.yml`
- `docs/observability/stack/alertmanager/alertmanager.channels.example.yml`
- `docs/observability/stack/alertmanager/alertmanager.channels.local.sample.yml`
- `docs/observability/stack/grafana/provisioning/datasources/datasource.yml`
- `docs/observability/stack/grafana/provisioning/dashboards/dashboard.yml`

Arranque:

```bash
docker compose -f docker-compose.observability.yml up -d
```

Atajo con script (recomendado):

```bash
bash start_observability.sh up production
```

```powershell
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command up -Profile production
```

One-click (up + health-check):

```bash
bash start_observability.sh upcheck production
```

```powershell
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command upcheck -Profile production
```

Parada:

```bash
docker compose -f docker-compose.observability.yml down
```

```bash
bash start_observability.sh down production
```

```powershell
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command down -Profile production
```

URLs:
- Prometheus: `http://localhost:9090`
- Alertmanager: `http://localhost:9093`
- Grafana: `http://localhost:3000` (admin/admin)

Enrutado por severidad (Alertmanager):
- `severity=critical` se enruta a receiver `backend-critical`.
- `severity=warning` se enruta a receiver `backend-warning`.
- Config actual segura por defecto: receivers sin destino externo (no-op) hasta configurar canales reales.

Health-check rapido del stack:

```bash
bash check_observability.sh
```

```powershell
PowerShell -ExecutionPolicy Bypass -File check_observability.ps1
```

```powershell
check_observability.bat
```

Prueba sintetica de enrutado warning/critical en Alertmanager:

```bash
bash test_alert_routing.sh
```

```powershell
PowerShell -ExecutionPolicy Bypass -File test_alert_routing.ps1
```

Opciones utiles:
- `--alertmanager-url http://localhost:9093`
- `--wait-seconds 20`
- `--ttl-seconds 120`

Tambien disponible desde el launcher principal:

```bash
bash start_observability.sh check production
```

Opciones utiles:
- `--prometheus-url http://localhost:9090`
- `--alertmanager-url http://localhost:9093`
- `--grafana-url http://localhost:3000`
- `--grafana-user admin --grafana-password admin`
- `--prometheus-job amefa-backend`

Nota:
- El scrape target por defecto es `host.docker.internal:8000`.
- Si tu backend escucha en otro host/puerto, ajusta `docs/observability/stack/prometheus/prometheus.yml`.
- Para activar notificaciones reales, edita `docs/observability/stack/alertmanager/alertmanager.yml` y agrega webhook/email/slack en `backend-warning` y `backend-critical`.

Activacion segura de canales reales (sin tocar archivo base):
1. Copiar plantilla:
  - `docs/observability/stack/alertmanager/alertmanager.channels.example.yml`
2. Guardar como un archivo local no versionado (ejemplo):
  - `docs/observability/stack/alertmanager/alertmanager.channels.local.yml`
3. Ajustar URLs/credenciales de `backend-warning` y `backend-critical`.
4. Arrancar stack indicando config alterna:

```bash
ALERTMANAGER_CONFIG_FILE=./docs/observability/stack/alertmanager/alertmanager.channels.local.yml \
bash start_observability.sh upcheck production
```

```powershell
$env:ALERTMANAGER_CONFIG_FILE='./docs/observability/stack/alertmanager/alertmanager.channels.local.yml'
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command upcheck -Profile production
```

Runbook recomendado:
- `docs/observability/alertmanager_channels_runbook.md`

## Prometheus alert rules quick setup

- Reglas listas: `docs/observability/prometheus_alert_rules.yml`
- Perfil staging: `docs/observability/prometheus_alert_rules.staging.yml`
- Perfil production: `docs/observability/prometheus_alert_rules.production.yml`
- Incluye alertas para: p95 stage latency, degraded ratio, budget remaining bajo, breaker open/fast-fail y miss rate de OCR fallback.

Seleccion recomendada:
- Staging: mas tolerante para evitar ruido durante pruebas.
- Production: mas estricto para detectar degradacion antes.

Ejemplo de inclusion en `prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/alert_rules/amefa_observability.yml
```

Ejemplo Docker mount:

```yaml
volumes:
  - ./docs/observability/prometheus_alert_rules.production.yml:/etc/prometheus/alert_rules/amefa_observability.yml:ro
```

Nota: los thresholds son iniciales para staging y deben calibrarse con carga real.

Compatibilidad:
- `docs/observability/prometheus_alert_rules.yml` se mantiene como starter baseline.

Para usar reglas de staging en el stack quick-start:
1. Usa profile `staging` en el script launcher.
2. Ejemplo:

```bash
bash start_observability.sh up staging
```

```powershell
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command up -Profile staging
```

## 1) Latencia por etapa (p50/p95/p99)

Usa ventanas de 5 minutos para tuning en tiempo real.

### p50 por stage/modality

```promql
histogram_quantile(
  0.50,
  sum by (le, stage, modality) (
    rate(ai_stage_duration_seconds_bucket[5m])
  )
)
```

### p95 por stage/modality

```promql
histogram_quantile(
  0.95,
  sum by (le, stage, modality) (
    rate(ai_stage_duration_seconds_bucket[5m])
  )
)
```

### p99 por stage/modality

```promql
histogram_quantile(
  0.99,
  sum by (le, stage, modality) (
    rate(ai_stage_duration_seconds_bucket[5m])
  )
)
```

## 2) Ratio de degradacion por etapa

Mide que porcentaje de requests termina con skip por budget.

### Audio: stage degradado / requests de audio

```promql
sum by (stage) (
  rate(ai_consult_degraded_total{modality="audio", reason="budget"}[5m])
)
/
clamp_min(
  sum(rate(http_requests_total{path="/consult/audio", status="200"}[5m])),
  0.001
)
```

### Image: stage degradado / requests de image

```promql
sum by (stage) (
  rate(ai_consult_degraded_total{modality="image", reason="budget"}[5m])
)
/
clamp_min(
  sum(rate(http_requests_total{path="/consult/image", status="200"}[5m])),
  0.001
)
```

## 3) Presupuesto restante antes del gate de stage

Sirve para detectar budgets demasiado agresivos.

### p50 de remaining budget por stage/modality

```promql
histogram_quantile(
  0.50,
  sum by (le, stage, modality) (
    rate(ai_consult_budget_remaining_seconds_bucket[5m])
  )
)
```

### p95 de remaining budget por stage/modality

```promql
histogram_quantile(
  0.95,
  sum by (le, stage, modality) (
    rate(ai_consult_budget_remaining_seconds_bucket[5m])
  )
)
```

Interpretacion rapida:
- Si p95 de `remaining` llega cerca de 0 en una etapa y sube el ratio de degradacion, ese stage esta sub-presupuestado.
- Si `remaining` es alto y aun hay degradacion, revisa orden de stages o thresholds de required_seconds.

## 4) Presion en circuit breaker

### Tasa de apertura por servicio

```promql
sum by (service) (
  rate(ai_circuit_breaker_events_total{event="open"}[5m])
)
```

### Tasa de fast-fail por servicio

```promql
sum by (service) (
  rate(ai_circuit_breaker_events_total{event="fast_fail"}[5m])
)
```

### Relacion fast-fail / open

```promql
sum by (service) (
  rate(ai_circuit_breaker_events_total{event="fast_fail"}[15m])
)
/
clamp_min(
  sum by (service) (
    rate(ai_circuit_breaker_events_total{event="open"}[15m])
  ),
  0.001
)
```

Interpretacion rapida:
- `open` alto + `fast_fail` alto: dependencia inestable (o timeout demasiado agresivo).
- `open` bajo + `fast_fail` alto: cooldown largo o threshold muy bajo para la carga real.

## 5) Input profile y costo esperado

### Audio bytes (p50/p95)

```promql
histogram_quantile(
  0.50,
  sum by (le) (rate(ai_input_size_bucket{modality="audio", metric="audio_bytes"}[5m]))
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(ai_input_size_bucket{modality="audio", metric="audio_bytes"}[5m]))
)
```

### Image pixels (p50/p95)

```promql
histogram_quantile(
  0.50,
  sum by (le) (rate(ai_input_size_bucket{modality="image", metric="image_pixels"}[5m]))
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(ai_input_size_bucket{modality="image", metric="image_pixels"}[5m]))
)
```

### Prompt chars por modalidad (p95)

```promql
histogram_quantile(
  0.95,
  sum by (le, modality) (
    rate(ai_input_size_bucket{metric="prompt_chars"}[5m])
  )
)
```

## 6) OCR fallback effectiveness

### Exito de fallback por destino

```promql
sum by (to_engine) (
  rate(ai_ocr_fallback_total{outcome="success"}[15m])
)
/
clamp_min(
  sum by (to_engine) (
    rate(ai_ocr_fallback_total{outcome="attempt"}[15m])
  ),
  0.001
)
```

### Miss rate de fallback por destino

```promql
sum by (to_engine) (
  rate(ai_ocr_fallback_total{outcome="miss"}[15m])
)
/
clamp_min(
  sum by (to_engine) (
    rate(ai_ocr_fallback_total{outcome="attempt"}[15m])
  ),
  0.001
)
```

## 7) Regla de ajuste sugerida (operativa)

Ajusta de forma incremental (10-20% por cambio), 24h por iteracion:

1. Si p95 stage > budget_stage y degradacion alta: subir budget de ese stage o bajar costo de input.
2. Si p95 stage << budget_stage y degradacion baja: bajar budget para liberar margen a otro stage.
3. Si breaker `open` y `fast_fail` crecen: revisar timeout y retries de dependencia externa.
4. Si OCR fallback success rate baja: cambiar `AI_OCR_FALLBACK_MODE` o `AI_OCR_MAX_ENGINES_PER_REQUEST`.

## 8) Ventanas recomendadas

- Operacion en vivo: 5m
- Analisis de tendencia diaria: 1h
- Comparacion antes/despues de cambio: 24h

## 9) LLM Probe Alerting (hecho vs ruido)

Objetivo: decidir escalado con evidencia rapida sobre el endpoint admin `/health/llm-probe`.

Metricas base:
- `llm_probe_events_total{provider,result}`
- `result`: `ok`, `error`, `missing_key`, `disabled`, `rate_limited`

Consultas operativas:

Errores por proveedor (ultimos 10m):

```promql
sum by (provider) (
  increase(llm_probe_events_total{result="error"}[10m])
)
```

Rate-limited total (ultimos 10m):

```promql
sum(
  increase(llm_probe_events_total{result="rate_limited"}[10m])
)
```

Missing key por proveedor (ultimos 15m):

```promql
sum by (provider) (
  increase(llm_probe_events_total{result="missing_key"}[15m])
)
```

Interpretacion rapida:
1. `error` sostenido: incidente real de conectividad/configuracion con proveedor.
2. `rate_limited` en pico: abuso o automatizacion incorrecta; revisar frecuencia de probes.
3. `missing_key`: drift de secretos o despliegue incompleto; corregir antes de escalar al proveedor.

Reglas incluidas:
- Baseline: `docs/observability/prometheus_alert_rules.yml`
- Staging: `docs/observability/prometheus_alert_rules.staging.yml`
- Production: `docs/observability/prometheus_alert_rules.production.yml`
