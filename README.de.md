# AMEFA - Familien-Medizinischer Assistent

## Was ist AMEFA?

AMEFA ist ein intelligentes medizinisches Beratungssystem bestehend aus:
- 🖥️ **Backend**: Server, der medizinische Anfragen verarbeitet (läuft auf PC/Server)
- 📱 **Client-Gerät**: ESP32 (Hardware) oder Android-Telefon (App)
- 📡 **Verbindung**: Kommunizieren über lokales WiFi oder mit entferntem Server (VPN/sicheres Internet)

⚠️ **Wichtiger Hinweis zum Internet** :
- **Erstmalige Einrichtung**: JA, Internet erforderlich zum Herunterladen von Docker, KI-Modellen, etc.
- **Täglicher Betrieb im lokalen Netzwerk**: NEIN, kein externes Internet erforderlich.
- **Täglicher Betrieb mit entferntem Server**: JA, Internet oder VPN zwischen Client und Backend erforderlich.

Sie können:
- 🗣️ **Sprechen** Sie über Ihre Symptome
- 📸 **Fotografieren** Sie Hauterkrankungen, Medikamente oder Rezepte
- 👂 **Hören** Sie medizinische Empfehlungen

Alles **privat, sicher und lokal vernetzt**.

## Funktionen

✅ **Sprachberatung** - Sprechen Sie natürlich  
✅ **Bildberatung** - Zeigen Sie Ihre Symptome  
✅ **Sprachantwort** - Hören Sie Empfehlungen  
✅ **Privat** - Ihre Daten laufen über kontrollierte Netzpfade (LAN/VPN/HTTPS)  
✅ **Flexible Topologie** - Lokales Backend oder entferntes Backend
✅ **24/7 Verfügbar** - Immer bereit, wenn Backend läuft  

## Schnellinstallation (Keine Technischen Kenntnisse)

### Auf Windows

1. **Projekt herunterladen**
   - Fragen Sie Ihren technischen Kontakt nach `AMEFA.zip`
   - Oder laden Sie von GitHub als ZIP herunter

2. **Auf Ihrem PC extrahieren**
   - Rechtsklick → Alles extrahieren
   - Wählen Sie einen Ordner (z.B. `C:\AMEFA`)

3. **Installation ausführen**
   - Öffnen Sie den extrahierten Ordner
   - Suchen Sie den `scripts`-Ordner
   - Doppelklicken Sie auf `setup.bat`
   - Warten Sie bis zum Ende

4. **System starten**
   - Doppelklicken Sie auf `start.bat`
   - Warten Sie 1-2 Minuten

5. **Überprüfen, ob es funktioniert**
   - Öffnen Sie Browser: `https://localhost/health`
   - Wenn Sie `{"status":"ok"}` sehen, ist es richtig ✅

### Auf Linux/macOS

```bash
# Herunterladen
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Installieren
bash scripts/setup.sh

# Ausführen
bash scripts/start.sh
```

## Tägliche Verwendungswerkzeuge

**Auf Windows sind dies Ihre Hauptwerkzeuge:**

| Datei | Funktion |
|-------|----------|
| `start.bat` | System starten |
| `stop_backend.bat` | System stoppen |
| `restart_backend.bat` | Neustart bei Fehlern |
| `start.bat logs` | Sehen Sie was passiert |

Einfach **doppelklicken** auf die, die Sie benötigen.

## Auf Android installieren (Optional)

### Was ist eine APK?
Eine **APK** ist die Installationsdatei für Android-Apps (wie .exe unter Windows).
Sie enthält die vollständige Anwendung: Code, Bilder und Konfiguration.

### So Funktioniert die App

**Modusauswahl :**
- 🎤 **Audio-Modus** : Aufzeichnung starten → 4 Sekunden sprechen → Antwort erhalten
- 🖼️ **Bild-Modus** : Foto auswählen → Frage stellen → absenden

