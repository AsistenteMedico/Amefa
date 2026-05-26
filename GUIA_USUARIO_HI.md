# AMEFA - शुरुआती उपयोगकर्ता मार्गदर्शिका

यह मार्गदर्शिका तकनीकी ज्ञान न रखने वाले लोगों के लिए AMEFA को सरल शब्दों में समझाती है।
अगर कुछ कठिन लगे, तो AMEFA को 3 हिस्सों वाले सिस्टम की तरह सोचें:

- एक केंद्रीय सर्वर जो सोचता है और जवाब देता है
- ESP32 बोर्ड के लिए एक फर्मवेयर जो ऑडियो, इमेज कैप्चर करता है और जवाब चलाता है
- फोन से सिस्टम उपयोग करने के लिए एक Android ऐप

यदि आप पूरा तकनीकी संस्करण देखना चाहते हैं, तो [README.hi.md](README.hi.md) देखें।

यदि आपको परिनियोजन और उत्पादन के लिए एक सरल गाइड चाहिए, तो [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) देखें।

उन्नत सेटअप विवरण (environment variables, CI/CD) के लिए, [SETUP.md](SETUP.md) देखें।

## 1. AMEFA क्या करता है

AMEFA आवाज़ या चित्र के जरिए जानकारी इकट्ठा करने, उसे backend को भेजने, और जवाब वापस देने में मदद करता है।
मूल प्रवाह यह है:

1. डिवाइस ऑडियो या चित्र कैप्चर करता है।
2. backend जानकारी प्रोसेस करता है।
3. सिस्टम टेक्स्ट या ऑडियो में जवाब बनाता है।
4. अगर आप ESP32 बोर्ड उपयोग करते हैं, तो स्पीकर जवाब चला सकता है।
5. अगर आप Android ऐप उपयोग करते हैं, तो आप परिणाम स्क्रीन पर देख सकते हैं और सुन सकते हैं।

## 2. शुरू करने से पहले क्या चाहिए

### backend के लिए

- Windows, Linux, या macOS
- सबसे आसान इंस्टॉलेशन के लिए Docker Desktop
- अगर आप Docker के बिना backend चलाना चाहते हैं, तो Python 3.9+
- प्रोजेक्ट डाउनलोड करने के लिए Git

### ESP32 firmware के लिए

- एक संगत ESP32 बोर्ड
- एक USB डेटा केबल
- PlatformIO के साथ Visual Studio Code, या PlatformIO CLI
- वह Wi-Fi नेटवर्क जिससे डिवाइस जुड़ेगा

### Android ऐप के लिए

- एक Android फोन
- अगर आप APK बनाना चाहते हैं, तो Android SDK और Java 17
- ऐप को फोन पर इंस्टॉल करने के लिए USB केबल या ADB

## 3. backend इंस्टॉल करना

शुरुआती लोगों के लिए सबसे आसान तरीका Docker है।

### अनुशंसित विकल्प: Docker

1. Docker Desktop इंस्टॉल करें।
2. प्रोजेक्ट फ़ोल्डर में टर्मिनल खोलें।
3. सेटअप स्क्रिप्ट चलाएं:

```powershell
scripts\setup.bat
```

4. backend शुरू करें:

```powershell
start.bat
```

5. ब्राउज़र खोलकर जांचें कि सिस्टम जवाब देता है या नहीं:

```text
https://localhost/health
```

अगर सब ठीक है, तो आपको कुछ ऐसा दिखेगा:

```json
{"status":"ok"}
```

### उन्नत विकल्प: Docker के बिना चलाना

अगर आप backend को अधिक स्वतंत्र रूप से बदलना चाहते हैं, तो यह विकल्प उपयोगी है।

1. Python virtual environment बनाएं।
2. backend dependencies इंस्टॉल करें।
3. Uvicorn के साथ FastAPI शुरू करें।

Windows उदाहरण:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Optional (~500MB): for advanced AI OCR (easyocr/paddleocr) only
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA वैकल्पिक पैकेज के बिना Tesseract OCR (शामिल) का उपयोग करके चलता है। `requirements-optional.txt` केवल तभी इंस्टॉल करें जब आपको अधिक उन्नत AI-आधारित टेक्स्ट पहचान चाहिए।

### हर चरण क्या करता है

- `setup.bat` बेसिक configuration files तैयार करता है।
- `start.bat` containers शुरू करता है।
- `/health` जांचता है कि backend जीवित है या नहीं।

## 4. backend की मूल सेटिंग

AMEFA उपयोग करने से पहले `.env` फ़ाइल देखें।

सबसे महत्वपूर्ण values हैं:

- `JWT_SECRET`: authentication की सुरक्षा करता है।
- `JWT_EXPIRES_SECONDS`: access कितनी देर तक वैध है।
- `CORS_ALLOWED_ORIGINS`: आपकी app या browser को backend से बात करने देता है।
- `RATE_LIMIT_PER_MINUTE`: request सीमा।
- `STORAGE_PERSIST`: तय करता है कि डेटा केवल memory में रहे या disk पर भी।

