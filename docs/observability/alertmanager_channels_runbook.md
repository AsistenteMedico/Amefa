# Alertmanager Channels Runbook

## Objetivo

Configurar y operar canales de alerta por severidad sin exponer secretos y con rotacion controlada.

## Archivos

- Base segura (sin destinos externos):
  - docs/observability/stack/alertmanager/alertmanager.yml
- Plantilla versionada para referencia:
  - docs/observability/stack/alertmanager/alertmanager.channels.example.yml
- Plantilla local para copiar y editar:
  - docs/observability/stack/alertmanager/alertmanager.channels.local.sample.yml
- Archivo local real (no versionado):
  - docs/observability/stack/alertmanager/alertmanager.channels.local.yml

## Politica de enrutado

- severity=warning -> receiver backend-warning
- severity=critical -> receiver backend-critical

## Activacion segura

1. Copiar plantilla local:

```bash
cp docs/observability/stack/alertmanager/alertmanager.channels.local.sample.yml \
   docs/observability/stack/alertmanager/alertmanager.channels.local.yml
```

```powershell
Copy-Item docs/observability/stack/alertmanager/alertmanager.channels.local.sample.yml \
          docs/observability/stack/alertmanager/alertmanager.channels.local.yml
```

2. Editar destinos reales en backend-warning y backend-critical.
3. Confirmar que no hay secretos en texto plano fuera del archivo local.
4. Arrancar stack con config alternativa:

```bash
ALERTMANAGER_CONFIG_FILE=./docs/observability/stack/alertmanager/alertmanager.channels.local.yml \
  bash start_observability.sh upcheck production
```

```powershell
$env:ALERTMANAGER_CONFIG_FILE='./docs/observability/stack/alertmanager/alertmanager.channels.local.yml'
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command upcheck -Profile production
```

## Verificacion operativa

1. Ejecutar check del stack:

```bash
bash check_observability.sh
```

2. Validar Alertmanager UI:
- http://localhost:9093
- Verificar route tree y receivers backend-warning/backend-critical.

3. Validar Prometheus rules:
- Confirmar alertas de llm_probe_events_total en perfil activo.

4. Ejecutar prueba sintetica de enrutado:

```bash
bash test_alert_routing.sh
```

```powershell
PowerShell -ExecutionPolicy Bypass -File test_alert_routing.ps1
```

## Rotacion de credenciales

Frecuencia sugerida:
- Cada 90 dias para webhooks y SMTP password.
- Inmediata ante sospecha de exposicion.

Procedimiento:
1. Crear credencial nueva en proveedor (webhook token o SMTP secret).
2. Actualizar docs/observability/stack/alertmanager/alertmanager.channels.local.yml.
3. Reiniciar solo Alertmanager:

```bash
docker compose -f docker-compose.observability.yml restart alertmanager
```

4. Ejecutar check_observability y confirmar estado healthy.
5. Revocar credencial anterior.
6. Registrar en bitacora interna fecha, owner y ticket de cambio.

## Respuesta rapida a incidentes

Si hay ruido excesivo:
1. Revisar alertas con result=rate_limited.
2. Ajustar frecuencia de probes o umbral de alertas warning.
3. Mantener critical como canal de guardia.

Si no llegan alertas:
1. Verificar variable ALERTMANAGER_CONFIG_FILE en shell activa.
2. Confirmar que el archivo local existe y es legible.
3. Revisar logs de Alertmanager:

```bash
docker compose -f docker-compose.observability.yml logs alertmanager --tail 200
```

## Buenas practicas

- Nunca versionar archivos locales con secretos.
- No reutilizar el mismo endpoint para warning y critical.
- Definir owner de cada canal y backup owner.
- Probar envio de alerta controlada despues de cada cambio.
