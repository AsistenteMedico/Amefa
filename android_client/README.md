# AMEFA Android Client

Cliente Android nativo para AMEFA (Asistente Médico de Familia).

## Características

- ✅ Consultas por audio (captura de micrófono)
- ✅ Consultas por imagen (galería / cámara)
- ✅ Compresión de imagen JPEG (75%)
- ✅ Respuestas de texto
- ✅ Reproducción TTS (Text-to-Speech)
- ✅ Aplicación Kotlin + Jetpack Compose
- ✅ WiFi-only mode (por seguridad)

## Requisitos Previos

### 1. Java Development Kit (JDK) 17
- Descargar desde: https://adoptium.net/
- Verificar instalación: `java -version`

### 2. Android SDK Command-line Tools
**Requisito CRÍTICO para compilar**

Este es el requisito más importante. El script de compilación necesita que `sdkmanager` esté disponible en tu PATH del sistema.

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

Una vez que `sdkmanager` esté en PATH, el script `build_android_apk.bat` (Windows) o `build_android_apk.sh` (Linux/macOS) funcionará correctamente.

### 3. Gradle (Incluido)
- Gradle 8.5 se descarga automáticamente con el proyecto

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

Editar `MainActivity.kt` línea de `baseUrl`:

```kotlin
.baseUrl("http://192.168.1.100:8000/")  // Tu servidor AMEFA
```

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
