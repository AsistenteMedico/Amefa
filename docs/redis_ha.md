# Redis HA con Sentinel

Fase 4.1 introduce alta disponibilidad para el storage Redis del backend usando un primario, dos replicas y tres nodos Sentinel.

## Topologia

- `redis-master`: primario que recibe escrituras.
- `redis-replica-1` y `redis-replica-2`: replicas para failover.
- `redis-sentinel-1`, `redis-sentinel-2`, `redis-sentinel-3`: quorum `2/3` para detectar caida del primario y promover una replica.
- `backend`: sigue usando `STORAGE_BACKEND=redis`, pero ahora descubre el primario via Sentinel.

## Variables de entorno

El backend Redis de storage mantiene compatibilidad con `REDIS_URL` para modo directo, y cambia automaticamente a Sentinel cuando existen estas variables:

```env
REDIS_URL=redis://redis-master:6379/0
REDIS_SENTINEL_MASTER_NAME=ameba-redis
REDIS_SENTINEL_NODES=redis-sentinel-1:26379,redis-sentinel-2:26379,redis-sentinel-3:26379
REDIS_SENTINEL_DB=0
STORAGE_REDIS_TTL_SECONDS=86400
```

Variables opcionales:

```env
REDIS_PASSWORD=...
REDIS_USERNAME=...
REDIS_SENTINEL_PASSWORD=...
REDIS_SENTINEL_USERNAME=...
REDIS_SOCKET_CONNECT_TIMEOUT_SECONDS=5
REDIS_SOCKET_TIMEOUT_SECONDS=5
```

Para despliegue publico, `REDIS_PASSWORD` y `REDIS_SENTINEL_PASSWORD` deben tratarse como obligatorios. Si se dejan vacios, la topologia sigue siendo valida para desarrollo local o redes privadas, pero no debe exponerse fuera del host.

## Despliegue rapido

1. Levanta la topologia Redis HA:

```bash
bash scripts/redis_cluster_setup.sh
```

Si quieres autenticar Redis/Sentinel en `docker-compose.prod.yml`, exporta los secretos antes de levantar el stack:

```bash
export REDIS_PASSWORD='cambia-esto'
export REDIS_SENTINEL_PASSWORD='cambia-esto-tambien'
```

2. Arranca el backend y el frontal de produccion:

```bash
docker compose -f docker-compose.prod.yml up -d backend nginx otel-collector
```

3. Verifica que el backend responde:

```bash
curl http://localhost/health
```

## Verificacion de Sentinel

Consultar el primario actual:

```bash
docker compose -f docker-compose.prod.yml exec redis-sentinel-1 \
  sh -lc 'if [ -n "$REDIS_SENTINEL_PASSWORD" ]; then redis-cli -p 26379 -a "$REDIS_SENTINEL_PASSWORD" SENTINEL get-master-addr-by-name "${REDIS_SENTINEL_MASTER_NAME:-ameba-redis}"; else redis-cli -p 26379 SENTINEL get-master-addr-by-name "${REDIS_SENTINEL_MASTER_NAME:-ameba-redis}"; fi'
```

Listar replicas conocidas:

```bash
docker compose -f docker-compose.prod.yml exec redis-sentinel-1 \
  sh -lc 'if [ -n "$REDIS_SENTINEL_PASSWORD" ]; then redis-cli -p 26379 -a "$REDIS_SENTINEL_PASSWORD" SENTINEL replicas "${REDIS_SENTINEL_MASTER_NAME:-ameba-redis}"; else redis-cli -p 26379 SENTINEL replicas "${REDIS_SENTINEL_MASTER_NAME:-ameba-redis}"; fi'
```

## Prueba manual de failover

1. Deten el primario actual:

```bash
docker compose -f docker-compose.prod.yml stop redis-master
```

2. Espera a que Sentinel promueva una replica y vuelve a consultar el primario actual.

3. Revisa logs de backend para confirmar que el storage sigue operativo.

4. Reincorpora el nodo detenido:

```bash
docker compose -f docker-compose.prod.yml up -d redis-master
```

## Limitaciones actuales

- La alta disponibilidad de Sentinel queda aplicada al `RedisStorageBackend`.
- Cualquier consumidor Redis que siga usando solo `REDIS_URL` directo, como caches opt-in no migradas, no obtiene failover automatico hasta adoptar Sentinel tambien.
- Esta topologia es adecuada para Docker Compose y entornos pequeños/medios; para sharding real habria que pasar a Redis Cluster o a un servicio gestionado.
- La autenticacion opcional en Compose usa password compartida por topologia para mantener el bootstrap simple. Si necesitas ACLs avanzadas o rotacion delegada, usa un servicio Redis gestionado o una capa de secretos externa.