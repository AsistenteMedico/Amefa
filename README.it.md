# AMEFA - Assistente Medico Familiare

## Cos'è AMEFA?

AMEFA è un sistema intelligente di consulenza medica composto da:
- 🖥️ **Backend**: server che elabora le consultazioni mediche (eseguito su PC/server)
- 📱 **Dispositivo client**: ESP32 (hardware) o telefono Android (app)
- 📡 **Connessione**: comunicano tramite WiFi locale o con server remoto (VPN/Internet sicuro)

⚠️ **Nota importante su internet** :
- **Configurazione iniziale (prima volta)**: SÌ, richiede internet per scaricare Docker, modelli IA, ecc.
- **Uso quotidiano in rete locale**: NO, internet esterno non richiesto.
- **Uso quotidiano con server remoto**: SÌ, richiede internet o VPN tra client e backend.

Puoi:
- 🗣️ **Parlare** dei tuoi sintomi
- 📸 **Fotografare** condizioni della pelle, farmaci o ricette
- 👂 **Ascoltare** le raccomandazioni mediche

Tutto **privato, sicuro e in rete locale**.

## Caratteristiche

✅ **Consulenza vocale** - Parla naturalmente  
✅ **Consulenza per immagini** - Mostra i tuoi sintomi  
✅ **Risposta vocale** - Ascolta le raccomandazioni  
✅ **Privato** - I tuoi dati viaggiano su rete controllata (LAN/VPN/HTTPS)  
✅ **Topologia flessibile** - Backend locale o backend remoto
✅ **Disponibile 24/7** - Sempre pronto mentre il backend è in esecuzione  

## Installazione Rapida (Senza Esperienza Tecnica)

### Su Windows

1. **Scarica il progetto**
   - Chiedi `AMEFA.zip` al tuo contatto tecnico
   - O scarica da GitHub come ZIP

2. **Estrai sul tuo PC**
   - Clic destro → Estrai tutto
   - Scegli una cartella (es: `C:\AMEFA`)

3. **Avvia l'installazione**
   - Apri la cartella estratta
   - Trova la cartella `scripts`
   - Fai doppio clic su `setup.bat`
   - Aspetta che finisca

4. **Avvia il sistema**
   - Fai doppio clic su `start.bat`
   - Aspetta 1-2 minuti

5. **Verifica che funzioni**
   - Apri il browser: `https://localhost/health`
   - Se vedi `{"status":"ok"}`, va bene ✅

### Su Linux/macOS

```bash
# Scarica
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Installa
bash scripts/setup.sh

# Avvia
bash scripts/start.sh
```

## Strumenti di Uso Quotidiano

**Su Windows, questi sono i tuoi strumenti principali:**

| File | Funzione |
|------|----------|
| `start.bat` | Avvia il sistema |
| `stop_backend.bat` | Ferma il sistema |
| `restart_backend.bat` | Riavvia se qualcosa fallisce |
| `start.bat logs` | Vedi cosa succede |

Semplicemente **fai doppio clic** su quelli di cui hai bisogno.

## Installa su Android (Opzionale)

### Cos'è un APK?
Un **APK** è il file di installazione per le app Android (come .exe su Windows).
Contiene l'applicazione completa: codice, immagini e configurazione.

### Come Funziona l'App

**Selezione Modalità :**
- 🎤 **Modalità Audio** : Premi registra → parla 4 secondi → ottieni risposta
- 🖼️ **Modalità Immagine** : Seleziona foto → fai domanda → invia

**Flusso Connessione :**
1. Connettiti al WiFi dove è in esecuzione il backend
2. L'app invia la consultazione (audio/immagine) al backend
3. Il backend elabora e restituisce la risposta
4. L'app visualizza la risposta testuale
5. Facoltativo: Riproduci risposta come audio (TTS)

### ⚠️ CRITICO: Configura Indirizzo Backend

L'app ora include una schermata Settings, quindi non serve modificare il codice.

1. Apri AMEFA sul telefono.
2. Tocca **Settings**.
3. Configura host, porta, HTTPS e durata registrazione.
4. Tocca **Save Settings**.

Se non è ancora configurato nulla, l'app usa il default: `http://10.0.2.2:8000/`.

### Opzione 1: Build Automatica (Consigliata)

AMEFA include uno script per generare automaticamente l'APK:

```bash
# Dalla cartella root del progetto:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

L'APK apparirà in:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Prerequisiti:**
- Java 17 installato
- Android SDK scaricato
- (Lo script scarica il resto automaticamente)

### Opzione 2: Build Manuale (Se lo script fallisce)

Se lo script non funziona, compila manualmente:

**Su Windows:**
```bash
cd android_client
gradlew.bat assembleDebug
```

**Su Linux/macOS:**
```bash
cd android_client
./gradlew assembleDebug

Posizione APK:
```
app/build/outputs/apk/debug/app-debug.apk
```

**Risoluzione dei problemi:**
- **"sdkmanager not found"**: Scarica Android SDK da https://developer.android.com/studio/command-line
- **"java not found"**: Installa JDK 17 da https://adoptium.net/
- **Gradle lento**: Normale nella prima compilazione (5-10 minuti)

