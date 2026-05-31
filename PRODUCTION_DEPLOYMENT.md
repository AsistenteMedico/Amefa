# Production Deployment: Release 73c80ff (May 19, 2026)

Si eres principiante, empieza por [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) y vuelve aqui solo si necesitas los comandos exactos.

## Resumen de Cambios
- **Commit:** 73c80ff - feat: add Redis HA and configurable LLM providers
- **Archivos modificados:** 12 (1149 insertados, 99 eliminados)
- **Componentes:** Backend (Redis HA/Sentinel, storage reconnect, LLM providers), Config/Docs, Validation

---

## FASE 0: PRE-PRODUCCION (STAGING VALIDATION)

### 0.1 Checklist Pre-Deploy Local

**Status: INICIADO**

- [x] Cambios mergeados a main (commit 73c80ff).
- [x] Tests focales backend pasados (`test_config_provider`, `test_llm_service`, `test_redis_backend`).
- [x] `docker compose -f docker-compose.prod.yml config` valido.
- [x] Failover Redis HA validado en vivo con trafico real del backend.
- [ ] **SIGUIENTE:** Ejecutar `release_readiness` sobre el stack publicado y completar el gate manual.

Validacion tecnica rapida en entorno de desarrollo (sin bloqueos de politica Git):

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/release_readiness_dev.ps1 -Mode quick -CheckObservability
```

Nota: para decision de release de produccion usar siempre `scripts/release_readiness.ps1` sin `-SkipGitReadiness`.

Interpretacion de decision automatica:
- `AUTO_GO_DEV_ONLY`: validacion tecnica local (no habilita produccion).
- `AUTO_GO`: gate automatizado estricto apto para continuar con gate manual de release.
- `AUTO_NO_GO`: existen fallos obligatorios.

Si falla `Git status limpio`, listar bloqueadores exactos con:

```powershell
git status --porcelain
```

---

### 0.2 Preparación de Staging (DevOps)

**Requisitos:**
- Docker instalado.
- docker-compose disponible.
- Acceso a staging environment.

**Pasos:**

1. **Clone/pull latest main:**
   ```bash
   cd /path/to/production/ameba
   git fetch origin
   git checkout main
   git pull --ff-only origin main
   git log -1 --oneline  # Confirmar: 73c80ff feat: add Redis HA and configurable LLM providers
   ```

2. **Build Docker image para staging:**
   ```bash
   docker build -f backend/Dockerfile -t ameba-backend:staging-73c80ff .
   # Alternativa (si tienes multi-stage Dockerfile):
   docker build --target=runtime -f backend/Dockerfile -t ameba-backend:staging-73c80ff .
   ```

3. **Verificar imagen:**
   ```bash
   docker image inspect ameba-backend:staging-73c80ff --format '{{.Id}}'
   # Salida esperada: sha256:<image-id>
   ```

4. **Actualizar docker-compose.prod.yml para staging:**
   ```yaml
   # Reemplazar en services.backend.image:
   image: ameba-backend:staging-73c80ff
   
   # Verificar que variables de STAGING están en .env.staging:
   AI_LLM_PROVIDER=gemini
   AI_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta
   AI_LLM_API_KEY=<tu_clave_gemini>
   REDIS_SENTINEL_MASTER_NAME=ameba-redis
   REDIS_SENTINEL_NODES=redis-sentinel-1:26379,redis-sentinel-2:26379,redis-sentinel-3:26379
   REDIS_SENTINEL_DB=0
   ```

   Seguridad de secretos en produccion:
   - Definir `AI_LLM_API_KEY` solo en secret manager/variables de entorno del servidor.
   - Nunca enviar la API key desde cliente web/mobile.
   - Nunca imprimir API keys en logs o respuestas HTTP.
   - Rotar la clave inmediatamente si se expone.

5. **Deploy en staging:**
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.staging up -d \
     redis-master redis-replica-1 redis-replica-2 \
     redis-sentinel-1 redis-sentinel-2 redis-sentinel-3 \
     otel-collector backend nginx
   
   # Esperar healthy:
   sleep 10
   curl -k https://localhost/health
   # Respuesta esperada: {"status": "ok"}

    # Probe LLM seguro (requiere JWT admin, no expone secretos):
    curl -k https://localhost/health/llm-probe \
       -H "Authorization: Bearer <admin_jwt>" \
       -H "Content-Type: application/json" \
       -d '{"prompt":"Prueba breve de conectividad"}'
    # Respuesta esperada: status=ok con answer_excerpt/provider/model/confidence
   ```

6. **Verificar logs:**
   ```bash
   docker compose -f docker-compose.prod.yml logs backend --tail 50
   # Debe verse: "Uvicorn running on ...", sin errores
   ```

---

### 0.3 Smoke Tests (Staging Backend)

**Objetivo:** Validar que servicios críticos funcionan sin abrir breaker.

**Test 1: Audio Consult (15 seg)**
```bash
# Preparar archivo WAV de prueba (o usar sample existente)
AUDIO_BASE64=$(cat <<'EOF'
# [base64 encoded PCM 16-bit 16kHz audio file aqui]
EOF
)

curl -X POST http://localhost:8000/consult/audio \
  -H "Content-Type: application/json" \
  -d "{
    \"audio_base64\": \"$AUDIO_BASE64\",
    \"query_type\": \"general\",
    \"language\": \"es\"
  }"

# Respuesta esperada:
# {"response": "...", "consult_id": "uuid", "audio_available": false}
# Status: 200 OK
```

