# AMEFA Android Client

Cliente Android nativo para AMEFA (Asistente Médico de Familia).

## Características

- ✅ Consultas por audio (captura de micrófono)
- ✅ Consultas por imagen (galería / cámara)
- ✅ Compresión de imagen JPEG (75%)
- ✅ Respuestas de texto
- ✅ Reproducción de audio TTS cuando el backend devuelve audio
- ✅ Aplicación Kotlin + Jetpack Compose
- 📶 Pensada para uso por WiFi en entornos controlados

## Requisitos Previos

### 1. Java Development Kit (JDK) 17
- Descargar desde: https://adoptium.net/
- Verificar instalación: `java -version`

### 2. Android SDK Command-line Tools
**Requisito CRITICO para compilar**

En Windows, el script `scripts\build_android_apk.bat` intenta preparar Java y Android SDK, valida si `sdkmanager` está disponible y compila el APK con la configuración local del proyecto. Si el wrapper de Gradle está dañado, el script intenta recuperarlo antes de compilar.

**Instalación:**
1. Descargar desde: https://developer.android.com/studio/command-line
2. Extraer en una carpeta (ej: `C:\android-sdk` en Windows o `~/Android/Sdk` en Linux/macOS)
3. **Agregar a PATH del sistema:**
   - **Windows**: Agregar `C:\android-sdk\cmdline-tools\latest\bin` a tu PATH
   - **Linux/macOS**: Agregar `~/Android/Sdk/cmdline-tools/latest/bin` a tu PATH

**Verificación:**
```bash
# En terminal/CMD, ejecuta:
sdkmanager --version

# Si sale un error, sdkmanager no está en PATH
```

Una vez que `sdkmanager` este en PATH, el script `build_android_apk.bat` (Windows) o `build_android_apk.sh` (Linux/macOS) funcionara correctamente.

### 3. Gradle (Incluido)
- Gradle 8.5 se descarga automaticamente con el proyecto
- Si `gradle-wrapper.jar` parece corrupto, `scripts\build_android_apk.bat` intenta recuperarlo antes de compilar en Windows

## Requisitos del Proyecto

- Android 8.0+ (API 26)
- Kotlin 1.9.24
- Android Gradle Plugin 8.5.2
- JDK 17

## Estructura

```
android_client/
├── app/
│   ├── src/main/
│   │   ├── java/com/healthcare/android/
│   │   │   ├── ui/               # UI (Composable screens)
│   │   │   ├── data/             # API & Repository
│   │   │   └── viewmodel/        # MVVM ViewModel
│   │   └── AndroidManifest.xml
│   ├── build.gradle.kts
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
└── gradle/libs.versions.toml
```

## Flujo de Uso de la Aplicación

### 1. Configuración del Servidor (Pantalla de Settings) ✨ NUEVO

Antes de usar la app, **configura la dirección de tu servidor** sin editar código:

1. Abre la app AMEFA
2. Presiona botón **"⚙️ Settings"** (abajo a la derecha)
3. Ingresa:
   - **Backend Host**: IP o dominio (ej: 192.168.1.100)
   - **Port**: puerto (default: 8000)
   - **Use HTTPS**: activa si usas HTTPS
   - **Recording Duration**: duración de audio en ms (default: 4000)
4. Presiona **"💾 Save Settings"**
5. Vuelve a consultas

**Ejemplo configuraciones:**

| Escenario | Host | Port | HTTPS |
|-----------|------|------|-------|
| Red local (PC) | 192.168.1.100 | 8000 | No |
| Red local (Servidor) | 192.168.50.10 | 8000 | No |
| Internet seguro | api.tudominio.com | 443 | Sí |
| Emulador (default) | 10.0.2.2 | 8000 | No |

⚠️ **Nota**: Si no configuras nada, usa el default (emulador: 10.0.2.2:8000).

### 2. Pantalla Principal

Al abrir la app, ves dos opciones:

