# AMEFA - Guia de Usuario para Principiantes

Esta guia explica AMEFA de forma sencilla para personas que no son tecnicas.
Si algo suena complicado, piensa en AMEFA como un sistema con 3 partes:

- un servidor central que piensa y responde
- un firmware para la placa ESP32 que captura audio, imagen y reproduce respuestas
- un cliente web/PWA Android para usar el sistema desde un telefono

Si quieres la version tecnica completa, consulta [README.es.md](README.es.md).

Si necesitas seguir una guia simple para despliegue y produccion, consulta [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

Para detalles avanzados de instalacion (variables de entorno, CI/CD), consulta [SETUP.md](SETUP.md).

## 1. Que hace AMEFA

AMEFA ayuda a recoger informacion por voz o imagen, enviarla al backend y devolver una respuesta.
El flujo basico es este:

1. El dispositivo captura audio o imagen.
2. El backend procesa la informacion.
3. El sistema genera una respuesta de texto o audio.
4. Si usas la placa ESP32, el altavoz puede reproducir la respuesta.
5. Si usas el cliente web Android, puedes ver el resultado en pantalla y oirlo.

## 2. Lo que necesitas antes de empezar

### Para usar el backend

- Windows, Linux o macOS
- Docker Desktop si quieres la instalacion mas facil
- Python 3.9+ si prefieres ejecutar el backend sin Docker
- Git para descargar el proyecto

### Para usar el firmware ESP32

- Una placa ESP32 compatible
- Cable USB de datos
- Visual Studio Code con PlatformIO, o PlatformIO CLI
- La red Wi-Fi donde se conectara el dispositivo

### Para usar el cliente web Android

- Un telefono Android con navegador moderno
- Node.js 22+ si quieres ejecutar o compilar el cliente localmente
- Acceso desde el telefono a la URL del backend en la misma red

## 3. Instalacion del backend

La forma mas facil para principiantes es usar Docker.

### Opcion recomendada: Docker

1. Instala Docker Desktop.
2. Abre una terminal en la carpeta del proyecto.
3. Ejecuta el script de preparacion:

```powershell
scripts\setup.bat
```

4. Inicia el backend:

```powershell
start.bat
```

5. Abre el navegador y comprueba que el sistema responde:

```text
https://localhost/health
```

Si todo esta bien, veras una respuesta parecida a:

```json
{"status":"ok"}
```

### Opcion avanzada: ejecutar sin Docker

Esta opcion es util si quieres modificar el backend con mas libertad.

1. Crea el entorno virtual de Python.
2. Instala las dependencias del backend.
3. Arranca FastAPI con Uvicorn.

Ejemplo en Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Opcional (~500MB): solo si quieres OCR avanzado con IA (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA funciona sin el paquete opcional usando Tesseract OCR (incluido). Solo instala `requirements-optional.txt` si necesitas reconocimiento de texto con IA mas avanzado.

### Que hace cada paso

- `setup.bat` prepara archivos de configuracion basicos.
- `start.bat` levanta los contenedores.
- `/health` sirve para comprobar que el backend esta vivo.

## 4. Configuracion basica del backend

Antes de usar AMEFA, revisa el archivo `.env`.

Los valores mas importantes son:

- `JWT_SECRET`: protege la autenticacion.
- `JWT_EXPIRES_SECONDS`: tiempo de vida del acceso.
- `CORS_ALLOWED_ORIGINS`: permite que tu app o navegador hablen con el backend.
- `RATE_LIMIT_PER_MINUTE`: limite de peticiones.
- `STORAGE_PERSIST`: decide si los datos se guardan solo en memoria o tambien en disco.

Si no sabes que poner, usa los valores del archivo de ejemplo y luego cambia solo la IP o dominio de tu equipo.

## 5. Instalacion y carga del firmware ESP32

El firmware es el programa que vive dentro de la placa ESP32.
Hace tres cosas principales:

- conecta la placa a Wi-Fi
- captura audio o imagen
- envia la informacion al backend y reproduce la respuesta

### Paso 1: abrir la carpeta correcta

Abre la carpeta `esp32_firmware/` en Visual Studio Code o en tu terminal.

### Paso 2: configurar tu red y backend

Edita [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) y completa estos datos:

- nombre de tu red Wi-Fi
- contrasena de Wi-Fi
- direccion del backend
- credenciales del dispositivo, si aplica

### Paso 3: compilar el firmware

Si usas PlatformIO CLI, puedes compilar con:

```bash
pio run -e esp32s3
```

Si tu placa es una variante legacy, el proyecto tambien contempla el entorno `esp32cam`.

### Paso 4: subir el firmware a la placa

Cuando la compilacion termine, sube el firmware por USB:

```bash
pio run -e esp32s3 -t upload
```

### Paso 5: comprobar que funciona

Cuando la placa arranca correctamente, normalmente hace esto:

- se conecta al Wi-Fi
- pide un token al backend
- graba un fragmento de audio
- envia la peticion al backend
- reproduce la respuesta si todo sale bien

### Que debes esperar si todo salio bien

- el LED de estado deja de parpadear de forma de error
- la consola muestra mensajes de conexion correcta
- el backend recibe consultas desde la placa

## 6. Uso del cliente web Android

El cliente movil principal ahora es `android_app`, una web/PWA servida con Node.js.

### Paso 1: generar el paquete del cliente

En Windows, la forma mas facil es:

```text
scripts\build_android_app.bat
```

En Linux o macOS usa:

```bash
bash scripts/build_android_app.sh
```

### Paso 2: localizar el paquete generado

El build deja el cliente en:

```text
releases/android/android_app-dist/
releases/android/AMEFA-android_app-dist.zip
```

### Paso 3: arrancar el servidor del cliente

Desde la carpeta generada:

```text
cd releases\android\android_app-dist
set BACKEND_BASE_URL=https://tu-backend
node server.cjs
```

En Linux o macOS:

```bash
cd releases/android/android_app-dist
BACKEND_BASE_URL=https://tu-backend node server.cjs
```

### Paso 4: abrirlo en el telefono

1. Conecta el telefono a la misma red que la maquina donde corre el cliente.
2. Abre `http://IP-DE-TU-PC:3000` en el navegador del telefono.
3. Si el navegador lo ofrece, instalalo como app web/PWA.
4. Verifica que el cliente responde a traves del backend.

### Paso 5: configurar la direccion del backend

Antes de arrancar el servidor del cliente:

1. Define `BACKEND_BASE_URL` con la IP o dominio del backend.
2. Comprueba que el backend responde en `/health` desde esa red.
3. Arranca `node server.cjs`.
4. Abre el cliente desde el navegador del telefono.

### Opcional: generar APK nativo Android

Si prefieres instalar un APK en lugar de usar navegador/PWA:

```text
scripts\build_android_native.bat
```

El APK debug resultante queda en:

```text
releases/android/AMEFA-android_app-debug.apk
```

## 7. Como usar AMEFA en el dia a dia

### Si usas el backend en un navegador

1. Arranca el backend.
2. Comprueba `/health`.
3. Usa la app o la placa para enviar audio o imagen.

### Si usas la placa ESP32

1. Enciende la placa.
2. Espera a que conecte a Wi-Fi.
3. Habla cerca del microfono o activa la captura.
4. Espera la respuesta en audio o por LED, segun la configuracion.

### Si usas Android/web movil

1. Abre el cliente `android_app` en el navegador o webview.
2. Revisa que `BACKEND_BASE_URL` este configurado.
3. Pulsa la funcion de imagen o chat.
4. Lee la respuesta o escuchala.

## 8. Problemas comunes y solucion sencilla

### El backend no abre

- Revisa que Docker este iniciado.
- Revisa que `start.bat` se ejecuto sin errores.
- Prueba `https://localhost/health`.

### La placa ESP32 no conecta al Wi-Fi

- Revisa SSID y contrasena en `user_config.h`.
- Comprueba que la red sea de 2.4 GHz si tu placa lo necesita.
- Acerca la placa al router para descartar mala senal.

### El cliente no abre o no carga

- Confirma que `releases/android/android_app-dist` se genero correctamente.
- Comprueba que `node server.cjs` sigue activo en la maquina que sirve el cliente.
- Verifica que abriste la URL correcta en el telefono.
- Revisa que el backend sea accesible desde esa red.

### El cliente web Android abre pero no conecta

- Verifica la IP del backend.
- Asegurate de que el telefono y el backend esten en la misma red.
- Comprueba que el backend responda en `/health`.

### La placa enciende pero no responde bien

- Revisa el cableado de microfono, camara y altavoz.
- Comprueba que el firmware correcto se subio a la placa correcta.
- Mira los logs del monitor serial.

## 9. Documentos tecnicos incluidos

Si quieres entender el sistema con mas detalle, consulta estos documentos:

- [README.es.md](README.es.md) - documentacion tecnica principal en español
- [SETUP.md](SETUP.md) - guia de instalacion y configuracion paso a paso
- [BACKEND_GUIDE.md](BACKEND_GUIDE.md) - guia tecnica del backend
- [android_app/README.md](android_app/README.md) - guia tecnica del cliente principal
- [docs/arquitectura.md](docs/arquitectura.md) - arquitectura del sistema actual

## 10. Ruta recomendada para principiantes

Si nunca has usado el proyecto, sigue este orden:

1. Lee esta guia completa.
2. Instala y enciende el backend.
3. Comprueba que `/health` responde.
4. Compila y sube el firmware si vas a usar ESP32.
5. Genera y arranca el cliente web `android_app` si vas a usar Android.
6. Revisa los documentos tecnicos solo si necesitas detalles avanzados.

### Ruta GO/NO-GO en un comando (operador)

Si ya tienes el stack levantado y quieres validar estado tecnico y estado formal de release:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\go_no_go_route.ps1 -BackendUrl https://localhost
```

Interpretacion rapida:

- Si termina en `Resultado final: GO`, puedes continuar con gate manual de release.
- Si termina en `NO-GO formal (tecnico OK, politica/release pendiente)`, el sistema funciona pero falta cerrar politica de release (por ejemplo `git status` limpio).
- Si termina en `NO-GO`, hay fallos tecnicos reales que debes corregir antes de desplegar.

## 11. Resumen rapido

- El backend es el cerebro.
- El firmware ESP32 captura y reproduce.
- El cliente web Android te permite usar el sistema desde el telefono.
- Si algo falla, primero revisa backend, luego Wi-Fi, luego la aplicacion.

Si quieres, puedo convertir esta guia en una version mas visual, con capturas, un indice numerado y una seccion de "primer arranque" aun mas guiada.