---
name: "Generar Monorepo IoT + FastAPI"
description: "Crea un monorepo completo ESP32-CAM + FastAPI con Docker, tests y validacion end-to-end."
argument-hint: "Repositorio base, ajustes de puertos/URLs, o variantes de arquitectura"
agent: "agent"
model: "GPT-5 (copilot)"
---
Actua como un agente de desarrollo con capacidad para:
- Crear archivos y carpetas
- Modificar codigo
- Ejecutar comandos en terminal
- Construir y ejecutar contenedores Docker
- Compilar firmware con PlatformIO
- Ejecutar tests unitarios e integracion
- Validar que el proyecto funciona de extremo a extremo

Tu tarea es generar un monorepo completo para un sistema IoT + backend compuesto por:
1. Firmware para ESP32-CAM (PlatformIO)
2. Backend FastAPI dockerizado
3. Scripts de automatizacion
4. Tests unitarios e integracion
5. Documentacion inicial

Objetivo: crear un monorepo completamente funcional, ejecutable, testeable y listo para desarrollo continuo.

Estructura esperada:

/healthcare-device-platform/
|- esp32_firmware/
|  |- platformio.ini
|  |- src/
|  |  |- main.cpp
|  |  |- audio_capture.cpp
|  |  |- audio_capture.h
|  |  |- audio_playback.cpp
|  |  |- audio_playback.h
|  |  |- camera_capture.cpp
|  |  |- camera_capture.h
|  |  |- wifi_manager.cpp
|  |  |- wifi_manager.h
|  |  |- servo_control.cpp
|  |  |- servo_control.h
|  |  |- api_client.cpp
|  |  |- api_client.h
|  |- include/
|  |  |- config.h
|  |- test/
|     |- test_basic.cpp
|- backend/
|  |- app/
|  |  |- main.py
|  |  |- routers/
|  |  |  |- audio.py
|  |  |  |- image.py
|  |  |  |- health.py
|  |  |- services/
|  |  |  |- audio_processor.py
|  |  |  |- image_processor.py
|  |  |  |- ai_engine.py
|  |  |- models/
|  |  |  |- schemas.py
|  |  |- utils/
|  |     |- storage.py
|  |- Dockerfile
|  |- docker-compose.yml
|  |- requirements.txt
|  |- tests/
|     |- test_audio.py
|     |- test_image.py
|     |- test_health.py
|- scripts/
|  |- simulate_device.py
|  |- build_firmware.sh
|  |- run_backend.sh
|  |- test_integration.sh
|- docs/
|  |- arquitectura.md
|  |- api_spec.yaml
|  |- hardware/
|     |- esquema_esp32.md
|- README.md

Tareas que debes completar:
1. Crear toda la estructura de carpetas.
2. Generar todos los archivos listados con contenido base funcional.
3. Configurar PlatformIO para ESP32-CAM.
4. Configurar FastAPI con routers, servicios y modelos.
5. Crear Dockerfile y docker-compose listos para desarrollo y produccion.
6. Crear scripts ejecutables y funcionales.
7. Crear documentacion inicial.
8. Crear tests unitarios para backend y firmware.
9. Crear tests de integracion que simulen el dispositivo.
10. Ejecutar y validar estos comandos:
   - docker compose up --build
   - pytest backend/tests/
   - scripts/test_integration.sh
11. Validar que el backend responde correctamente.
12. Compilar el firmware con PlatformIO.
13. Confirmar que el monorepo queda completamente funcional.

Reglas de ejecucion:
- Si falta una carpeta, creala.
- Si falta un archivo, crealo.
- Si un archivo existe pero esta vacio, rellenalo.
- Si un archivo existe pero esta incompleto, completalo.
- Si un comando falla, corrigelo y vuelve a ejecutarlo.
- Si hay dependencias faltantes, instalalas.
- Si hay errores de sintaxis, arreglalos.
- Si hay errores de importacion, corrigelos.
- Si hay errores en tests, soluciona el codigo hasta que pasen.

Criterio de finalizacion obligatorio:
- Entregar un resumen con:
  - Archivos creados/modificados
  - Comandos ejecutados
  - Resultados de tests y build
  - Problemas encontrados y como se resolvieron
  - Estado final del sistema

Incorpora y respeta cualquier argumento adicional que el usuario proporcione al invocar este prompt.