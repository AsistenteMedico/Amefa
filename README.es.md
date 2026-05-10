# AMEFA (Asistente Médico de Familia)

## ¿Qué es AMEFA?

AMEFA es un sistema de consulta médica inteligente compuesto por:
- 🖥️ **Backend**: servidor que procesa consultas médicas (corre en PC/servidor)
- 📱 **Dispositivo cliente**: ESP32 (hardware) o teléfono Android (app)
- 📡 **Conexión**: se comunican por red local WiFi o con servidor remoto (VPN/Internet seguro)

⚠️ **Nota importante sobre internet**:
- **Setup inicial (1ª vez)**: SÍ requiere internet para descargar Docker, modelos IA, etc.
- **Uso diario en red local**: NO requiere internet externo.
- **Uso diario con servidor remoto**: SÍ requiere internet o VPN entre cliente y backend.

Hablas o muestras una foto de:
- 🩹 Síntomas en tu piel
- 💊 Medicamentos que tomas
- 📋 Recetas o documentos

Y obtienes información médica inmediata **de forma privada y segura**.

## Características

✅ **Consultas por voz** - Solo habla al dispositivo  
✅ **Consultas por imagen** - Fotografía lo que te preocupa  
✅ **Respuestas en voz** - Escucha las recomendaciones  
✅ **Privado** - Tus datos viajan en red controlada (LAN/VPN/HTTPS)  
✅ **Topología flexible** - Backend local o backend remoto
✅ **Disponible 24/7** - Funciona siempre mientras el backend esté activo  

## Instalación Rápida (Sin Experiencia Técnica)

### En Windows

1. **Descargar el proyecto**
   - Pide el archivo `AMEFA.zip` a tu responsable técnico
   - O descarga desde GitHub como ZIP

2. **Extraer en tu PC**
   - Botón derecho → Extraer todo
   - Elige una carpeta (ej: `C:\AMEFA`)

3. **Ejecutar instalación**
   - Abre la carpeta extraída
   - Busca la carpeta `scripts`
   - Abre `setup.bat` con doble clic
   - Espera a que termine

4. **Iniciar el sistema**
   - Abre `run_backend.bat` con doble clic
   - Espera 1-2 minutos a que arranque

5. **Verificar que funciona**
   - Abre navegador: `https://localhost/health`
   - Si ves `{"status":"ok"}`, todo funciona ✅

### En Linux/macOS

```bash
# Descargar
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Instalar
bash scripts/setup.sh

# Ejecutar
bash scripts/run_backend.sh
```

## Botones de Uso Diario

**En Windows, estas son tus herramientas principales:**

| Archivo | Qué hace |
|---------|----------|
| `run_backend.bat` | Inicia el sistema |
| `stop_backend.bat` | Detiene el sistema |
| `restart_backend.bat` | Reinicia si algo falla |
| `view_logs.bat` | Ve qué está pasando |

Simplemente abre con **doble clic** los que necesites.

## Instalar en Android (Opcional)

AMEFA incluye una aplicación Android para consultar desde tu teléfono:

```bash
# Desde la carpeta raíz del proyecto:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

El APK aparecerá en:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

Luego instálalo en tu teléfono.

## Montaje del Dispositivo ESP32 (Opcional)

Si quieres usar el dispositivo físico (no solo backend):

### Componentes Necesarios
- 1x ESP32-S3 (placa principal)
- 1x Micrófono INMP441 (grabar voz)
- 1x Amplificador MAX98357A (escuchar respuestas)
- 1x Altavoz 3W (sonido)
- 1x Cámara OV2640 (opcional, para fotos)

### Conexiones

**Micrófono INMP441:**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Amplificador MAX98357A:**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Altavoz → SPK+ y SPK- del MAX98357A
```

## Primera Prueba Completa

### 1. Backend funciona
```bash
curl -k https://localhost/health
# Debe responder: {"status":"ok"}
```

### 2. Conectar ESP32 (si tienes)
- Conecta el ESP32 por USB
- Abre carpeta `esp32_firmware`
- Instala extensión PlatformIO en VS Code
- Edita `esp32_firmware/include/user_config.h`:
  ```c
  #define WIFI_SSID "tu_wifi"
  #define WIFI_PASSWORD "tu_contraseña"
  #define BACKEND_BASE_URL "https://tu_ip:8000"
  ```
- Click en Build → Upload

### 3. Hacer una consulta
- En el ESP32, presiona el botón
- Habla cerca del micrófono
- Espera respuesta

## Problemas Comunes

| Problema | Solución |
|----------|----------|
| "Puertos 80/443 en uso" | Otro programa ocupa los puertos. Cierra Docker o IIS |
| "No conecta al backend" | Revisa que el backend está corriendo (`run_backend.bat`) |
| "Sin sonido en altavoz" | Revisa conexiones del MAX98357A |
| "Primera ejecución lenta" | Normal - descargando componentes IA (5-10 min) |

## Nota de Seguridad

⚠️ **AMEFA ayuda pero no reemplaza médicos profesionales.**

Ante emergencias, contacta a ambulancias: **911 o tu número local de emergencias.**

## Obtener Ayuda

1. Lee los logs: `view_logs.bat`
2. Busca en la documentación: carpeta `docs/`
3. Abre un "Issue" en GitHub describiendo tu problema
4. Contacta al equipo técnico de tu institución

## Licencia

AMEFA es software de código abierto bajo licencia MIT.
Puedes usarlo, modificarlo y distribuirlo libremente.

## Siguiente Paso

Ahora ejecuta:
```bash
scripts/run_backend.bat    # Windows
scripts/run_backend.sh     # Linux/macOS
```

Y abre en el navegador: **https://localhost/health**

¡Tu sistema está listo! 🎉
