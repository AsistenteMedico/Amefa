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

## Instalación Rápida - Solo 2 Pasos!

### En Windows - ¡Más fácil!

**Paso 1: Instalar todo** (solo una vez)

Abre la carpeta del proyecto y busca:
- Archivo: `setup.bat`
- Doble clic para ejecutar

Automáticamente instala:
- ✅ Python 3.9+
- ✅ Docker Desktop
- ✅ Git Bash
- ✅ Java 17 (para desarrollo Android)
- ✅ Entorno virtual (.venv)
- ✅ Archivo de configuración (.env)

**Paso 2: Arrancar el sistema**

Busca el archivo:
- Archivo: `start.bat`
- Doble clic para ejecutar

Listo! El backend estará disponible en: `https://localhost`

### En Linux/macOS

**Paso 1: Instalar todo** (solo una vez)
```bash
bash setup.sh
```

**Paso 2: Arrancar el sistema**
```bash
bash start.sh
```

Listo! El backend estará disponible en: `https://localhost`

## Comandos de Uso Diario

**Windows (doble clic o terminal):**
- `start.bat` - Inicia el backend
- O desde terminal:
  ```
  start.bat down    - Detiene el sistema
  start.bat restart - Reinicia el sistema
  start.bat logs    - Ve los logs en vivo
  ```

**Linux/macOS:**
```bash
bash start.sh logs    # Ver logs en directo
bash start.sh down    # Detener el sistema
bash start.sh restart # Reiniciar el sistema
```

## Observabilidad (Prometheus + Alertmanager + Grafana)

**Windows (doble clic o terminal):**
- `start_observability.bat` - Arranca observabilidad y valida salud (default: `upcheck production`)
- O desde terminal:
  ```
  start_observability.bat up production      - Arranca stack
  start_observability.bat upcheck production - Arranca y valida salud
  start_observability.bat check production   - Solo valida salud
  start_observability.bat down production    - Detiene stack
  start_observability.bat logs production    - Logs en vivo
  ```

**Linux/macOS:**
```bash
bash start_observability.sh up production
bash start_observability.sh upcheck production
bash start_observability.sh check production
bash start_observability.sh down production
bash start_observability.sh logs production
```

**Comando de health-check directo:**
```bash
# Windows
check_observability.bat

# Linux/macOS
bash check_observability.sh
```

URLs del stack:
- Prometheus: `http://localhost:9090`
- Alertmanager: `http://localhost:9093`
- Grafana: `http://localhost:3000` (admin/admin)

## Instalar en Android (Opcional)

### ¿Qué es un APK?
Un **APK** es el archivo instalable de Android (como un .exe en Windows).
Contiene toda la aplicación: código, imágenes, configuración.

**Cómo funciona la app:**
1. Te conectas a tu red WiFi donde está el backend
2. Abres la app AMEFA en tu teléfono
3. La app envía consultas (audio/imagen) y recibe respuestas
4. Las respuestas se pueden escuchar por voz (TTS)

### ✨ CONFIGURACIÓN DE SERVIDOR (Sin Editar Código)

**La app ahora te permite cambiar la dirección del backend directamente desde el teléfono, sin editar código.**

#### Cómo configurar:

1. **Instala el APK** (ver abajo) - No necesitas cambiar nada
2. **Abre la app AMEFA** en tu teléfono
3. **Presiona botón ⚙️ Settings** (abajo a la derecha)
4. **Ingresa la configuración:**
   - **Backend Host**: IP o dominio del servidor
   - **Port**: Puerto (normalmente 8000)
   - **Use HTTPS**: Activa si es conexión segura
   - **Recording Duration**: Duración de grabación (1-60 segundos)
5. **Presiona "Save Settings"**
6. ¡Listo! La app usa la nueva configuración inmediatamente

#### Ejemplos de configuración:

| Escenario | Host | Puerto | HTTPS |
|-----------|------|--------|-------|
| Backend en PC local (red WiFi) | 192.168.1.100 | 8000 | No |
| Backend en servidor local | 192.168.50.10 | 8000 | No |
| Backend remoto seguro (HTTPS) | api.tudominio.com | 443 | Sí |
| Emulador Android | 10.0.2.2 | 8000 | No |

**Nota:** Si no configuras nada, la app usa el default (10.0.2.2:8000 para emulador).

### Opción 1: Compilación Automática (Recomendado)

AMEFA incluye un script que genera el APK automáticamente:

```bash
# Windows (recomendado, doble clic en la raiz):
instalar_android.bat

# Windows (terminal):
scripts\build_android_apk.bat

# Linux/macOS:
scripts/build_android_apk.sh      # Linux/macOS
```

Para usuarios no tecnicos en Windows, `instalar_android.bat` es la opcion mas simple.
Compila la app y copia el APK a `releases/android/AMEFA-android-debug.apk`.

El APK aparecerá en:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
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

### Usar la App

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
| "Sin sonido en altavoz" | Revisa conexiones del MAX98357A |
| "Primera ejecución lenta" | Normal - descargando componentes IA (5-10 min) |

## Nota de Seguridad

⚠️ **AMEFA ayuda pero no reemplaza médicos profesionales.**

Ante emergencias, contacta a ambulancias: **911 o tu número local de emergencias.**

## Obtener Ayuda

1. Lee los logs: `start.bat logs`
2. Busca en la documentación: carpeta `docs/`
3. Abre un "Issue" en GitHub describiendo tu problema
4. Contacta al equipo técnico de tu institución

## Licencia

AMEFA es software de código abierto bajo licencia MIT.
Puedes usarlo, modificarlo y distribuirlo libremente.

## Siguiente Paso

Ahora ejecuta:
```text
setup.bat   # Windows, solo una vez
start.bat   # Windows, iniciar backend
```

O en Linux/macOS:
```bash
bash setup.sh
bash start.sh
```

Y abre en el navegador: **https://localhost/health**

## Licencia
