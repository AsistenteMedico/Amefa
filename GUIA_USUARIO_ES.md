# AMEFA - Guia de Usuario para Principiantes

Esta guia explica AMEFA de forma sencilla para personas que no son tecnicas.
Si algo suena complicado, piensa en AMEFA como un sistema con 3 partes:

- un servidor central que piensa y responde
- un firmware para la placa ESP32 que captura audio, imagen y reproduce respuestas
- una aplicacion Android para usar el sistema desde un telefono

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
5. Si usas la aplicacion Android, puedes ver el resultado en pantalla y oirlo.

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

### Para usar la aplicacion Android

- Un telefono Android
- Android SDK y Java 17 si quieres compilar el APK
- Cable USB o ADB para instalar la aplicacion en el telefono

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

## 6. Instalacion del APK Android

La aplicacion Android sirve para usar AMEFA desde un telefono.

### Paso 1: preparar el entorno

En Windows, la forma mas facil es usar el script automatico:

```text
scripts\setup_android_tools.bat
```

Ese script ayuda a preparar Java, Android SDK y las herramientas necesarias.

### Paso 2: construir el APK

Cuando el entorno esta listo, compila la aplicacion:

```text
scripts\build_android_apk.bat
```

En Linux o macOS usa:

```bash
bash scripts/build_android_apk.sh
```

### Paso 3: localizar el APK generado

El archivo suele quedar en:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Paso 4: instalarlo en el telefono

Tienes dos formas simples:

#### Opcion A: copiar el archivo al telefono

1. Conecta el telefono por USB.
2. Copia el APK al almacenamiento del telefono.
3. Abre el archivo desde la app de archivos.
4. Acepta la instalacion.

#### Opcion B: usar ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Paso 5: configurar la direccion del backend en la app

Al abrir la aplicacion:

1. Entra en Ajustes.
2. Escribe la IP o dominio del backend.
3. Guarda los cambios.
4. Verifica que la app puede conectarse.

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

### Si usas Android

1. Abre la app.
2. Revisa que el backend este configurado.
3. Pulsa la funcion de audio o imagen.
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

### La app Android no se instala

- Confirma que el APK se genero correctamente.
- Activa la instalacion desde fuentes desconocidas si Android lo pide.
- Revisa que el telefono tenga espacio libre.

### La app abre pero no conecta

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
- [android_client/README.md](android_client/README.md) - guia tecnica del cliente Android
- [docs/arquitectura.md](docs/arquitectura.md) - arquitectura del sistema actual

## 10. Ruta recomendada para principiantes

Si nunca has usado el proyecto, sigue este orden:

1. Lee esta guia completa.
2. Instala y enciende el backend.
3. Comprueba que `/health` responde.
4. Compila y sube el firmware si vas a usar ESP32.
5. Genera e instala el APK si vas a usar Android.
6. Revisa los documentos tecnicos solo si necesitas detalles avanzados.

## 11. Resumen rapido

- El backend es el cerebro.
- El firmware ESP32 captura y reproduce.
- El APK Android te permite usar el sistema desde el telefono.
- Si algo falla, primero revisa backend, luego Wi-Fi, luego la aplicacion.

Si quieres, puedo convertir esta guia en una version mas visual, con capturas, un indice numerado y una seccion de "primer arranque" aun mas guiada.