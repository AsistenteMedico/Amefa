# AMEFA Repository Guide

Este README principal funciona como menu del repositorio.
La documentacion de uso para usuarios finales esta separada por idioma.

## Empieza Segun Tu Rol

- Usuario final (sin perfil tecnico): usa la guia de usuario de tu idioma.
- Operador de despliegue (staging/produccion): comienza por [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) y luego [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).
- Mantenedor tecnico (backend, observabilidad, tests): usa el README tecnico del idioma y complementa con [SETUP.md](SETUP.md) y [TESTING.md](TESTING.md).

## Idiomas Disponibles (Usuario + Tecnico)

| Idioma | Guia de usuario | README tecnico |
|--------|------------------|----------------|
| Espanol | [GUIA_USUARIO_ES.md](GUIA_USUARIO_ES.md) | [README.es.md](README.es.md) |
| English | [GUIA_USUARIO_EN.md](GUIA_USUARIO_EN.md) | [README.en.md](README.en.md) |
| Francais | [GUIA_USUARIO_FR.md](GUIA_USUARIO_FR.md) | [README.fr.md](README.fr.md) |
| Deutsch | [GUIA_USUARIO_DE.md](GUIA_USUARIO_DE.md) | [README.de.md](README.de.md) |
| Italiano | [GUIA_USUARIO_IT.md](GUIA_USUARIO_IT.md) | [README.it.md](README.it.md) |
| Portugues | [GUIA_USUARIO_PT.md](GUIA_USUARIO_PT.md) | [README.pt.md](README.pt.md) |
| 中文 (简体) | [GUIA_USUARIO_ZH-CN.md](GUIA_USUARIO_ZH-CN.md) | [README.zh-CN.md](README.zh-CN.md) |
| हिन्दी | [GUIA_USUARIO_HI.md](GUIA_USUARIO_HI.md) | [README.hi.md](README.hi.md) |
| العربية | [GUIA_USUARIO_AR.md](GUIA_USUARIO_AR.md) | [README.ar.md](README.ar.md) |

## Contenido Del Repositorio

- backend/: API FastAPI, servicios de IA, validaciones y tests.
- android_app/: cliente principal web/PWA con empaquetado movil previsto y proxy backend-first.
- esp32_firmware/: firmware para dispositivo ESP32.
- scripts/: automatizacion de instalacion, arranque y validaciones.
- docs/: especificaciones API, arquitectura y observabilidad.
- docker-compose.prod.yml: stack principal del backend.
- docker-compose.observability.yml: stack de monitoreo.

## Documentos Tecnicos Clave

- Guias de usuario y README tecnicos por idioma: ver tabla en "Idiomas Disponibles (Usuario + Tecnico)".
- [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md): ruta simple para seguir las fases de produccion.
- [SETUP.md](SETUP.md): instalacion tecnica detallada.
- [TESTING.md](TESTING.md): suites de prueba y criterios de salida.
- [BACKEND_GUIDE.md](BACKEND_GUIDE.md): configuracion avanzada backend.
- [docs/arquitectura.md](docs/arquitectura.md): arquitectura del sistema.
- [docs/observability/promql_tuning_playbook.md](docs/observability/promql_tuning_playbook.md): ajuste de rendimiento y alertas.

## Licencia

- [LICENSE](LICENSE)
- [LICENSE.es.md](LICENSE.es.md)

