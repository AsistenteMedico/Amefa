# AMEFA - Benutzerhandbuch fur Anfanger

Diese Anleitung erklart AMEFA in einfachen Worten fur nicht-technische Personen.
Wenn etwas kompliziert klingt, stelle dir AMEFA als ein System mit 3 Teilen vor:

- einen zentralen Server, der denkt und antwortet
- eine Firmware fur das ESP32-Board, die Audio und Bilder erfasst und Antworten wiedergibt
- eine Android-App, um das System vom Telefon aus zu nutzen

Wenn du die vollstandige technische Version willst, siehe [README.de.md](README.de.md).

Wenn du eine einfache Anleitung fur Deployment und Produktion brauchst, siehe [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

Fur erweiterte Setup-Details (Umgebungsvariablen, CI/CD), siehe [SETUP.md](SETUP.md).

## 1. Was AMEFA macht

AMEFA hilft dabei, Informationen per Sprache oder Bild zu erfassen, an das Backend zu senden und eine Antwort zuruckzugeben.
Der Grundablauf ist:

1. Das Gerat erfasst Audio oder ein Bild.
2. Das Backend verarbeitet die Information.
3. Das System erzeugt eine Text- oder Audioantwort.
4. Wenn du das ESP32-Board nutzt, kann der Lautsprecher die Antwort abspielen.
5. Wenn du die Android-App nutzt, kannst du das Ergebnis auf dem Bildschirm sehen und horen.

## 2. Was du vor dem Start brauchst

### Fur das Backend

- Windows, Linux oder macOS
- Docker Desktop, wenn du die einfachste Installation willst
- Python 3.9+, wenn du das Backend ohne Docker ausfuhren mochtest
- Git, um das Projekt herunterzuladen

### Fur die ESP32-Firmware

- Ein kompatibles ESP32-Board
- Ein USB-Datenkabel
- Visual Studio Code mit PlatformIO oder die PlatformIO CLI
- Das WLAN, mit dem sich das Gerat verbinden wird

### Fur die Android-App

- Ein Android-Telefon
- Android SDK und Java 17, wenn du die APK bauen willst
- Ein USB-Kabel oder ADB, um die App zu installieren

## 3. Backend installieren

Der einfachste Weg fur Anfanger ist Docker.

### Empfohlene Option: Docker

1. Installiere Docker Desktop.
2. Offne ein Terminal im Projektordner.
3. Fuhre das Setup-Skript aus:

```powershell
scripts\setup.bat
```

4. Starte das Backend:

```powershell
start.bat
```

5. Offne den Browser und prufe, ob das System antwortet:

```text
https://localhost/health
```

Wenn alles in Ordnung ist, solltest du etwas ahnliches sehen:

```json
{"status":"ok"}
```

### Erweiterte Option: ohne Docker ausfuhren

Diese Option ist nutzlich, wenn du das Backend freier andern mochtest.

1. Erstelle die Python-virtuelle Umgebung.
2. Installiere die Backend-Abhangigkeiten.
3. Starte FastAPI mit Uvicorn.

Beispiel unter Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Optional (~500MB): nur fuer erweiterte KI-OCR (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA funktioniert ohne das optionale Paket mit Tesseract OCR (enthalten). Installieren Sie `requirements-optional.txt` nur, wenn Sie eine erweiterte KI-basierte Texterkennung benoetigen.

### Was jeder Schritt macht

- `setup.bat` bereitet grundlegende Konfigurationsdateien vor.
- `start.bat` startet die Container.
- `/health` pruft, ob das Backend lebt.

## 4. Grundkonfiguration des Backends

Vor der Nutzung von AMEFA solltest du die Datei `.env` ansehen.

Die wichtigsten Werte sind:

- `JWT_SECRET`: schutzt die Authentifizierung.
- `JWT_EXPIRES_SECONDS`: wie lange der Zugriff gilt.
- `CORS_ALLOWED_ORIGINS`: erlaubt deiner App oder deinem Browser die Kommunikation mit dem Backend.
- `RATE_LIMIT_PER_MINUTE`: Anfragegrenze.
- `STORAGE_PERSIST`: bestimmt, ob Daten nur im Speicher oder auch auf der Festplatte gespeichert werden.

Wenn du unsicher bist, nutze die Werte aus der Beispieldatei und andere nur die IP oder Domain deines Rechners.

## 5. ESP32-Firmware installieren und laden

Die Firmware ist das Programm, das auf dem ESP32-Board lauft.
Es macht drei Hauptdinge:

- verbindet das Board mit WLAN
- erfasst Audio oder Bild
- sendet die Information an das Backend und spielt die Antwort ab

### Schritt 1: den richtigen Ordner offnen

Offne `esp32_firmware/` in Visual Studio Code oder im Terminal.

### Schritt 2: Netzwerk und Backend konfigurieren

Bearbeite [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) und trage ein:

- deinen WLAN-Namen
- dein WLAN-Passwort
- die Backend-Adresse
- Geratezugangsdaten, falls notig

### Schritt 3: Firmware bauen

Wenn du die PlatformIO CLI nutzt, baue mit:

```bash
pio run -e esp32s3
```

Fur legacy-Varianten unterstutzt das Projekt auch die Umgebung `esp32cam`.

### Schritt 4: Firmware auf das Board laden

Wenn der Build fertig ist, lade die Firmware per USB hoch:

```bash
pio run -e esp32s3 -t upload
```

### Schritt 5: Prufen, ob es funktioniert

Wenn das Board korrekt startet, macht es normalerweise Folgendes:

- verbindet sich mit WLAN
- fordert ein Token vom Backend an
- nimmt einen kurzen Audioausschnitt auf
- sendet die Anfrage an das Backend
- spielt die Antwort ab, wenn alles gut ist

### Was du erwarten solltest, wenn alles geklappt hat

- die Status-LED blinkt nicht mehr wie bei einem Fehler
- die Konsole zeigt Erfolgsmeldungen zur Verbindung
- das Backend erhalt Anfragen vom Board

## 6. Android-APK installieren

Die Android-App erlaubt die Nutzung von AMEFA auf dem Telefon.

### Schritt 1: Umgebung vorbereiten

Unter Windows ist der einfachste Weg das automatische Skript:

```text
scripts\setup_android_tools.bat
```

Das Skript hilft dabei, Java, Android SDK und die notwendigen Werkzeuge vorzubereiten.

### Schritt 2: APK bauen

Wenn die Umgebung bereit ist, baue die App:

```text
scripts\build_android_apk.bat
```

Unter Linux oder macOS verwende:

```bash
bash scripts/build_android_apk.sh
```

### Schritt 3: die erzeugte APK finden

Die Datei liegt normalerweise hier:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Schritt 4: auf dem Telefon installieren

Es gibt zwei einfache Moglichkeiten:

#### Option A: Datei auf das Telefon kopieren

1. Verbinde das Telefon per USB.
2. Kopiere die APK in den Speicher des Telefons.
3. Offne die Datei mit einer Dateimanager-App.
4. Bestatige die Installation.

#### Option B: ADB verwenden

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Schritt 5: Backend-Adresse in der App setzen

Wenn du die App offnest:

1. Gehe zu Einstellungen.
2. Gib die IP oder Domain des Backends ein.
3. Speichere die Anderungen.
4. Prufe, ob die App sich verbinden kann.

## 7. So nutzt du AMEFA im Alltag

### Wenn du das Backend im Browser nutzt

1. Starte das Backend.
2. Prufe `/health`.
3. Nutze die App oder das Board, um Audio oder Bild zu senden.

### Wenn du das ESP32-Board nutzt

1. Schalte das Board ein.
2. Warte, bis es sich mit WLAN verbindet.
3. Sprich nah an das Mikrofon oder starte die Aufnahme.
4. Warte auf die Antwort per Audio oder LED, je nach Konfiguration.

### Wenn du Android nutzt

1. Offne die App.
2. Prufe, ob das Backend konfiguriert ist.
3. Tippe auf Audio oder Bild.
4. Lies oder hore die Antwort.

## 8. Haufige Probleme und einfache Losung

### Das Backend startet nicht

- Prufe, ob Docker lauft.
- Prufe, ob der Backend-Container korrekt gestartet wurde.
- Offne `https://localhost/health`.

### Das ESP32 verbindet sich nicht

- Prufe WLAN-Name und Passwort.
- Prufe die Backend-Adresse.
- Baue die Firmware neu, wenn du die Konfiguration geandert hast.

### Die Android-App verbindet sich nicht

- Prufe IP oder Domain des Backends.
- Stelle sicher, dass das Telefon im richtigen Netz ist.
- Bestatige, dass das Backend lauft.

### Wo du Hilfe bekommst

- Wenn das Problem technisch ist, offne das technische README deiner Sprache.
- Wenn du nur die Deploy-Schritte brauchst, offne [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