```
┌─────────────────────────────┐
│  AMEFA - Medical Consultation│
├─────────────────────────────┤
│  [🎤 Audio]  [🖼️ Image]     │
├─────────────────────────────┤
│  Audio Consultation         │
│  Micrófono + Botón Record   │
│                             │
│  O                          │
│                             │
│  Image Consultation         │
│  Selector de imagen         │
│  + Campo de pregunta        │
└─────────────────────────────┘
```

### 3. Modo Audio

**Flujo:**
1. Presiona botón **"🎤 Record"**
2. La app graba **4 segundos** de audio (16 kHz, PCM 16-bit, mono)
3. Automáticamente envía al backend
4. Muestra respuesta bajo "Response"
5. Si el backend devuelve audio, la app puede reproducir la respuesta

**Requisitos:**
- Permiso de micrófono ✅
- Conexión WiFi ✅

**Datos enviados:**
- Audio WAV codificado en Base64
- ID del dispositivo (UUID)
- Timestamp
- Idioma (español por defecto)

### 4. Modo Imagen

**Flujo:**
1. Presiona **"📁 Select Image"**
2. Se abre galería del teléfono
3. Selecciona una foto (síntomas, medicinas, recetas, etc.)
4. Escribe pregunta (ej: "¿Qué es este síntoma?")
5. Presiona **"📤 Submit"**
6. La app envía imagen + texto al backend
7. Muestra respuesta

**Requisitos:**
- Permiso de galería/fotos ✅
- Imagen seleccionada ✅
- Pregunta escrita ✅
- Conexión WiFi ✅

**Datos enviados:**
- Imagen JPEG comprimida (75%), codificada en Base64
- Texto de pregunta
- ID dispositivo + timestamp

### 5. Respuesta del Backend

El backend responde con:
```json
{
  "response": "Texto de recomendación médica",
  "consult_id": "uuid-del-consulta",
  "audio_available": true,
  "metadata": {...}
}
```

La app muestra el texto en una tarjeta bajo "Response".

### 6. Audio de Respuesta (TTS)

Si `audio_available: true`, la app puede intentar reproducir respuesta:
- Descarga audio codificado en Base64
- Lo decodifica
- Lo reproduce con MediaPlayer si el audio está presente

---

## Configuración del Servidor

### ✨ Opción 1: UI de Configuración (RECOMENDADO - Sin código)

**La forma más fácil:**

1. Abre la app
2. Presiona **"⚙️ Settings"**
3. Completa el formulario
4. Presiona **"💾 Save Settings"**
5. ¡Listo!

Los settings se guardan en `SharedPreferences` del teléfono y persisten entre reinicios.

### Opción 2: Configuración Administrada (Avanzado)

Si necesitas preconfigurar dispositivos para despliegue masivo, usa valores por defecto de la app durante el empaquetado, pero para uso diario el flujo recomendado sigue siendo la pantalla **Settings**.

Para usuarios finales, evita editar código: la app ya permite cambiar host, puerto y HTTPS desde UI.

### Certificate Pinning para builds gestionadas

La app ahora puede activar certificate pinning en el cliente OkHttp para un host HTTPS concreto durante el empaquetado. El pinning solo se aplica cuando:

- la URL final usa `HTTPS`
- el host configurado en Settings coincide exactamente con `AMEFA_PINNED_BACKEND_HOST`
- existen uno o dos pins `sha256/...` configurados en build-time

No se aplica a `localhost`, `127.0.0.1`, `10.0.2.2` ni dominios `.local`, para no bloquear desarrollo local o pruebas en emulador.

**Variables soportadas al compilar:**

- `AMEFA_PINNED_BACKEND_HOST`
- `AMEFA_PINNED_BACKEND_SHA256_PRIMARY`
- `AMEFA_PINNED_BACKEND_SHA256_BACKUP`

**Ejemplo en Windows:**

```powershell
$env:AMEFA_PINNED_BACKEND_HOST = "api.midominio.com"
$env:AMEFA_PINNED_BACKEND_SHA256_PRIMARY = "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
$env:AMEFA_PINNED_BACKEND_SHA256_BACKUP = "sha256/BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="
.
\gradlew.bat assembleRelease
```