**Verbindungsfluss :**
1. Verbinden Sie sich mit dem WiFi, auf dem das Backend ausgeführt wird
2. Die App sendet die Konsultation (Audio/Bild) an das Backend
3. Das Backend verarbeitet und gibt Antwort zurück
4. Die App zeigt die Antwort an
5. Optional: Antwort als Audio abspielen (TTS)

### ⚠️ KRITISCH: Backend-Adresse Konfigurieren

Die App hat jetzt einen Einstellungsbildschirm, daher ist keine Code-Bearbeitung mehr nötig.

1. Öffnen Sie AMEFA auf Ihrem Telefon.
2. Tippen Sie auf **Settings**.
3. Konfigurieren Sie Host, Port, HTTPS und Aufnahmedauer.
4. Tippen Sie auf **Save Settings**.

Wenn noch nichts konfiguriert ist, verwendet die App standardmäßig: `http://10.0.2.2:8000/`.

### Option 1: Automatischer Build (Empfohlen)

AMEFA enthält ein Skript zur automatischen Generierung der APK:

```bash
# Aus dem Projekt-Root-Ordner:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

Die APK erscheint in:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Voraussetzungen:**
- Java 17 installiert
- Android SDK heruntergeladen
- (Das Skript lädt den Rest automatisch herunter)

### Option 2: Manueller Build (Falls das Skript fehlschlägt)

Wenn das Skript nicht funktioniert, kompilieren Sie manuell:

**Unter Windows:**
```bash
cd android_client
gradlew.bat assembleDebug
```

**Unter Linux/macOS:**
```bash
cd android_client
```

APK-Ort:
```
app/build/outputs/apk/debug/app-debug.apk
```

**Fehlerbehebung:**
- **"sdkmanager not found"**: Laden Sie Android SDK von https://developer.android.com/studio/command-line herunter
- **"java not found"**: Installieren Sie JDK 17 von https://adoptium.net/
- **Gradle langsam**: Normal beim ersten Build (5-10 Minuten)

### Installation auf dem Telefon

**Methode 1: Über Android Debug Bridge**
```bash
# Telefon über USB im Entwicklermodus verbinden
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Methode 2: Manuell (Einfacher)**
1. Kopieren Sie `app-debug.apk` auf Ihr Telefon
2. Öffnen Sie die Dateien-App auf dem Telefon
3. Suchen Sie die APK-Datei und tippen Sie darauf
4. Bestätigen Sie die Installation
5. Gewähren Sie angeforderte Berechtigungen

**Hinweis:** Ihr Telefon kann vor unbekannten Quellen warnen.
Gehen Sie zu Einstellungen > Sicherheit und aktivieren Sie "Unbekannte Apps".

## Schnelle Installation - Nur 2 Schritte!

### Unter Windows - Noch einfacher!

**Schritt 1: Alles installieren** (nur einmal)

Öffnen Sie den Projektordner und finden Sie:
- Datei: `setup.bat`
- Doppelklick zum Ausführen

Installiert automatisch:
- ✅ Python 3.9+
- ✅ Docker Desktop
- ✅ Git Bash
- ✅ Java 17 (für Android-Entwicklung)
- ✅ Virtuelle Umgebung (.venv)
- ✅ Konfigurationsdatei (.env)

**Schritt 2: System starten**

Finden Sie die Datei:
- Datei: `start.bat`
- Doppelklick zum Ausführen

Fertig! Backend verfügbar unter: `https://localhost`

### Unter Linux/macOS

**Schritt 1: Alles installieren** (nur einmal)
```bash
bash setup.sh
```

**Schritt 2: System starten**
```bash
bash start.sh
```

Fertig! Backend verfügbar unter: `https://localhost`

## Tägliche Befehle

**Windows (Doppelklick oder Terminal):**
- `start.bat` - Backend starten
- Oder im Terminal:
   ```
   start.bat down    - System stoppen
   start.bat restart - System neu starten
   start.bat logs    - Live-Logs anzeigen
   ```