अगर समझ न आए कि क्या भरना है, तो example file के values इस्तेमाल करें और केवल अपने machine का IP या domain बदलें।

## 5. ESP32 firmware इंस्टॉल और लोड करना

firmware वह program है जो ESP32 बोर्ड में रहता है।
यह 3 मुख्य काम करता है:

- बोर्ड को Wi-Fi से जोड़ता है
- audio या image कैप्चर करता है
- जानकारी backend को भेजता है और जवाब चलाता है

### चरण 1: सही फ़ोल्डर खोलें

Visual Studio Code या terminal में `esp32_firmware/` खोलें।

### चरण 2: नेटवर्क और backend सेट करें

[esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) को edit करें और भरें:

- आपका Wi-Fi नाम
- आपका Wi-Fi password
- backend address
- device credentials, अगर ज़रूरी हो

### चरण 3: firmware build करें

अगर आप PlatformIO CLI उपयोग करते हैं, तो build करें:

```bash
pio run -e esp32s3
```

अगर आपका बोर्ड legacy variant है, तो project `esp32cam` environment को भी support करता है।

### चरण 4: firmware बोर्ड पर upload करें

Build पूरा होने पर, USB के जरिए firmware upload करें:

```bash
pio run -e esp32s3 -t upload
```

### चरण 5: जांचें कि यह काम कर रहा है

जब बोर्ड सही से शुरू होता है, तो आमतौर पर यह करता है:

- Wi-Fi से जुड़ता है
- backend से token मांगता है
- छोटा audio sample रिकॉर्ड करता है
- request backend को भेजता है
- अगर सब ठीक है, तो जवाब चलाता है

### अगर सब सही हुआ तो क्या दिखेगा

- status LED error की तरह blink नहीं करेगा
- console में सफल connection messages दिखेंगे
- backend को बोर्ड से requests मिलेंगी

## 6. Android APK इंस्टॉल करना

Android ऐप आपको फोन से AMEFA उपयोग करने देती है।

### चरण 1: environment तैयार करें

Windows में सबसे आसान तरीका automatic script है:

```text
scripts\setup_android_tools.bat
```

यह script Java, Android SDK, और ज़रूरी tools तैयार करने में मदद करता है।

### चरण 2: APK build करें

Environment तैयार होने पर app compile करें:

```text
scripts\build_android_apk.bat
```

Linux या macOS पर उपयोग करें:

```bash
bash scripts/build_android_apk.sh
```

### चरण 3: बने हुए APK को ढूंढें

फ़ाइल आमतौर पर यहां होती है:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### चरण 4: फोन पर इंस्टॉल करें

आपके पास दो आसान तरीके हैं:

#### तरीका A: फ़ाइल को फोन में कॉपी करें

1. फोन को USB से जोड़ें।
2. APK को फोन storage में कॉपी करें।
3. file manager से फ़ाइल खोलें।
4. install स्वीकार करें।

#### तरीका B: ADB उपयोग करें

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### चरण 5: ऐप में backend address सेट करें

ऐप खोलने पर:

1. Settings में जाएं।
2. backend का IP या domain दर्ज करें।
3. बदलाव save करें।
4. जांचें कि ऐप connect कर सकता है या नहीं।

## 7. रोज़मर्रा में AMEFA कैसे उपयोग करें

### अगर आप browser में backend उपयोग करते हैं

1. backend शुरू करें।
2. `/health` जांचें।
3. audio या image भेजने के लिए app या बोर्ड उपयोग करें।

### अगर आप ESP32 बोर्ड उपयोग करते हैं

1. बोर्ड चालू करें।
2. Wi-Fi connection का इंतज़ार करें।
3. माइक्रोफोन के पास बोलें या capture शुरू करें।
4. configuration के अनुसार audio या LED response का इंतज़ार करें।

### अगर आप Android उपयोग करते हैं

1. ऐप खोलें।
2. जांचें कि backend configure है।
3. audio या image function दबाएं।
4. जवाब पढ़ें या सुनें।

## 8. आम समस्याएं और आसान समाधान

### backend नहीं खुलता

- जांचें कि Docker चल रहा है या नहीं।
- जांचें कि backend container सही से शुरू हुआ है या नहीं।
- `https://localhost/health` खोलें।

### ESP32 connect नहीं करता

- Wi-Fi नाम और password जांचें।
- backend address जांचें।
- अगर configuration बदली है, तो firmware फिर से build करें।

### Android ऐप connect नहीं करता

- backend का IP या domain जांचें।
- सुनिश्चित करें कि फोन सही network पर है।
- पुष्टि करें कि backend चल रहा है।

### मदद कहाँ से लें

- अगर समस्या technical है, तो अपनी भाषा का technical README खोलें।
- अगर आपको केवल deployment steps चाहिए, तो [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) खोलें।