### Installazione su Telefono

**Metodo 1: Via Android Debug Bridge**
```bash
# Collega il telefono via USB in modalità sviluppatore
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Metodo 2: Manuale (Più semplice)**
1. Copia `app-debug.apk` sul tuo telefono
2. Apri l'app File sul telefono
3. Trova e tocca il file APK
4. Conferma l'installazione
5. Concedi i permessi richiesti

**Nota:** Il tuo telefono potrebbe avvertire su fonti sconosciute.
Vai a Impostazioni > Sicurezza e abilita "App sconosciute".

## Installazione Rapida - Solo 2 Passaggi!

### Su Windows - Ancora Più Facile!

**Passaggio 1: Installare tutto** (solo una volta)

Apri la cartella del progetto e trova:
- File: `setup.bat`
- Doppio clic per eseguire

Installa automaticamente:
- ✅ Python 3.9+
- ✅ Docker Desktop
- ✅ Git Bash
- ✅ Java 17 (per sviluppo Android)
- ✅ Ambiente virtuale (.venv)
- ✅ File di configurazione (.env)

**Passaggio 2: Avviare il sistema**

Trova il file:
- File: `start.bat`
- Doppio clic per eseguire

Fatto! Backend disponibile a: `https://localhost`

### Su Linux/macOS

**Passaggio 1: Installare tutto** (solo una volta)
```bash
bash setup.sh
```

**Passaggio 2: Avviare il sistema**
```bash
bash start.sh
```

Fatto! Backend disponibile a: `https://localhost`

## Comandi di Uso Quotidiano

**Windows (doppio clic o terminale):**
- `start.bat` - Avvia il backend
- Oppure da terminale:
   ```
   start.bat down    - Arresta il sistema
   start.bat restart - Riavvia il sistema
   start.bat logs    - Visualizza log in tempo reale
   ```

**Linux/macOS:**
```bash
bash start.sh logs    # Visualizza log in tempo reale
bash start.sh down    # Arresta il sistema
bash start.sh restart # Riavvia il sistema
```

### Usare l'app

1. Apri AMEFA sul tuo telefono
2. Scegli modalità: **Audio** (microfono) o **Immagine** (foto)
3. **Audio**: Premi "Record" → parla 4 secondi
4. **Immagine**: Seleziona foto → fai domanda → invia
5. Aspetta risposta sullo schermo
6. Opzionalmente ascolta via audio (tocca icona altoparlante)

## Configurazione Hardware (Opzionale)

Se vuoi usare il dispositivo fisico:

### Componenti Necessari
- 1x ESP32-S3 (scheda principale)
- 1x Microfono INMP441 (registrazione vocale)
- 1x Amplificatore MAX98357A (risposte audio)
- 1x Altoparlante 3W (uscita audio)
- 1x Fotocamera OV2640 (opzionale, per foto)

### Schema di Cablaggio

**Microfono INMP441:**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Amplificatore MAX98357A:**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Altoparlante → SPK+ e SPK- del MAX98357A
```

## Primo Test Completo

### 1. Backend funziona
```bash
curl -k https://localhost/health
# Dovrebbe rispondere: {"status":"ok"}
```

### 2. Collega ESP32 (se ne hai uno)
- Collega ESP32 via USB
- Apri la cartella `esp32_firmware`
- Installa l'estensione PlatformIO in VS Code
- Modifica `esp32_firmware/include/user_config.h`:
  ```c
  #define WIFI_SSID "tuo_wifi"
  #define WIFI_PASSWORD "tua_password"
  #define BACKEND_BASE_URL "https://tuo_ip:8000"
  ```
- Fai clic Build → Upload

### 3. Fai una consulenza
- Premi il pulsante su ESP32
- Parla vicino al microfono
- Aspetta la risposta

## Problemi Comuni

| Problema | Soluzione |
|----------|-----------|
| "Porte 80/443 in uso" | Un altro programma le usa. Chiudi Docker o IIS |
| "Impossibile connettersi al backend" | Verifica che il backend sia in esecuzione (`start.bat`) |
| "Nessun suono dall'altoparlante" | Controlla le connessioni MAX98357A |
| "Primo avvio lento" | Normale - scaricamento componenti IA (5-10 min) |

## Avviso di Sicurezza

⚠️ **AMEFA aiuta ma NON sostituisce medici professionisti.**

In caso di emergenza, chiama l'ambulanza: **118 o il tuo numero di emergenza locale.**

## Ottenere Aiuto

1. Leggi i log: `start.bat logs`
2. Controlla la documentazione: cartella `docs/`
3. Apri un "Issue" su GitHub descrivendo il tuo problema
4. Contatta il team tecnico della tua istituzione

## Licenza

AMEFA è software open-source sotto licenza MIT.
Puoi usarlo, modificarlo e distribuirlo liberamente.

## Passo Successivo

Ora esegui:
```text
setup.bat   # Windows, una sola volta
start.bat   # Windows, avvia il backend
```

Oppure su Linux/macOS:
```bash
bash setup.sh
bash start.sh
```

E apri nel tuo browser: **https://localhost/health**

Il tuo sistema è pronto! 🎉
