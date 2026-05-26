# AMEFA - Guida Utente per Principianti

Questa guida spiega AMEFA in modo semplice per persone non tecniche.
Se qualcosa sembra complicato, pensa ad AMEFA come a un sistema con 3 parti:

- un server centrale che pensa e risponde
- un firmware per la scheda ESP32 che cattura audio, immagini e riproduce le risposte
- un'app Android per usare il sistema da un telefono

Se vuoi la versione tecnica completa, consulta [README.it.md](README.it.md).

Se ti serve una guida semplice per il deploy e la produzione, consulta [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

Per dettagli avanzati di setup (variabili d'ambiente, CI/CD), consulta [SETUP.md](SETUP.md).

## 1. Cosa fa AMEFA

AMEFA aiuta a raccogliere informazioni tramite voce o immagine, inviarle al backend e restituire una risposta.
Il flusso base e:

1. Il dispositivo cattura audio o immagine.
2. Il backend elabora l'informazione.
3. Il sistema genera una risposta testuale o audio.
4. Se usi la scheda ESP32, l'altoparlante puo riprodurre la risposta.
5. Se usi l'app Android, puoi vedere il risultato a schermo e ascoltarlo.

## 2. Cosa ti serve prima di iniziare

### Per usare il backend

- Windows, Linux o macOS
- Docker Desktop se vuoi l'installazione piu semplice
- Python 3.9+ se preferisci eseguire il backend senza Docker
- Git per scaricare il progetto

### Per usare il firmware ESP32

- Una scheda ESP32 compatibile
- Un cavo USB dati
- Visual Studio Code con PlatformIO, oppure la CLI PlatformIO
- La rete Wi-Fi a cui si colleghera il dispositivo

### Per usare l'app Android

- Un telefono Android
- Android SDK e Java 17 se vuoi compilare l'APK
- Un cavo USB o ADB per installare l'app sul telefono

## 3. Installazione del backend

Il modo piu semplice per i principianti e usare Docker.

### Opzione consigliata: Docker

1. Installa Docker Desktop.
2. Apri un terminale nella cartella del progetto.
3. Esegui lo script di preparazione:

```powershell
scripts\setup.bat
```

4. Avvia il backend:

```powershell
start.bat
```

5. Apri il browser e verifica che il sistema risponda:

```text
https://localhost/health
```

Se tutto va bene, vedrai qualcosa di simile a:

```json
{"status":"ok"}
```

### Opzione avanzata: eseguire senza Docker

Questa opzione e utile se vuoi piu liberta di modifica del backend.

1. Crea l'ambiente virtuale Python.
2. Installa le dipendenze del backend.
3. Avvia FastAPI con Uvicorn.

Esempio su Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Opzionale (~500MB): solo per OCR avanzato con IA (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA funziona senza il pacchetto opzionale usando Tesseract OCR (incluso). Installa `requirements-optional.txt` solo se hai bisogno di riconoscimento testo con IA piu avanzato.

### Cosa fa ogni passo

- `setup.bat` prepara i file di configurazione base.
- `start.bat` avvia i container.
- `/health` serve a verificare che il backend sia attivo.

## 4. Configurazione base del backend

Prima di usare AMEFA, controlla il file `.env`.

I valori piu importanti sono:

- `JWT_SECRET`: protegge l'autenticazione.
- `JWT_EXPIRES_SECONDS`: durata dell'accesso.
- `CORS_ALLOWED_ORIGINS`: permette alla tua app o al browser di parlare con il backend.
- `RATE_LIMIT_PER_MINUTE`: limite di richieste.
- `STORAGE_PERSIST`: decide se i dati sono salvati solo in memoria o anche su disco.

Se non sai cosa inserire, usa i valori del file di esempio e cambia solo l'IP o il dominio della tua macchina.

## 5. Installazione e caricamento del firmware ESP32

Il firmware e il programma che vive nella scheda ESP32.
Fa tre cose principali:

- collega la scheda al Wi-Fi
- cattura audio o immagine
- invia l'informazione al backend e riproduce la risposta

### Passo 1: aprire la cartella corretta

Apri `esp32_firmware/` in Visual Studio Code o nel terminale.

### Passo 2: configurare rete e backend

Modifica [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) e completa:

- nome della rete Wi-Fi
- password Wi-Fi
- indirizzo del backend
- credenziali del dispositivo, se servono

### Passo 3: compilare il firmware

Se usi PlatformIO CLI, compila con:

```bash
pio run -e esp32s3
```

Se la scheda e una variante legacy, il progetto supporta anche l'ambiente `esp32cam`.

### Passo 4: caricare il firmware sulla scheda

Quando la compilazione termina, carica il firmware via USB:

```bash
pio run -e esp32s3 -t upload
```

### Passo 5: verificare che funzioni

Quando la scheda si avvia correttamente, di solito:

- si collega al Wi-Fi
- chiede un token al backend
- registra un breve campione audio
- invia la richiesta al backend
- riproduce la risposta se tutto va bene

### Cosa aspettarsi se tutto e andato bene

- il LED di stato smette di lampeggiare come un errore
- la console mostra messaggi di connessione riuscita
- il backend riceve richieste dalla scheda

## 6. Installazione dell'APK Android

L'app Android permette di usare AMEFA da un telefono.

### Passo 1: preparare l'ambiente

Su Windows, il modo piu semplice e usare lo script automatico:

```text
scripts\setup_android_tools.bat
```

Lo script aiuta a preparare Java, Android SDK e gli strumenti necessari.

### Passo 2: costruire l'APK

Quando l'ambiente e pronto, compila l'app:

```text
scripts\build_android_apk.bat
```

Su Linux o macOS usa:

```bash
bash scripts/build_android_apk.sh
```

### Passo 3: trovare l'APK generato

Il file di solito si trova qui:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Passo 4: installarlo sul telefono

Hai due opzioni semplici:

#### Opzione A: copiare il file sul telefono

1. Collega il telefono via USB.
2. Copia l'APK nella memoria del telefono.
3. Apri il file dall'app file manager.
4. Accetta l'installazione.

#### Opzione B: usare ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Passo 5: impostare l'indirizzo backend nell'app

Quando apri l'app:

1. Vai su Impostazioni.
2. Inserisci IP o dominio del backend.
3. Salva le modifiche.
4. Verifica che l'app possa connettersi.

## 7. Come usare AMEFA ogni giorno

### Se usi il backend nel browser

1. Avvia il backend.
2. Controlla `/health`.
3. Usa l'app o la scheda per inviare audio o immagine.

### Se usi la scheda ESP32

1. Accendi la scheda.
2. Aspetta che si connetta al Wi-Fi.
3. Parla vicino al microfono o avvia la cattura.
4. Aspetta la risposta in audio o tramite LED, a seconda della configurazione.

### Se usi Android

1. Apri l'app.
2. Controlla che il backend sia configurato.
3. Tocca la funzione audio o immagine.
4. Leggi o ascolta la risposta.

## 8. Problemi comuni e soluzione semplice

### Il backend non si apre

- Controlla che Docker sia attivo.
- Controlla che il container backend sia partito correttamente.
- Apri `https://localhost/health`.

### L'ESP32 non si connette

- Controlla nome e password Wi-Fi.
- Controlla l'indirizzo del backend.
- Ricompila il firmware se hai cambiato configurazione.

### L'app Android non si connette

- Controlla IP o dominio del backend.
- Assicurati che il telefono sia sulla rete giusta.
- Conferma che il backend sia in esecuzione.

### Dove chiedere aiuto

- Se il problema e tecnico, apri il README tecnico della tua lingua.
- Se ti servono solo i passi di deploy, apri [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
