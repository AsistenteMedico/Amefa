# PromQL Tuning Playbook (Consult Pipeline)

Guia practica para calibrar budgets y politicas de degradacion en `/consult/audio` y `/consult/image`.

## Grafana quick import

- Dashboard JSON listo para importar: `docs/observability/grafana_consult_tuning_dashboard.json`
- En Grafana: Dashboards > New > Import > Upload JSON file.
- Selecciona tu datasource Prometheus y guarda.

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