**Linux/macOS:**
```bash
bash start.sh logs    # Live-Logs anzeigen
bash start.sh down    # System stoppen
bash start.sh restart # System neu starten
```

### App verwenden

1. Öffnen Sie AMEFA auf Ihrem Telefon
2. Wählen Sie Modus: **Audio** (Mikrofon) oder **Bild** (Foto)
3. **Audio**: Drücken Sie "Record" → sprechen Sie 4 Sekunden
4. **Bild**: Wählen Sie Foto → stellen Sie Frage → senden Sie
5. Warten Sie auf Antwort auf dem Bildschirm
6. Optional über Audio anhören (Lautsprechersymbol drücken)

## Hardware-Setup (Optional)

Wenn Sie das physische Gerät verwenden möchten:

### Erforderliche Komponenten
- 1x ESP32-S3 (Hauptplatine)
- 1x INMP441-Mikrofon (Sprachaufzeichnung)
- 1x MAX98357A-Verstärker (Audioantworten)
- 1x 3W-Lautsprecher (Audioausgabe)
- 1x OV2640-Kamera (optional, für Fotos)

### Verdrahtungsdiagramm

**Mikrofon INMP441:**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Verstärker MAX98357A:**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Lautsprecher → SPK+ und SPK- des MAX98357A
```

## Erste vollständige Prüfung

### 1. Backend funktioniert
```bash
curl -k https://localhost/health
# Sollte antworten: {"status":"ok"}
```

### 2. ESP32 verbinden (falls vorhanden)
- Verbinden Sie ESP32 über USB
- Öffnen Sie den Ordner `esp32_firmware`
- Installieren Sie PlatformIO-Erweiterung in VS Code
- Bearbeiten Sie `esp32_firmware/include/user_config.h`:
  ```c
  #define WIFI_SSID "ihr_wifi"
  #define WIFI_PASSWORD "ihr_passwort"
  #define BACKEND_BASE_URL "https://ihre_ip:8000"
  ```
- Klicken Sie Build → Upload

### 3. Beratung durchführen
- Drücken Sie den Button auf ESP32
- Sprechen Sie in das Mikrofon
- Warten Sie auf Antwort

## Häufige Probleme

| Problem | Lösung |
|---------|--------|
| "Ports 80/443 in Gebrauch" | Ein anderes Programm nutzt sie. Schließen Sie Docker oder IIS |
| "Kann sich nicht mit Backend verbinden" | Überprüfen Sie, dass Backend läuft (`start.bat`) |
| "Kein Sound vom Lautsprecher" | Überprüfen Sie MAX98357A-Verbindungen |
| "Erste Ausführung langsam" | Normal - Herunterladen von KI-Komponenten (5-10 Min) |

## Sicherheitshinweis

⚠️ **AMEFA hilft aber ersetzt KEINE professionellen Ärzte.**

Im Notfall Ambulanz rufen: **112 oder Ihre lokale Notfallnummer.**

## Hilfe erhalten

1. Lesen Sie die Protokolle: `start.bat logs`
2. Überprüfen Sie die Dokumentation: `docs/`-Ordner
3. Öffnen Sie ein "Issue" auf GitHub, um Ihr Problem zu beschreiben
4. Kontaktieren Sie das technische Team Ihrer Institution

## Lizenz

AMEFA ist Open-Source-Software unter MIT-Lizenz.
Sie können es frei verwenden, ändern und verteilen.

## Nächster Schritt

Führen Sie nun aus:
```text
setup.bat   # Windows, nur einmal
start.bat   # Windows, Backend starten
```

Oder unter Linux/macOS:
```bash
bash setup.sh
bash start.sh
```

Und öffnen Sie in Ihrem Browser: **https://localhost/health**

Ihr System ist bereit! 🎉
