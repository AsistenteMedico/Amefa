# AMEFA - Assistant Médical Familial

## Qu'est-ce qu'AMEFA ?

AMEFA est un système de consultation médicale intelligent composé de :
- 🖥️ **Backend** : serveur qui traite les consultations (s'exécute sur PC/serveur)
- 📱 **Appareil client** : ESP32 (matériel) ou téléphone Android (application)
- 📡 **Connexion** : communiquent via WiFi local ou avec un serveur distant (VPN/Internet sécurisé)

⚠️ **Note importante sur internet** :
- **Configuration initiale (première fois)** : OUI, requiert internet pour télécharger Docker, modèles IA, etc.
- **Utilisation quotidienne en réseau local** : NON, internet externe non requis.
- **Utilisation quotidienne avec serveur distant** : OUI, internet ou VPN requis entre client et backend.

Vous pouvez :
- 🗣️ **Parler** de vos symptômes
- 📸 **Photographier** des conditions de peau, médicaments ou prescriptions
- 👂 **Écouter** les recommandations médicales

Tout **privé, sécurisé et en réseau local**.

## Fonctionnalités

✅ **Consultation par voix** - Parlez naturellement  
✅ **Consultation par image** - Montrez vos symptômes  
✅ **Réponse vocale** - Écoutez les recommandations  
✅ **Privé** - Vos données circulent sur un réseau contrôlé (LAN/VPN/HTTPS)  
✅ **Topologie flexible** - Backend local ou backend distant
✅ **Disponible 24h/24** - Toujours prêt quand le backend fonctionne  

## Installation Rapide (Sans Expérience Technique)

### Sur Windows

1. **Télécharger le projet**
   - Demandez `AMEFA.zip` à votre contact technique
   - Ou téléchargez de GitHub en ZIP

2. **Extraire sur votre PC**
   - Clic droit → Extraire tout
   - Choisissez un dossier (ex : `C:\AMEFA`)

3. **Lancer l'installation**
   - Ouvrez le dossier extrait
   - Trouvez le dossier `scripts`
   - Double-cliquez `setup.bat`
   - Attendez la fin

4. **Démarrer le système**
   - Double-cliquez `start.bat`
   - Attendez 1-2 minutes

5. **Vérifier que ça marche**
   - Ouvrez un navigateur : `https://localhost/health`
   - Si vous voyez `{"status":"ok"}`, c'est bon ✅

### Sur Linux/macOS

```bash
# Télécharger
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Installer
bash scripts/setup.sh

# Lancer
bash scripts/start.sh
```

## Outils d'Utilisation Quotidienne

**Sur Windows, voici vos outils principaux :**

| Fichier | Fonction |
|---------|----------|
| `start.bat` | Démarrer le système |
| `stop_backend.bat` | Arrêter le système |
| `restart_backend.bat` | Redémarrer si problème |
| `start.bat logs` | Voir ce qui se passe |

Simplement **double-cliquez** sur ceux dont vous avez besoin.

## Installer sur Android (Optionnel)

### Qu'est-ce qu'un APK ?
Un **APK** est le fichier d'installation pour les applications Android (comme .exe sur Windows).
Il contient l'application complète : code, images et configuration.

### Comment Fonctionne l'Application

**Sélection du Mode :**
- 🎤 **Mode Audio** : Appuyez sur enregistrer → parlez 4 secondes → obtenez réponse
- 🖼️ **Mode Image** : Sélectionnez photo → posez question → soumettez

**Flux de Connexion :**
1. Connectez-vous au WiFi où le backend s'exécute
2. L'application envoie la consultation (audio/image) au backend
3. Le backend traite et renvoie la réponse
4. L'application affiche la réponse textuelle
5. Optionnel : Lire la réponse en audio (TTS)

### ⚠️ CRITIQUE : Configurez l'Adresse du Backend

L'application inclut maintenant un écran de paramètres, donc aucune modification du code n'est nécessaire.

1. Ouvrez AMEFA sur votre téléphone.
2. Appuyez sur **Settings**.
3. Configurez l'hôte, le port, HTTPS et la durée d'enregistrement.
4. Appuyez sur **Save Settings**.

Si rien n'est encore configuré, l'application utilise l'adresse par défaut : `http://10.0.2.2:8000/`.

### Option 1 : Build Automatique (Recommandé)

AMEFA inclut un script pour générer automatiquement l'APK :

```bash
# Depuis le dossier racine du projet :
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

L'APK apparaîtra dans :
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Prérequis :**
- Java 17 installé
- Android SDK téléchargé
- (Le script télécharge le reste automatiquement)

### Option 2 : Build Manuel (Si le script échoue)

Si le script ne fonctionne pas, compilez manuellement :

**Sur Windows :**
```bash
cd android_client
gradlew.bat assembleDebug
```

**Sur Linux/macOS :**
```bash
cd android_client
./gradlew assembleDebug
```

Emplacement de l'APK :
```
app/build/outputs/apk/debug/app-debug.apk
```

**Dépannage :**
- **"sdkmanager not found"**: Téléchargez Android SDK depuis https://developer.android.com/studio/command-line
- **"java not found"**: Installez JDK 17 depuis https://adoptium.net/
- **Gradle lent**: Normal à la première compilation (5-10 minutes)

### Installation sur Téléphone

**Méthode 1 : Via Android Debug Bridge**
```bash
# Connectez le téléphone via USB en mode développeur
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Méthode 2 : Manuelle (Plus simple)**
1. Copiez `app-debug.apk` sur votre téléphone
2. Ouvrez l'application Fichiers sur le téléphone
3. Trouvez et appuyez sur le fichier APK
4. Confirmez l'installation
5. Autorisez les permissions demandées

**Remarque :** Votre téléphone peut avertir sur les sources inconnues.
Allez à Paramètres > Sécurité et activez "Applications inconnues".

## Installation Rapide - Seulement 2 Étapes!

### Sous Windows - Encore Plus Simple!

**Étape 1: Tout installer** (une seule fois)

Ouvrez le dossier du projet et trouvez:
- Fichier: `setup.bat`
- Double-clic pour exécuter

Installe automatiquement:
- ✅ Python 3.9+
- ✅ Docker Desktop
- ✅ Git Bash
- ✅ Java 17 (pour le développement Android)
- ✅ Environnement virtuel (.venv)
- ✅ Fichier de configuration (.env)

**Étape 2: Démarrer le système**

Trouvez le fichier:
- Fichier: `start.bat`
- Double-clic pour exécuter

Voilà! Backend disponible à: `https://localhost`

### Sous Linux/macOS

**Étape 1: Tout installer** (une seule fois)
```bash
bash setup.sh
```

**Étape 2: Démarrer le système**
```bash
bash start.sh
```

Voilà! Backend disponible à: `https://localhost`

## Commandes d'Utilisation Quotidienne

**Windows (double-clic ou terminal):**
- `start.bat` - Démarrer le backend
- Ou depuis terminal:
   ```
   start.bat down    - Arrêter le système
   start.bat restart - Redémarrer le système
   start.bat logs    - Afficher les logs en direct
   ```

**Linux/macOS:**
```bash
bash start.sh logs    # Afficher les logs en direct
bash start.sh down    # Arrêter le système
bash start.sh restart # Redémarrer le système
```

### Utiliser l'application

1. Ouvrez AMEFA sur votre téléphone
2. Choisissez le mode: **Audio** (microphone) ou **Image** (photo)
3. **Audio**: Appuyez sur "Record" → parlez 4 secondes
4. **Image**: Sélectionnez photo → posez question → envoyez
5. Attendez la réponse à l'écran
6. Écoutez optionnellement via audio (appuyez sur l'icône haut-parleur)


Si vous voulez utiliser l'appareil physique :

### Composants Nécessaires
- 1x ESP32-S3 (carte principale)
- 1x Microphone INMP441 (enregistrement vocal)
- 1x Amplificateur MAX98357A (réponses audio)
- 1x Haut-parleur 3W (sortie audio)
- 1x Caméra OV2640 (optionnelle, pour photos)

### Schéma de Câblage

**Microphone INMP441 :**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Amplificateur MAX98357A :**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Haut-parleur → SPK+ et SPK- du MAX98357A
```

## Premier Test Complet

### 1. Backend fonctionne
```bash
curl -k https://localhost/health
# Doit répondre : {"status":"ok"}
```

### 2. Connecter ESP32 (si vous en avez un)
- Connectez ESP32 via USB
- Installez l'extension PlatformIO dans VS Code
- Éditez `esp32_firmware/include/user_config.h` :
  ```c
  #define WIFI_SSID "votre_wifi"
  #define WIFI_PASSWORD "votre_motdepasse"
  #define BACKEND_BASE_URL "https://votre_ip:8000"
  ```
- Cliquez Build → Upload

### 3. Faire une consultation
- Appuyez sur le bouton ESP32
- Parlez près du microphone
- Attendez la réponse

## Problèmes Courants

| Problème | Solution |
|----------|----------|
| "Ports 80/443 utilisés" | Un autre programme les utilise. Fermez Docker ou IIS |
| "Impossible de se connecter au backend" | Vérifiez que le backend tourne (`start.bat`) |
| "Pas de son du haut-parleur" | Vérifiez les connexions MAX98357A |
| "Première exécution lente" | Normal - téléchargement des composants IA (5-10 min) |

## Avertissement de Sécurité

⚠️ **AMEFA aide mais ne remplace PAS les médecins professionnels.**

En cas d'urgence, appelez l'ambulance : **15 ou votre numéro d'urgence local.**

## Obtenir de l'Aide

1. Lisez les journaux : `start.bat logs`
2. Consultez la documentation : dossier `docs/`
3. Ouvrez un "Issue" sur GitHub en décrivant votre problème
4. Contactez l'équipe technique de votre institution

## Licence

AMEFA est un logiciel open-source sous licence MIT.
Vous pouvez l'utiliser, le modifier et le distribuer librement.

## Prochaine Étape

Maintenant, lancez :
```text
setup.bat   # Windows, une seule fois
start.bat   # Windows, démarrer le backend
```

Ou sous Linux/macOS :
```bash
bash setup.sh
bash start.sh
```

Et ouvrez dans votre navigateur : **https://localhost/health**

Votre système est prêt ! 🎉
