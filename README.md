# Healthcare Device Platform

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![PlatformIO](https://img.shields.io/badge/PlatformIO-ESP32%20Firmware-orange?logo=platformio&logoColor=white)](https://platformio.org/)

Plataforma IoT sanitaria que conecta un dispositivo ESP32 (audio + camara) con un backend de IA para consultas asistidas por voz.

## About (GitHub)

Texto sugerido para el campo "About" del repositorio:

"Plataforma IoT sanitaria con ESP32 + FastAPI para consultas por voz e imagen, con Docker, observabilidad y firmware listo para produccion."

## Topics Recomendados

`healthcare` `iot` `esp32` `fastapi` `python` `docker` `platformio` `medical-ai` `speech-to-text` `text-to-speech` `computer-vision` `telemedicine`

Guia completa del proyecto para personas sin conocimientos tecnicos.

Aqui encontraras todo en un solo sitio:
1. Que es el sistema.
2. Como instalarlo en ordenador o servidor.
3. Como montar el ESP32 y sus componentes.
4. Como instalar el firmware.
5. Como hacer una primera prueba real para confirmar que funciona.

## 0. Ruta super simple (sin experiencia tecnica ni GitHub)

Si no sabes programar, usa esta ruta corta:
1. Descarga el proyecto como ZIP (o pide el ZIP ya preparado al responsable tecnico).
2. Extrae la carpeta en tu PC.
3. En Windows, abre la carpeta y ejecuta [scripts/setup.bat](scripts/setup.bat) con doble clic.
4. Cuando termine, ejecuta [scripts/run_backend.bat](scripts/run_backend.bat) con doble clic.
5. Abre en navegador: `https://localhost/health`.
6. Si ves `{"status":"ok"}`, el sistema backend ya esta funcionando.

No necesitas usar GitHub para estos pasos.

### 0.1 Botones de uso diario en Windows

Para operar el backend sin comandos, usa estos archivos:
1. Iniciar sistema: [scripts/run_backend.bat](scripts/run_backend.bat)
2. Detener sistema: [scripts/stop_backend.bat](scripts/stop_backend.bat)
3. Ver logs en vivo: [scripts/view_logs.bat](scripts/view_logs.bat)
4. Reiniciar sistema: [scripts/restart_backend.bat](scripts/restart_backend.bat)

Uso recomendado:
1. Doble clic en [scripts/run_backend.bat](scripts/run_backend.bat) para iniciar.
2. Espera el mensaje de arranque y comprueba en navegador `https://localhost/health`.
3. Si algo falla, abre [scripts/view_logs.bat](scripts/view_logs.bat) para ver errores en tiempo real.
4. Cuando termines de usar el sistema, ejecuta [scripts/stop_backend.bat](scripts/stop_backend.bat).

Notas importantes:
1. En la ventana de logs, para salir pulsa `Ctrl + C`.
2. Si aparece error por Bash no encontrado, instala Git for Windows y repite.

## 1. Que es este proyecto

Este proyecto conecta un dispositivo fisico (ESP32 + microfono + camara + altavoz) con un servidor inteligente.

El flujo es:
1. La persona habla al dispositivo.
2. El servidor analiza el audio y la imagen.
3. El servidor genera una respuesta.
4. El servidor convierte la respuesta en voz.
5. El dispositivo reproduce esa voz por el altavoz.

## 2. Requisitos

### 2.1 Requisitos de ordenador o servidor

Necesitas:
1. Windows 10/11, macOS, Linux o un servidor Linux.
2. Docker instalado y funcionando.
3. Git instalado (en Windows, incluye Git Bash).
4. Conexion a internet la primera vez.
5. Al menos 10 GB de espacio libre.

### 2.2 Requisitos de hardware del dispositivo

Configuracion recomendada:
1. ESP32-S3 con PSRAM (Freenove ESP32-S3-WROOM o equivalente).
2. Microfono I2S (ejemplo INMP441).
3. Amplificador I2S (ejemplo MAX98357A).
4. Altavoz de 4-8 ohm.
5. Camara OV2640.
6. Servo SG90 (opcional).
7. Fuente de 5V estable.

### 2.3 Especificaciones recomendadas del ordenador o servidor

Arquitectura recomendada para el backend: x86_64 (amd64).

| Perfil de uso | CPU | RAM | Disco SSD | Recomendado para |
|---|---:|---:|---:|---|
| Basico (sin LLM local) | 4 vCPU | 8 GB | 30 GB | Pruebas y demo |
| Recomendado (LLM + TTS) | 8 vCPU | 16 GB | 80 GB | 1 dispositivo continuo |
| Clinica (uso 24/7) | 12-16 vCPU | 32-64 GB | 150+ GB NVMe | Varios dispositivos |

Notas:
1. Si activas LLM local, la RAM es el factor mas importante.
2. La primera instalacion tarda mas porque descarga imagenes y modelos.
3. En equipos justos, usa perfil IA ligero desde setup.

## 3. Instalacion del servidor en ordenador personal

### 3.1 Windows (PC o portatil)

1. Opcion recomendada para no tecnicos: doble clic en [scripts/setup.bat](scripts/setup.bat).
2. Si prefieres terminal, abre PowerShell en la carpeta del proyecto y ejecuta:

```powershell
.\scripts\setup.bat
```

3. Responde al asistente en pantalla.
4. Para iniciar el backend, usa doble clic en [scripts/run_backend.bat](scripts/run_backend.bat).
5. Si prefieres terminal, tambien puedes usar:

```bash
bash scripts/run_backend.sh up
```

### 3.2 macOS y Linux

1. Abre terminal en la carpeta del proyecto.
2. Ejecuta:

```bash
bash scripts/setup.sh
bash scripts/run_backend.sh up
```

3. Responde al asistente en pantalla.

## 4. Instalacion en servidor (VPS o servidor local)

Esta opcion sirve para tener el sistema encendido 24/7.

### 4.1 Proveedores recomendados para nube

Para este proyecto, estos proveedores suelen funcionar muy bien:
1. Hetzner Cloud: excelente precio/rendimiento en Europa.
2. DigitalOcean: muy simple para empezar y buen panel.
3. Linode (Akamai): estable y facil de administrar.
4. AWS Lightsail: buena opcion si ya usas ecosistema AWS.

Recomendacion general:
1. Elige Ubuntu 24.04 LTS x86_64.
2. Elige al menos 8 vCPU, 16 GB RAM y 80 GB SSD si usaras LLM local.

### 4.2 Instalacion del backend en estos servidores (Ubuntu)

Paso 1. Crear servidor
1. Crea una instancia Ubuntu LTS x86_64 en el proveedor.
2. Abre puertos 22, 80 y 443 en firewall/security group.

Paso 2. Entrar por SSH

```bash
ssh root@IP_DEL_SERVIDOR
```

Paso 3. Instalar Docker y Git

```bash
apt-get update && apt-get install -y git curl
curl -fsSL https://get.docker.com | sh
```

Paso 4. Descargar el proyecto

```bash
git clone https://github.com/joseangelalvarez/healthcare-device-platform
cd healthcare-device-platform
```

Paso 5. Configurar con asistente

```bash
bash scripts/setup.sh
```

Durante setup indica tu dominio o IP publica, por ejemplo:
1. https://midominio.com
2. o https://IP_DEL_SERVIDOR

Paso 6. Arrancar backend

```bash
bash scripts/run_backend.sh up
```

Paso 7. Comprobar estado

```bash
curl -k https://localhost/health
```

Paso 8. Mantener operacion continua (recomendado)
1. Activa reinicio automatico del servidor en el proveedor.
2. Haz copia de seguridad periodica del archivo .env y volumenes Docker.
3. Revisa logs con regularidad.

## 5. Que hace el asistente de instalacion

Durante setup se te preguntara:
1. Direccion del servidor.
2. Perfil de rendimiento.
3. Si quieres activar respuestas avanzadas (LLM).
4. Si quieres activar salida por voz (TTS).

No necesitas editar archivos internos a mano para arrancar el backend.

## 6. Montaje detallado del ESP32-S3

La placa recomendada es ESP32-S3. Si usas otra, revisa pines en el firmware.

### 6.1 Conexion del microfono INMP441

Conecta asi:
1. INMP441 VDD -> ESP32-S3 3V3
2. INMP441 GND -> ESP32-S3 GND
3. INMP441 WS  -> ESP32-S3 GPIO41
4. INMP441 SCK -> ESP32-S3 GPIO42
5. INMP441 SD  -> ESP32-S3 GPIO40

### 6.2 Conexion del amplificador MAX98357A y altavoz

Conecta asi:
1. MAX98357A VIN -> 5V
2. MAX98357A GND -> GND
3. MAX98357A BCLK -> ESP32-S3 GPIO38
4. MAX98357A LRC  -> ESP32-S3 GPIO39
5. MAX98357A DIN  -> ESP32-S3 GPIO37
6. Altavoz a salida SPK+ y SPK- del MAX98357A

### 6.3 Conexion de la camara OV2640 (modo externo)

Conecta segun este mapeo del firmware:
1. XCLK -> GPIO15
2. SIOD -> GPIO4
3. SIOC -> GPIO5
4. D7 -> GPIO16
5. D6 -> GPIO17
6. D5 -> GPIO18
7. D4 -> GPIO12
8. D3 -> GPIO10
9. D2 -> GPIO8
10. D1 -> GPIO9
11. D0 -> GPIO11
12. VSYNC -> GPIO6
13. HREF -> GPIO7
14. PCLK -> GPIO13
15. Alimentacion y GND segun modulo de camara

### 6.4 Conexion del servo (opcional)

1. Senal servo -> GPIO13
2. GND servo -> GND comun
3. VCC servo -> fuente 5V externa recomendada

Importante: comparte tierra (GND) entre placa y fuente del servo.
Importante: en la configuracion actual del firmware, GPIO13 tambien se usa para PCLK de la camara. Si vas a usar camara y servo al mismo tiempo, primero hay que cambiar el pin del servo en el firmware.

## 7. Instalacion del firmware en el ESP32

### 7.1 Instalar herramientas

1. Instala Visual Studio Code.
2. Instala extension PlatformIO IDE.
3. Abre la carpeta [esp32_firmware](esp32_firmware).

### 7.2 Configurar datos del usuario

Edita solo [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h):
1. WIFI_SSID
2. WIFI_PASSWORD
3. BACKEND_BASE_URL
4. DEVICE_ID (opcional)

No necesitas tocar otros archivos para una instalacion normal.

### 7.3 Compilar y cargar

1. Conecta el ESP32 por USB.
2. En PlatformIO selecciona entorno por defecto (ESP32-S3).
3. Ejecuta Build.
4. Ejecuta Upload.
5. Abre monitor serie a 115200 para ver logs.

## 8. Guia de primer uso (prueba completa)

Esta prueba confirma que todo el sistema funciona de extremo a extremo.

### Paso A. Verifica backend

En el equipo servidor ejecuta:

```bash
curl -k https://localhost/health
```

Resultado esperado:

```json
{"status":"ok"}
```

### Paso B. Enciende el dispositivo

1. Alimenta el ESP32.
2. Abre monitor serie.
3. Comprueba que aparece un mensaje similar a:
	- "Setup complete. Iniciando ciclo de consulta..."

### Paso C. Haz una consulta de voz

1. Habla claramente cerca del microfono durante unos segundos.
2. Espera la respuesta del sistema.
3. Debes oir audio en el altavoz.

### Paso D. Confirmacion en logs

En el servidor, mira logs:

```bash
bash scripts/run_backend.sh logs
```

Busca mensajes de consulta procesada y respuesta TTS.

Si todo esto ocurre, la primera puesta en marcha esta completada.

## 9. Operacion diaria

Arrancar:

```bash
bash scripts/run_backend.sh up
```

Ver logs:

```bash
bash scripts/run_backend.sh logs
```

Reiniciar:

```bash
bash scripts/run_backend.sh restart
```

Detener:

```bash
bash scripts/run_backend.sh down
```

## 10. Problemas frecuentes

1. Docker no inicia: reinicia Docker.
2. Primera ejecucion lenta: normal, esta descargando componentes y modelos.
3. No hay audio: revisa conexion de MAX98357A y que TTS este activado en setup.
4. No conecta al backend: revisa BACKEND_BASE_URL en [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h).

## 11. Nota de seguridad sanitaria

Este sistema ayuda, pero no reemplaza la evaluacion medica profesional.
Ante una emergencia real, contacta a los servicios de emergencia de inmediato.

## 12. Contribuir (sin experiencia tecnica)

Si quieres ayudar al proyecto, puedes contribuir de forma muy simple:
1. Abre un "Issue" en GitHub y describe el problema o mejora en palabras simples.
2. Incluye que estabas intentando hacer, que paso y que esperabas que pasara.
3. Si puedes, adjunta una captura de pantalla o una foto del montaje.
4. Si hubo error, copia el mensaje completo tal como aparecio.

Plantilla rapida para reportar:
1. "Queria hacer: ..."
2. "Pasos que hice: ..."
3. "Resultado obtenido: ..."
4. "Resultado esperado: ..."

Tambien puedes contribuir mejorando documentacion:
1. Corrigiendo textos confusos.
2. Proponiendo guias mas claras para instalacion.
3. Sugiriendo checklists para puesta en marcha.

## 13. Soporte

Si necesitas ayuda para instalar o usar el sistema:
1. Ve a la pestana "Issues" del repositorio y crea un nuevo reporte.
2. Usa el titulo: "[Soporte] descripcion corta del problema".
3. Añade tu entorno: sistema operativo, tipo de ESP32 y version aproximada del proyecto.

## 14. Pruebas del sistema (verificacion tecnica)

Esta seccion es para el responsable tecnico o desarrollador que quiere verificar que el codigo funciona correctamente antes de un despliegue.

### 14.1 Pruebas del backend (Python)

Requiere tener el entorno virtual activado. En Windows, desde la raiz del proyecto:

```powershell
d:\Ameba\.venv\Scripts\python.exe -m pytest backend/tests -ra
```

En macOS/Linux:

```bash
.venv/bin/python -m pytest backend/tests -ra
```

Resultado esperado:

```
31 passed in 0.23s
```

Si algun test falla, el nombre del test fallido aparece marcado con `FAILED`.

### 14.2 Pruebas del firmware ESP32 (sin hardware)

En Windows, doble clic en [scripts/test_firmware.bat](scripts/test_firmware.bat), o desde terminal:

```bat
scripts\test_firmware.bat
```

El script localiza automaticamente PlatformIO en:

```
%USERPROFILE%\.platformio\penv\Scripts\pio.exe
```

Resultado esperado:

```
test_base64_roundtrip           [PASSED]
test_audio_payload_json         [PASSED]
test_image_payload_json         [PASSED]
test_audio_duration_calculation [PASSED]
test_jwt_refresh_threshold      [PASSED]
================== 5 test cases: 5 succeeded
```

Si obtienes error de permisos, ejecuta primero [scripts/setup.bat](scripts/setup.bat) y vuelve a intentarlo.

Tiempo de respuesta:
1. Se atiende por orden de llegada.
2. Los reportes con pasos claros se resuelven mas rapido.

Para emergencias medicas reales:
1. No uses este repositorio como canal de urgencia.
2. Contacta inmediatamente a los servicios de emergencia de tu pais.

## 14. Apartado especial: pruebas para usuario no experto + resultados reales

Este apartado explica, paso a paso, como comprobar el sistema sin conocimientos tecnicos.

### 14.1 Antes de empezar

Necesitas:
1. Estar en la carpeta del proyecto `healthcare-device-platform`.
2. Tener Python y dependencias del backend instaladas.
3. (Opcional para firmware) Tener PlatformIO CLI instalado.
4. (Opcional para integracion completa) Tener archivo `.env` configurado.

### 14.2 Prueba automatica de backend (recomendada)

En Windows PowerShell (desde la carpeta del proyecto):

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests -ra
```

Que valida esta prueba:
1. Estado de salud del backend (`/health`, `/metrics`).
2. Seguridad JWT (rutas protegidas aceptan/rechazan correctamente).
3. Validaciones de audio e imagen (campos obligatorios, formatos invalidos, calculos de duracion y dimensiones).
4. Flujo de consulta asistida (`/consult/audio`, `/consult/image`, recuperacion por ID y casos de error).

### 14.3 Prueba de firmware sin hardware (unit test nativo)

Importante: PlatformIO no es dependencia de este repositorio. Es una herramienta externa (extension de VS Code PlatformIO IDE) para compilar/cargar firmware y ejecutar tests del firmware.

Opciones para ejecutar la prueba:
1. Desde VS Code con PlatformIO IDE (recomendado para usuario no tecnico), usando el entorno `native`.
2. Desde terminal, solo si tienes PlatformIO CLI instalado globalmente en tu equipo.

Comando por terminal (opcional):

```bash
pio test -e native -d esp32_firmware
```

Que valida esta prueba:
1. Base64 encode/decode.
2. Construccion JSON de payload de audio.
3. Construccion JSON de payload de imagen.
4. Formula de duracion de audio.
5. Logica de refresco de JWT.

### 14.4 Prueba de interconexion backend-dispositivo (sin ESP32 fisico)

Comando:

```bash
bash scripts/test_integration.sh
```

Este script hace:
1. Levanta backend (si no esta levantado).
2. Espera `GET /health` en estado OK.
3. Ejecuta `scripts/simulate_device.py` (simula audio e imagen).
4. Verifica campos clave de respuesta y cierra servicios.

### 14.5 Resultados obtenidos en esta verificacion (2026-05-06)

Resultado 1. Backend automatizado:
1. Estado: APROBADO.
2. Ejecucion: `d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests -ra`.
3. Salida: `31 passed in 0.24s`.

Resultado 2. Firmware unit test nativo:
1. Estado: EJECUTADO CON ERROR (entorno local incompleto).
2. Ejecucion real: `C:/Users/angel/.platformio/penv/Scripts/platformio.exe test -e native -d esp32_firmware`.
3. Error principal: `gcc` y `g++` no disponibles en Windows (`no se reconoce como comando`).
4. Nota: PlatformIO si esta instalado; falta toolchain nativa de C/C++ para completar el test `native`.

Resultado 3. Integracion completa con simulador:
1. Estado: NO EJECUTADO COMPLETO.
2. Motivo: falta archivo `.env` para arrancar el stack con `scripts/test_integration.sh`.
3. Mensaje observado: `.env file not found ... Copy .env.example .env`.

### 14.6 Que hacer para completar lo pendiente

1. Instalar toolchain C/C++ en Windows (paso a paso para no tecnicos):
2. Abre navegador y entra a: https://visualstudio.microsoft.com/visual-cpp-build-tools/
3. Descarga e instala **Build Tools for Visual Studio**.
4. En el instalador marca solo esta opcion: **Desktop development with C++**.
5. Pulsa **Install** y espera a que termine (puede tardar varios minutos).
6. Reinicia Windows (importante para actualizar PATH).
7. Abre una nueva terminal PowerShell y verifica:

```powershell
where gcc
where g++
```

8. Si alguno no aparece, usa el compilador oficial de Microsoft (MSVC) desde "x64 Native Tools Command Prompt" o instala MinGW/MSYS2 segun preferencia tecnica.
9. Repite test de firmware con:

```powershell
& "C:/Users/angel/.platformio/penv/Scripts/platformio.exe" test -e native -d esp32_firmware
```

10. Alternativa grafica (sin comandos): ejecutar el test desde PlatformIO IDE en VS Code, entorno `native`.
11. Crear y completar `.env` (puedes partir de `.env.example`) para habilitar `bash scripts/test_integration.sh`.
12. Repetir pruebas y guardar la salida en el historial de CI o en un reporte interno.

## 15. Checklist post-despliegue (5 minutos)

Usa esta lista para confirmar que el sistema esta listo para uso diario.

### 15.1 Inicio rapido

Marca cada punto cuando termine correctamente:
1. [ ] Ejecutaste [scripts/run_backend.bat](scripts/run_backend.bat).
2. [ ] No aparecio error critico en la ventana.
3. [ ] Abriste en navegador `https://localhost/health`.
4. [ ] Viste respuesta `{"status":"ok"}`.

Si falla aqui:
1. Abre [scripts/view_logs.bat](scripts/view_logs.bat).
2. Revisa si falta `.env` o si Docker no esta iniciado.

### 15.2 Validacion backend

1. [ ] `https://localhost/health` responde OK.
2. [ ] `https://localhost/metrics` abre sin error.
3. [ ] El backend se mantiene estable por al menos 60 segundos (sin reinicios continuos en logs).

### 15.3 Validacion de flujo dispositivo-backend (sin ESP32)

En terminal (opcional pero recomendado):

```bash
bash scripts/test_integration.sh
```

Marca:
1. [ ] El script termina sin errores.
2. [ ] Se valida campo `status=processed` para audio.
3. [ ] Se valida `record_id` en respuestas.
4. [ ] Se valida informacion de imagen (`size_bytes`, `dimensions`).

Si falla por `.env`:
1. [ ] Ejecutaste [scripts/setup.bat](scripts/setup.bat) para generarlo/configurarlo.
2. [ ] Repetiste `bash scripts/test_integration.sh`.

### 15.4 Validacion de firmware (sin hardware)

Desde PlatformIO IDE en VS Code:
1. [ ] Ejecutaste test en entorno `native`.
2. [ ] Pasaron pruebas de Base64, JSON de payloads y calculo de duracion.

Alternativa por terminal (si tienes CLI global):

```bash
pio test -e native -d esp32_firmware
```

### 15.5 Cierre seguro

1. [ ] Guardaste evidencia basica (captura o copia de salida de pruebas).
2. [ ] Si terminas la sesion, ejecutaste [scripts/stop_backend.bat](scripts/stop_backend.bat).
3. [ ] Si necesitabas aplicar cambios, usaste [scripts/restart_backend.bat](scripts/restart_backend.bat).

### 15.6 Criterio final de aprobado

Considera despliegue APROBADO cuando:
1. [ ] Salud del backend OK (`/health`).
2. [ ] Integracion simulada completada sin errores.
3. [ ] Test de firmware `native` ejecutado correctamente (o planificado y registrado si aun no aplica).

### 15.7 Hoja de verificacion completada (2026-05-06)

Registro real de esta sesion:

| Bloque | Estado | Evidencia | Accion siguiente |
|---|---|---|---|
| Backend (`pytest`) | APROBADO | `31 passed in 0.24s` | Ninguna |
| Firmware (`pio test -e native`) | FALLA DE ENTORNO | Toolchain instalado, pero compilacion falla con `Permission denied` al leer fuentes | Reabrir terminal, ejecutar como admin o revisar antivirus/control de carpetas |
| Integracion (`bash scripts/test_integration.sh`) | BLOQUEADO | Error: falta `.env` | Ejecutar `scripts/setup.bat` y repetir |

Decision de despliegue actual:
1. Backend listo para pruebas funcionales.
2. Firmware pendiente de resolver permisos locales para cerrar validacion `native`.
3. Integracion simulada pendiente de configurar `.env`.

## 16. Version super simple (modo semaforo)

Si no tienes experiencia tecnica, revisa solo esto:

### 16.1 Verde (todo bien)

Estas en VERDE si se cumplen los 3 puntos:
1. [ ] `https://localhost/health` responde `{"status":"ok"}`.
2. [ ] El comando de firmware termina sin error:

```powershell
& "C:/Users/angel/.platformio/penv/Scripts/platformio.exe" test -e native -d esp32_firmware
```

3. [ ] `bash scripts/test_integration.sh` termina en PASS.

### 16.2 Amarillo (falta configurar algo)

Estas en AMARILLO si el backend funciona pero falta uno de estos puntos:
1. Firmware falla por entorno (toolchain o permisos).
2. Integracion falla por `.env` faltante o incompleto.

Accion minima:
1. Ejecuta [scripts/setup.bat](scripts/setup.bat).
2. Repite pruebas de firmware e integracion.

### 16.3 Rojo (detener y corregir)

Estas en ROJO si `/health` no responde o Docker no inicia.

Accion minima:
1. Ejecuta [scripts/view_logs.bat](scripts/view_logs.bat).
2. Corrige el error principal mostrado.
3. Reinicia con [scripts/restart_backend.bat](scripts/restart_backend.bat).

### 16.4 Estado real de esta maquina (2026-05-06)

1. Backend: VERDE.
2. Toolchain C/C++: INSTALADO (LLVM-MinGW por winget).
3. Firmware native: AMARILLO (error de permisos de lectura durante compilacion).
4. Integracion simulada: AMARILLO (pendiente `.env`).
