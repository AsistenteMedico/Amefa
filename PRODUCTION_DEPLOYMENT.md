# Production Deployment: Release 04dac0e (May 14, 2026)

Si eres principiante, empieza por [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) y vuelve aqui solo si necesitas los comandos exactos.

## Resumen de Cambios
- **Commit:** 04dac0e - perf: optimize backend/android services and align breaker/docs profiles
- **Archivos modificados:** 28 (635 insertados, 309 eliminados)
- **Componentes:** Backend (LLM/TTS/OCR/RAG/Storage), Android (API/Compressor/ViewModel), Config/Docs

---

## FASE 0: PRE-PRODUCCION (STAGING VALIDATION)

### 0.1 Checklist Pre-Deploy Local

**Status: INICIADO**

- [x] Cambios mergeados a main (commit fd0fcde).
- [x] 121 backend tests pasados.
- [x] Android tests + APK build exitosos.
- [x] 16+ validaciones de arquitectura/config/docs pasadas.
- [ ] **SIGUIENTE:** Preparar Dockerfile y archivos de staging.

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
   git checkout main  # HEAD debe ser fd0fcde
   git log -1 --oneline  # Confirmar: fd0fcde ci: add PR review validation script
   ```

2. **Build Docker image para staging:**
   ```bash
   docker build -f backend/Dockerfile -t ameba-backend:staging-04dac0e .
   # Alternativa (si tienes multi-stage Dockerfile):
   docker build --target=runtime -f backend/Dockerfile -t ameba-backend:staging-04dac0e .
   ```

3. **Verificar imagen:**
   ```bash
   docker images | grep ameba-backend:staging-04dac0e
   # Salida esperada: ameba-backend  staging-04dac0e  <image-id>  <created-time>
   ```

4. **Actualizar docker-compose.prod.yml para staging:**
   ```yaml
   # Reemplazar en services.backend.image:
   image: ameba-backend:staging-04dac0e
   
   # Verificar que variables de STAGING están en .env.staging:
   AI_LLM_TIMEOUT_SECONDS=22
   AI_LLM_RETRY_ATTEMPTS=2
   AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD=4
   AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS=25
   AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS=0.20
   ```

5. **Deploy en staging:**
   ```bash
   docker-compose -f docker-compose.prod.yml --env-file .env.staging up -d backend
   
   # Esperar healthy:
   sleep 10
   curl http://localhost:8000/health
   # Respuesta esperada: {"status": "ok"}
   ```

6. **Verificar logs:**
   ```bash
   docker logs <backend-container-id> --tail 50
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

### 0.4 Validación Android (Staging)

**Test Manual en Emulador/Device:**

1. **Compilar APK Release:**
   ```bash
   cd android_client
   ./gradlew bundleRelease  # o assembleRelease si no tienes keystore
   # Output: app/build/outputs/apk/release/app-release.apk
   ```

2. **Instalar:**
   ```bash
   adb install -r app/build/outputs/apk/release/app-release.apk
   ```

3. **Test Cases (5-10 min):**

   **Case 1: Audio Consult**
   - Abrir app.
   - Settings: Host=staging.backend (IP/DNS), Port=8000, HTTPS=false.
   - Volver a main screen.
   - Presionar "Grabar" → 4 seg → enviar.
   - Verificar: respuesta de texto aparece en <3s.
   - Verificar: sin crashes en logcat.

   **Case 2: Image Consult**
   - Settings: mismo config.
   - Presionar "Select Image" → elegir foto de galería.
   - Escribir pregunta.
   - Presionar Submit.
   - Verificar: respuesta aparece, imagen se comprimió (< 500KB).
   - Verificar: sin crashes.

   **Case 3: TTS Playback (opcional)**
   - Si TTS está habilitado en backend y audio_available=true en respuesta:
   - Presionar botón play de audio.
   - Escuchar respuesta de voz.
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

- [ ] Docker image compilado sin errores: `ameba-backend:staging-04dac0e`
- [ ] Backend deploy en staging exitoso, health check OK.
- [ ] Audio consult smoke test: respuesta OK, sin breaker open.
- [ ] Image consult smoke test: respuesta OK, imagen comprimida.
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
git revert 04dac0e --no-edit
git push origin main
# New HEAD será bba12ab (anterior a 04dac0e)

# 2. Redeploy backend desde versión anterior:
docker pull ameba-backend:prod-bba12ab  # o última versión estable
docker-compose -f docker-compose.prod.yml up -d backend --pull always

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
