---
name: "Hardening de Produccion"
description: "Endurece el monorepo con seguridad, observabilidad, CI/CD e infraestructura sin cambiar la logica de negocio."
argument-hint: "Entorno destino, restricciones de cloud, dominio y certificados"
agent: "agent"
model: "GPT-5 (copilot)"
---
ACTIVA MODO: "Agente DevOps Senior con Ejecucion".

OBJETIVO:
Aplicar hardening de produccion al monorepo existente, anadiendo seguridad, observabilidad, CI/CD y buenas practicas de despliegue. No modificar la logica del firmware ni del backend, solo reforzar la infraestructura.

TAREAS OBLIGATORIAS:
1. Crear archivos y configuraciones para:
   - Seguridad: CORS, rate limiting, JWT, HTTPS (reverse proxy), validacion estricta de payloads.
   - Observabilidad: logs estructurados, Prometheus metrics, healthchecks, tracing OpenTelemetry.
   - CI/CD: pipelines para build, test, lint, deploy.
   - Infraestructura: reverse proxy Nginx, certificados, variables de entorno, rotacion de claves.
   - Docker: imagenes minimas, multistage builds, non-root user, read-only FS cuando sea posible.

2. Crear o modificar:
   - backend/security/
   - backend/logging/
   - backend/observability/
   - docker-compose.prod.yml
   - nginx.conf
   - .github/workflows/prod_pipeline.yml
   - .env.example (sin secretos reales)

3. Validar:
   - El backend levanta en modo produccion detras de Nginx.
   - Las metricas estan disponibles en /metrics.
   - Los logs se generan en JSON.
   - El pipeline CI/CD ejecuta tests y build sin errores.

REGLAS:
- No romper endpoints existentes.
- No cambiar puertos definidos.
- No introducir dependencias innecesarias.
- No dejar archivos vacios.
- Si algo falla, corregir y reintentar.

ENTREGABLE:
Un monorepo endurecido, con seguridad, observabilidad y CI/CD listos para produccion.

Incorpora y respeta cualquier argumento adicional entregado por el usuario al invocar este prompt.
