# Changelog

Todos los cambios importantes de este proyecto se documentan en este archivo.

## v1.0.0 - 2026-05-06

Lanzamiento inicial estable de la plataforma.

Incluye:
1. Backend en FastAPI con endpoints de salud, audio, imagen y consulta.
2. Pipeline IA base (STT, OCR, RAG y TTS) con servicios desacoplados.
3. Firmware ESP32-S3 para captura de audio/camara y reproduccion de respuesta.
4. Scripts de instalacion y operacion para Windows, macOS, Linux y servidor.
5. Stack de produccion con Docker Compose, Nginx y observabilidad (OpenTelemetry).
6. Pruebas iniciales para rutas principales del backend.

Notas:
1. Se publica licencia MIT en ingles en LICENSE.
2. Se agrega traduccion de referencia al espanol en LICENSE.es.md.
