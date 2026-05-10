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
   - Doppelklicken Sie auf `run_backend.bat`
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
bash scripts/run_backend.sh
```

## Tägliche Verwendungswerkzeuge

**Auf Windows sind dies Ihre Hauptwerkzeuge:**

| Datei | Funktion |
|-------|----------|
| `run_backend.bat` | System starten |
| `stop_backend.bat` | System stoppen |
| `restart_backend.bat` | Neustart bei Fehlern |
| `view_logs.bat` | Sehen Sie was passiert |

Einfach **doppelklicken** auf die, die Sie benötigen.

## Auf Android installieren (Optional)

AMEFA enthält eine Android-App zum Konsultieren von Ihrem Telefon:

```bash
# Aus dem Projekt-Root-Ordner:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

Die APK erscheint in:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

Installieren Sie es dann auf Ihrem Telefon.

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
| "Kann sich nicht mit Backend verbinden" | Überprüfen Sie, dass Backend läuft (`run_backend.bat`) |
| "Kein Sound vom Lautsprecher" | Überprüfen Sie MAX98357A-Verbindungen |
| "Erste Ausführung langsam" | Normal - Herunterladen von KI-Komponenten (5-10 Min) |

## Sicherheitshinweis

⚠️ **AMEFA hilft aber ersetzt KEINE professionellen Ärzte.**

Im Notfall Ambulanz rufen: **112 oder Ihre lokale Notfallnummer.**

## Hilfe erhalten

1. Lesen Sie die Protokolle: `view_logs.bat`
2. Überprüfen Sie die Dokumentation: `docs/`-Ordner
3. Öffnen Sie ein "Issue" auf GitHub, um Ihr Problem zu beschreiben
4. Kontaktieren Sie das technische Team Ihrer Institution

## Lizenz

AMEFA ist Open-Source-Software unter MIT-Lizenz.
Sie können es frei verwenden, ändern und verteilen.

## Nächster Schritt

Führen Sie nun aus:
```bash
scripts/run_backend.bat    # Windows
scripts/run_backend.sh     # Linux/macOS
```

Und öffnen Sie in Ihrem Browser: **https://localhost/health**

Ihr System ist bereit! 🎉
