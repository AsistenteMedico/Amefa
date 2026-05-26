# AMEFA - Guide Utilisateur pour Debutants

Cette guide explique AMEFA en termes simples pour des personnes non techniques.
Si quelque chose semble complexe, imagine AMEFA comme un systeme avec 3 parties:

- un serveur central qui pense et repond
- un firmware pour la carte ESP32 qui capture le son, les images et joue les reponses
- une application Android pour utiliser le systeme depuis un telephone

Si tu veux la version technique complete, consulte [README.fr.md](README.fr.md).

Si tu dois suivre une guide simple pour le deploiement et la production, consulte [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

Pour les details avances (variables d'environnement, CI/CD), consulte [SETUP.md](SETUP.md).

## 1. Ce que fait AMEFA

AMEFA aide a capturer des informations par voix ou image, a les envoyer au backend et a renvoyer une reponse.
Le flux de base est:

1. Le dispositif capture de l'audio ou une image.
2. Le backend traite l'information.
3. Le systeme genere une reponse texte ou audio.
4. Si tu utilises la carte ESP32, le haut-parleur peut jouer la reponse.
5. Si tu utilises l'application Android, tu peux voir le resultat a l'ecran et l'entendre.

## 2. Ce qu'il faut avant de commencer

### Pour utiliser le backend

- Windows, Linux ou macOS
- Docker Desktop si tu veux l'installation la plus simple
- Python 3.9+ si tu preferes executer le backend sans Docker
- Git pour telecharger le projet

### Pour utiliser le firmware ESP32

- Une carte ESP32 compatible
- Un cable USB de donnees
- Visual Studio Code avec PlatformIO, ou la CLI PlatformIO
- Le reseau Wi-Fi auquel le dispositif se connectera

### Pour utiliser l'application Android

- Un telephone Android
- Android SDK et Java 17 si tu veux compiler le APK
- Un cable USB ou ADB pour installer l'application

## 3. Installation du backend

La methode la plus simple pour debutants est Docker.

### Option recommandee: Docker

1. Installe Docker Desktop.
2. Ouvre un terminal dans le dossier du projet.
3. Execute le script de preparation:

```powershell
scripts\setup.bat
```

4. Demarre le backend:

```powershell
start.bat
```

5. Ouvre le navigateur et verifie que le systeme repond:

```text
https://localhost/health
```

Si tout va bien, tu verras quelque chose comme:

```json
{"status":"ok"}
```

### Option avancee: executer sans Docker

Cette option est utile si tu veux plus de liberte pour modifier le backend.

1. Cree l'environnement virtuel Python.
2. Installe les dependances du backend.
3. Demarre FastAPI avec Uvicorn.

Exemple sous Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Optionnel (~500 Mo) : uniquement pour OCR avance par IA (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA fonctionne sans le paquet optionnel grace a Tesseract OCR (inclus). N'installez `requirements-optional.txt` que si vous avez besoin d'une reconnaissance de texte par IA plus avancee.

### Ce que fait chaque etape

- `setup.bat` prepare les fichiers de configuration basiques.
- `start.bat` demarre les conteneurs.
- `/health` verifie que le backend est actif.

## 4. Configuration basique du backend

Avant d'utiliser AMEFA, verifie le fichier `.env`.

Les valeurs les plus importantes sont:

- `JWT_SECRET`: protege l'authentification.
- `JWT_EXPIRES_SECONDS`: duree de validite de l'acces.
- `CORS_ALLOWED_ORIGINS`: permet a ton application ou navigateur de parler au backend.
- `RATE_LIMIT_PER_MINUTE`: limite de requetes.
- `STORAGE_PERSIST`: decide si les donnees sont stockees seulement en memoire ou aussi sur disque.

Si tu ne sais pas quoi mettre, utilise les valeurs du fichier exemple et change seulement l'IP ou le domaine de ta machine.

## 5. Installation et chargement du firmware ESP32

Le firmware est le programme qui vit dans la carte ESP32.
Il fait trois choses principales:

- connecte la carte au Wi-Fi
- capture l'audio ou l'image
- envoie l'information au backend et joue la reponse

### Etape 1: ouvrir le bon dossier

Ouvre `esp32_firmware/` dans Visual Studio Code ou dans ton terminal.

### Etape 2: configurer ton reseau et le backend

Modifie [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) et renseigne:

- le nom du reseau Wi-Fi
- le mot de passe Wi-Fi
- l'adresse du backend
- les credentiels du dispositif, si besoin

### Etape 3: compiler le firmware

Si tu utilises PlatformIO CLI, compile avec:

```bash
pio run -e esp32s3
```

Si ta carte est une variante legacy, le projet prend aussi en charge l'environnement `esp32cam`.

### Etape 4: televerser le firmware sur la carte

Quand la compilation est terminee, televerse le firmware par USB:

```bash
pio run -e esp32s3 -t upload
```

### Etape 5: verifier que ca fonctionne

Quand la carte demarre correctement, elle fait generalement ceci:

- se connecte au Wi-Fi
- demande un token au backend
- enregistre un court echantillon audio
- envoie la requete au backend
- joue la reponse si tout va bien

### Ce que tu dois attendre si tout a reussi

- la LED d'etat ne clignote plus comme une erreur
- la console montre des messages de connexion reussie
- le backend recoit des requetes de la carte

## 6. Installation de l'APK Android

L'application Android permet d'utiliser AMEFA depuis un telephone.

### Etape 1: preparer l'environnement

Sous Windows, la methode la plus simple est d'utiliser le script automatique:

```text
scripts\setup_android_tools.bat
```

Ce script aide a preparer Java, Android SDK et les outils necessaires.

### Etape 2: construire l'APK

Quand l'environnement est pret, compile l'application:

```text
scripts\build_android_apk.bat
```

Sous Linux ou macOS, utilise:

```bash
bash scripts/build_android_apk.sh
```

### Etape 3: localiser l'APK genere

Le fichier se trouve en general ici:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Etape 4: l'installer sur le telephone

Tu as deux options simples:

#### Option A: copier le fichier sur le telephone

1. Connecte le telephone en USB.
2. Copie l'APK dans le stockage du telephone.
3. Ouvre le fichier depuis l'application de fichiers.
4. Accepte l'installation.

#### Option B: utiliser ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Etape 5: regler l'adresse du backend dans l'application

Quand tu ouvres l'application:

1. Va dans Parametres.
2. Saisis l'IP ou le domaine du backend.
3. Enregistre les changements.
4. Verifie que l'application peut se connecter.

## 7. Utilisation quotidienne d'AMEFA

### Si tu utilises le backend dans un navigateur

1. Demarre le backend.
2. Verifie `/health`.
3. Utilise l'application ou la carte pour envoyer audio ou image.

### Si tu utilises la carte ESP32

1. Allume la carte.
2. Attends la connexion Wi-Fi.
3. Parle pres du micro ou lance la capture.
4. Attends la reponse en audio ou par LED, selon la configuration.

### Si tu utilises Android

1. Ouvre l'application.
2. Verifie que le backend est configure.
3. Appuie sur la fonction audio ou image.
4. Lis ou ecoute la reponse.

## 8. Problemes courants et solution simple

### Le backend ne s'ouvre pas

- Verifie que Docker fonctionne.
- Verifie que le conteneur backend a demarre correctement.
- Ouvre `https://localhost/health`.

### L'ESP32 ne se connecte pas

- Verifie le nom et le mot de passe Wi-Fi.
- Verifie l'adresse du backend.
- Recompile le firmware si tu as change la configuration.

### L'application Android ne se connecte pas

- Verifie l'IP ou le domaine du backend.
- Assure-toi que le telephone est sur le bon reseau.
- Confirme que le backend fonctionne.

### Ou demander de l'aide

- Si le probleme est technique, ouvre le README technique de ta langue.
- Si tu as seulement besoin des etapes de deploiement, ouvre [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
