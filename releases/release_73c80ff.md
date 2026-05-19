# Release 73c80ff

Fecha: 2026-05-19

## Resumen

Esta release deja el backend listo para operar con Redis de alta disponibilidad y desacopla la integracion LLM del nombre Ollama para soportar multiples proveedores sin romper compatibilidad previa.

## Cambios principales

- Redis HA en `docker-compose.prod.yml` con 1 master, 2 replicas y 3 sentinels.
- Reconexion y reintento en el storage Redis tras failover para evitar escrituras sobre replicas `READONLY`.
- Configuracion LLM generica con `AI_LLM_PROVIDER`, `AI_LLM_BASE_URL` y `AI_LLM_API_KEY`.
- Soporte de runtime para `ollama` y `openai_compatible` manteniendo alias legado `AI_LLM_OLLAMA_URL`.
- Documentacion operativa actualizada para setup y despliegue.

## Evidencia de validacion

- `pytest backend/tests/test_config_provider.py backend/tests/test_llm_service.py backend/tests/test_redis_backend.py -q` -> `25 passed`.
- `docker compose -f docker-compose.prod.yml config` valido.
- Failover Redis HA probado en vivo con trafico real `auth + consult/audio + consult/{id}` antes y despues de la promocion.

## Impacto operativo

- Produccion debe declarar de forma explicita `AI_LLM_PROVIDER` y `AI_LLM_BASE_URL`.
- Redis en produccion pasa a resolverse por Sentinel usando `REDIS_SENTINEL_MASTER_NAME` y `REDIS_SENTINEL_NODES`.
- El gate final sigue requiriendo `release_readiness`, gate manual y seguimiento post-release 24h.