Usa al menos dos pins cuando prepares distribución pública, para permitir rotación controlada del certificado.

---

## Validación de Servidor

La app valida automáticamente:
- ✅ WiFi conectado
- ✅ Dirección válida (no vacía)
- ✅ Puerto válido (1-65535)
- ⚠️ Conectividad con backend (intenta conexión al submeter consulta)

Si hay error, verás mensaje rojo con detalles.

---

## Duración de Grabación Personalizable

La duración de audio se puede cambiar desde **Settings**:

- **Default**: 4000 ms (4 segundos)
- **Rango válido**: 1000 - 60000 ms (1-60 segundos)
- **Cómo cambiar**: 
  1. Abre Settings
  2. Modifica "Recording Duration (milliseconds)"
  3. Presiona Save

**Nota**: Para dispositivos lentos o con mucho ruido, aumentar a 5-6 segundos puede mejorar precisión.

---

## Compilación

### Requisito: sdkmanager en PATH

Antes de compilar, asegurate de que `sdkmanager` esté disponible en tu PATH del sistema.

**Verificar:**
```bash
sdkmanager --version
```

Si ves el número de versión, estás listo. Si obtienes error, lee la sección "Requisitos Previos" arriba.

### Desde Android Studio

1. Abrir `File > Open > android_client`
2. Esperar sincronización de Gradle
3. Seleccionar `Run > Run 'app'`

### Desde terminal (Windows)

```bash
# Script automático
cd ..
scripts\build_android_apk.bat

# O manualmente
cd android_client
.\gradlew.bat assembleDebug
```

**Salida:** `app/build/outputs/apk/debug/app-debug.apk`

### Desde terminal (Linux/macOS)

```bash
# Script automático
cd ..
scripts/build_android_apk.sh

# O manualmente
cd android_client
./gradlew assembleDebug
```

**Salida:** `app/build/outputs/apk/debug/app-debug.apk`

### Instalar en dispositivo

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

## Configuración

### API Backend

Configurable desde la app en **Settings**:

1. Abre AMEFA
2. Presiona **⚙️ Settings**
3. Configura host, puerto y HTTPS
4. Guarda con **Save Settings**

### Permisos Requeridos

- `INTERNET` - Comunicación con backend
- `RECORD_AUDIO` - Captura de audio
- `CAMERA` - Selección de imágenes (solo lectura)
- `READ_EXTERNAL_STORAGE` - Acceso a galería

## Flujo de Consulta

### Audio
1. Usuario presiona botón "🎤 Record"
2. Captura 4 segundos de audio PCM 16-bit @ 16kHz
3. Envía Base64 a `/consult/audio`
4. Recibe respuesta de texto
5. Reproduce TTS si disponible

### Imagen
1. Usuario selecciona imagen de galería
2. Ingresa pregunta sobre la imagen
3. Comprime imagen a JPEG 75%
4. Envía Base64 a `/consult/image`
5. Recibe respuesta de texto
6. Reproduce TTS si disponible

## Dependencias Principales

- **Retrofit2** - HTTP client
- **Kotlinx Serialization** - JSON parsing
- **Jetpack Compose** - UI moderna
- **Coil** - Image loading
- **Coroutines** - Async/concurrency

## Desarrollo

### Añadir nueva funcionalidad

1. **Crear modelo**: `data/Models.kt`
2. **Crear endpoint API**: `data/ApiService.kt`
3. **Crear lógica**: `viewmodel/ConsultViewModel.kt`
4. **Crear UI**: `ui/ConsultScreen.kt`

### Debugging

```bash
./gradlew assembleDebug
adb logcat | grep "AMEFA"
```

## Distribución

### APK Debug
```bash
./gradlew assembleDebug
# APK ubicado en: app/build/outputs/apk/debug/app-debug.apk
# Renombrar a: amefa-android-debug.apk
```

### Build Release (firma requerida)
```bash
./gradlew bundleRelease
```

## Licencia

Igual a AMEFA - Healthcare Device Platform

## Autor

AMEFA Team