**Test 2: Image Consult (15 seg)**
```bash
# Preparar imagen JPEG de prueba en base64
IMAGE_BASE64=$(base64 -w 0 < /path/to/test/image.jpg)

curl -X POST http://localhost:8000/consult/image \
  -H "Content-Type: application/json" \
  -d "{
    \"image_base64\": \"$IMAGE_BASE64\",
    \"question\": \"que ves en esta imagen\",
    \"query_type\": \"general\"
  }"

# Respuesta esperada: 200 OK con respuesta de OCR/LLM
```

**Test 3: Breaker No Abre (monitor logs)**
```bash
# Ejecutar durante 5 min en staging mientras hay tráfico:
docker logs <backend-id> -f | grep -i "circuit breaker"

# Esperado: NO debe ver "OPENED"
# Si ves "transient error" es OK (retry funcionando)
```

---

### 0.4 Validación Cliente (`android_app`) en Staging

**Validación base del cliente principal web/PWA:**

1. **Compilar cliente:**
   ```bash
   cd android_app
   npm ci
   npm run lint
   npm run build
   # Output: dist/
   ```

2. **Ejecutar servidor local del cliente apuntando al backend staging:**
   ```bash
   BACKEND_BASE_URL=https://tu-staging.example.com npm run dev
   ```

3. **Test Cases (5-10 min):**

   **Case 1: Prospecto/imagen**
   - Abrir `android_app` en navegador o webview móvil.
   - Verificar que `BACKEND_BASE_URL` apunta al staging.
   - Subir una imagen y formular la consulta.
   - Verificar: respuesta llega desde backend sin errores 4xx/5xx.

   **Case 2: Chat médico**
   - Enviar una consulta textual.
   - Verificar: respuesta llega a través del backend (`/consult/text`).

   **Case 3: Chat psicoemocional**
   - Enviar una consulta con contexto de estado de ánimo.
   - Verificar: respuesta llega desde backend y queda registrada en historial.
   - Verificar: sin crashes en reproductor.

4. **Logcat Check:**
   ```bash
   adb logcat | grep -i "AMEFA\|error\|crash"
   # Esperado: logs normales, sin stack traces
   ```

---

### 0.5 Métricas y Monitoreo (Staging)

**Si tienes Prometheus/Grafana:**

1. **Acceder a Prometheus dashboard:**
   ```
   http://prometheus-server:9090
   ```

2. **Queries importantes:**
   ```
   ai_circuit_breaker_events_total{service="llm", event="open"}
   # Esperado: 0 o muy bajo durante 5 min de tráfico normal
   
   request_latency_seconds{quantile="0.99"}
   # Esperado: < 2s (mejor si < 1.5s)
   
   ai_retry_attempts_total{service="llm", status="exhausted"}
   # Esperado: 0 (no debe haber retries exhaustos en staging normal)
   ```

**Si no tienes Prometheus:**

Analizar logs manualmente:
```bash
# Contar eventos de breaker:
docker logs <backend-id> | grep "circuit breaker" | wc -l
# Esperado: < 5

# Revisar latencias:
docker logs <backend-id> | grep "elapsed" | tail -20
# Esperado: la mayoría < 1000ms
```

---

### 0.6 Sign-Off Pre-Producción

**Checklist final (marcar cuando completado):**

- [ ] Docker image compilado sin errores: `ameba-backend:staging-73c80ff`
- [ ] Backend deploy en staging exitoso, health check OK.
- [ ] Audio consult smoke test: respuesta OK, sin breaker open.
- [ ] Image consult smoke test: respuesta OK, imagen comprimida.
- [ ] Redis Sentinel resuelve master y el backend sigue escribiendo tras failover.
- [ ] Android APK release compilado sin errores.
- [ ] Android manual test: audio, imagen, sin crashes.
- [ ] Métricas: circuit breaker bajo/nulo, latencias normales.
- [ ] Logs: sin "circuit breaker OPENED", sin stack traces.
- [ ] Tech Lead: "Pre-producción validada, OK para producción."

**Si TODOS los checks pasan:**
→ **FASE 0 COMPLETADA, PROCEDER A FASE 1-2 (Rollback Plan + Comunicación)**

**Si hay fallos:**
→ Investigar, documentar, ajustar config/código, re-validar.

---

## FASE 1: ROLLBACK PLAN (20 min - hoy antes de deploy)

### Pasos de Rollback Inmediato

Si algo falla en producción (error rate > 5%, crashes > 2%, breaker abre > 10/min):

```bash
# 1. Revertir commit en main:
cd /path/to/production/ameba
git revert 73c80ff --no-edit
git push origin main
# New HEAD será un commit de revert sobre la última versión estable publicada

# 2. Redeploy backend desde versión anterior:
docker pull ameba-backend:prod-ultima-estable  # o última versión estable conocida
docker compose -f docker-compose.prod.yml up -d backend nginx --pull always

# 3. Redeploy Android:
# - Si Google Play: rollback staged rollout.
# - Si manual: distribuir APK anterior.
```

---

## FASE 2-3: COMUNICACIÓN Y DEPLOY (TBD)

**Fase 2 (Comunicación):** Mañana 7-8 AM → notificar team.
**Fase 3 (Deploy Prod):** Mañana 2-4 AM UTC → ventana de bajo tráfico.

---

## Contactos de Emergencia

- **Backend Engineer On-Call:** [to be filled]
- **DevOps On-Call:** [to be filled]
- **Tech Lead:** [to be filled]
- **Escalation:** Slack #incidents

---

## Logs de Deployment

**Staging Pre-Prod:**
- Fecha/Hora completado: [TBD]
- Quien: [TBD]
- Status: Pendiente (esperando inicio de Fase 0)

**Producción:**
- Fecha/Hora deploy: [TBD - Mañana 2-4 AM UTC]
- Status: [TBD]
- Rollback (si aplica): [TBD]
