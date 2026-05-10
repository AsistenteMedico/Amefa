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

### ¿Qué es un APK?
Un **APK** es el archivo instalable de Android (como un .exe en Windows).
Contiene toda la aplicación: código, imágenes, configuración.

**Cómo funciona la app:**
1. Te conectas a tu red WiFi donde está el backend
2. Abres la app AMEFA en tu teléfono
3. La app envía consultas (audio/imagen) y recibe respuestas
4. Las respuestas se pueden escuchar por voz (TTS)

### ⚠️ CONFIGURACIÓN IMPORTANTE: Dirección del Backend

Antes de instalar la app, **DEBES configurar la dirección del servidor backend**.

**Opción 1: Backend en Red Local (Recomendado)**

Si el backend está en tu red WiFi local (ej: PC en 192.168.1.100):

1. Compila el APK (ver abajo)
2. **Antes de instalar**, edita:
   ```
   android_client/app/src/main/java/com/healthcare/android/MainActivity.kt
   ```
3. Busca línea:
   ```kotlin
   .baseUrl("http://10.0.2.2:8000/")
   ```
4. Cámbiala a tu IP local:
   ```kotlin
   .baseUrl("http://192.168.1.100:8000/")
   ```
5. Recompila y reinstala APK

**Opción 2: Backend Remoto (VPN/Internet)**

Si usas servidor remoto seguro (HTTPS):
```kotlin
.baseUrl("https://tu-dominio.com/")
```

### Opción 1: Compilación Automática (Recomendado)

AMEFA incluye un script que genera el APK automáticamente:

```bash
# Desde la carpeta raíz del proyecto:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

El APK aparecerá en:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Requisitos previos:**
- Tener Java 17 instalado
- Tener Android SDK descargado
- (El script descarga el resto automáticamente)

### Opción 2: Compilación Manual (Si el script falla)

Si el script no funciona, puedes compilar manualmente:

**En Windows:**
```bash
cd android_client
gradlew.bat assembleDebug
```

**En Linux/macOS:**
```bash
cd android_client
./gradlew assembleDebug
```

El APK se genera en:
```
app/build/outputs/apk/debug/app-debug.apk
```

**Solución de problemas:**
- **Error "sdkmanager not found"**: Necesitas descargar Android SDK desde https://developer.android.com/studio/command-line
- **Error "java not found"**: Instala JDK 17 desde https://adoptium.net/
- **Gradle descarga lentamente**: Normal, puede tomar 5-10 minutos la primera vez

### Instalación en Teléfono

**Método 1: Desde PC (Requiere Android Debug Bridge)**
```bash
# Conecta teléfono por USB en modo desarrollador
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Método 2: Manual (Más sencillo)**
1. Copia el archivo `app-debug.apk` a tu teléfono
2. Abre Archivos en el teléfono
3. Busca el archivo APK
4. Toca para instalar
5. Confirma permisos

**Nota:** Es posible que el teléfono avise que no confía en la fuente.
Ve a Configuración > Seguridad y marca "Aplicaciones desconocidas".

### Primer uso de la app

1. Abre AMEFA en tu teléfono
2. Elige modo: **Audio** (micrófono) o **Imagen** (foto)
3. **Audio**: Presiona botón "Record" → habla 4 segundos
4. **Imagen**: Selecciona foto → escribe pregunta → "Submit"
5. Espera respuesta en pantalla
6. Opcionalmente escucha respuesta por voz

**Requisitos:**
- WiFi conectado
- Micrófono habilitado (si usas audio)
- Galería habilitada (si usas imagen)

---

**Para detalles técnicos**, ver [android_client/README.md](android_client/README.md)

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
