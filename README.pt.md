# AMEFA - Assistente Médico Familiar

## O que é AMEFA?

AMEFA é um sistema inteligente de consulta médica composto por:
- 🖥️ **Backend**: servidor que processa consultas médicas (executado em PC/servidor)
- 📱 **Dispositivo cliente**: ESP32 (hardware) ou telefone Android (app)
- 📡 **Conexão**: comunicam via WiFi local ou com servidor remoto (VPN/Internet seguro)

⚠️ **Nota importante sobre internet** :
- **Configuração inicial (primeira vez)**: SIM, requer internet para baixar Docker, modelos IA, etc.
- **Uso diário em rede local**: NÃO, internet externo não é necessário.
- **Uso diário com servidor remoto**: SIM, requer internet ou VPN entre cliente e backend.

Você pode:
- 🗣️ **Falar** sobre seus sintomas
- 📸 **Fotografar** condições de pele, medicamentos ou receitas
- 👂 **Ouvir** recomendações médicas

Tudo **privado, seguro e em rede local**.

## Características

✅ **Consulta por voz** - Fale naturalmente  
✅ **Consulta por imagem** - Mostre seus sintomas  
✅ **Resposta em voz** - Ouça as recomendações  
✅ **Privado** - Seus dados trafegam em rede controlada (LAN/VPN/HTTPS)  
✅ **Topologia flexível** - Backend local ou backend remoto
✅ **Disponível 24/7** - Sempre pronto enquanto o backend está em execução  

## Instalação Rápida (Sem Experiência Técnica)

### No Windows

1. **Baixe o projeto**
   - Peça `AMEFA.zip` ao seu contato técnico
   - Ou baixe do GitHub como ZIP

2. **Extraia no seu PC**
   - Clique direito → Extrair tudo
   - Escolha uma pasta (ex: `C:\AMEFA`)

3. **Execute a instalação**
   - Abra a pasta extraída
   - Procure a pasta `scripts`
   - Clique duplo em `setup.bat`
   - Aguarde até o final

4. **Inicie o sistema**
   - Clique duplo em `start.bat`
   - Aguarde 1-2 minutos

5. **Verifique se funciona**
   - Abra o navegador: `https://localhost/health`
   - Se você vir `{"status":"ok"}`, está tudo bem ✅

### No Linux/macOS

```bash
# Baixe
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Instale
bash scripts/setup.sh

# Execute
bash start.sh
```

## Ferramentas de Uso Diário

**No Windows, estas são suas ferramentas principais:**

| Arquivo | Função |
|---------|--------|
| `start.bat` | Inicie o sistema |
| `stop_backend.bat` | Interrompa o sistema |
| `restart_backend.bat` | Reinicie se algo falhar |
| `start.bat logs` | Veja o que está acontecendo |

Simplesmente **clique duplo** nos que você precisa.

## Instale no Android (Opcional)

### O que é um APK?
Um **APK** é o arquivo de instalação para aplicativos Android (como .exe no Windows).
Contém o aplicativo completo: código, imagens e configuração.

### Como o App Funciona

**Seleção de Modo :**
- 🎤 **Modo Áudio** : Pressione gravar → fale 4 segundos → obtenha resposta
- 🖼️ **Modo Imagem** : Selecione foto → faça pergunta → envie

**Fluxo de Conexão :**
1. Conecte-se ao WiFi onde o backend está executando
2. O app envia a consulta (áudio/imagem) ao backend
3. Backend processa e retorna resposta
4. App exibe resposta em texto
5. Opcional: Reproduza resposta como áudio (TTS)

### ⚠️ CRÍTICO: Configure Endereço do Backend

O app agora inclui uma tela de Settings, então não é necessário editar código.

1. Abra o AMEFA no telefone.
2. Toque em **Settings**.
3. Configure host, porta, HTTPS e duração da gravação.
4. Toque em **Save Settings**.

Se nada estiver configurado ainda, o app usa o padrão: `http://10.0.2.2:8000/`.

### Opção 1: Build Automático (Recomendado)

AMEFA inclui um script para gerar o APK automaticamente:

```bash
# Na pasta raiz do projeto:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

O APK aparecerá em:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Pré-requisitos:**
- Java 17 instalado
- Android SDK baixado
- (O script baixa o resto automaticamente)

### Opção 2: Build Manual (Se o script falhar)

Se o script não funcionar, compile manualmente:

**No Windows:**
```bash
cd android_client
gradlew.bat assembleDebug
```

**No Linux/macOS:**
```bash
cd android_client
./gradlew assembleDebug
```

Localização do APK:
```
app/build/outputs/apk/debug/app-debug.apk
```

**Solução de problemas:**
- **"sdkmanager not found"**: Baixe Android SDK de https://developer.android.com/studio/command-line
- **"java not found"**: Instale JDK 17 de https://adoptium.net/
- **Gradle lento**: Normal na primeira compilação (5-10 minutos)

### Instalação no Telefone

**Método 1: Via Android Debug Bridge**
```bash
# Conecte o telefone via USB no modo de desenvolvedor
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Método 2: Manual (Mais fácil)**
1. Copie `app-debug.apk` para seu telefone
2. Abra o app Arquivos no telefone
3. Encontre e toque no arquivo APK
4. Confirme a instalação
5. Conceda as permissões solicitadas

**Nota:** Seu telefone pode avisar sobre fontes desconhecidas.
Vá para Configurações > Segurança e ative "Apps desconhecidos".

## Instalação Rápida - Apenas 2 Passos!

### No Windows - Ainda Mais Fácil!

**Passo 1: Instalar tudo** (apenas uma vez)

Abra a pasta do projeto e encontre:
- Arquivo: `setup.bat`
- Duplo clique para executar

Instala automaticamente:
- ✅ Python 3.9+
- ✅ Docker Desktop
- ✅ Git Bash
- ✅ Java 17 (para desenvolvimento Android)
- ✅ Ambiente virtual (.venv)
- ✅ Arquivo de configuração (.env)

**Passo 2: Iniciar o sistema**

Encontre o arquivo:
- Arquivo: `start.bat`
- Duplo clique para executar

Proto! Backend disponível em: `https://localhost`

### No Linux/macOS

**Passo 1: Instalar tudo** (apenas uma vez)
```bash
bash setup.sh
```

**Passo 2: Iniciar o sistema**
```bash
bash start.sh
```

Proto! Backend disponível em: `https://localhost`

## Comandos de Uso Diário

**Windows (duplo clique ou terminal):**
- `start.bat` - Inicia o backend
- Ou do terminal:
   ```
   start.bat down    - Para o sistema
   start.bat restart - Reinicia o sistema
   start.bat logs    - Exibe logs em tempo real
   ```

**Linux/macOS:**
```bash
bash start.sh logs    # Exibe logs em tempo real
bash start.sh down    # Para o sistema
bash start.sh restart # Reinicia o sistema
```

### Usar o aplicativo

1. Abra AMEFA no seu telefone
2. Escolha o modo: **Áudio** (microfone) ou **Imagem** (foto)
3. **Áudio**: Pressione "Record" → fale 4 segundos
4. **Imagem**: Selecione foto → faça pergunta → envie
5. Aguarde resposta na tela
6. Ouça opcionalmente via áudio (toque no ícone de alto-falante)


Se você deseja usar o dispositivo físico:

### Componentes Necessários
- 1x ESP32-S3 (placa principal)
- 1x Microfone INMP441 (gravação de voz)
- 1x Amplificador MAX98357A (respostas de áudio)
- 1x Alto-falante 3W (saída de áudio)
- 1x Câmera OV2640 (opcional, para fotos)

### Esquema de Fiação

**Microfone INMP441:**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Amplificador MAX98357A:**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Alto-falante → SPK+ e SPK- do MAX98357A
```

## Primeiro Teste Completo

### 1. Backend funciona
```bash
curl -k https://localhost/health
# Deve responder: {"status":"ok"}
```

### 2. Conecte ESP32 (se você tiver um)
- Conecte ESP32 via USB
- Instale a extensão PlatformIO no VS Code
- Edite `esp32_firmware/include/user_config.h`:
  ```c
  #define WIFI_SSID "seu_wifi"
  #define WIFI_PASSWORD "sua_senha"
  #define BACKEND_BASE_URL "https://seu_ip:8000"
  ```
- Clique Build → Upload

### 3. Faça uma consulta
- Pressione o botão no ESP32
- Fale perto do microfone
- Aguarde a resposta

## Problemas Comuns

| Problema | Solução |
|----------|---------|
| "Portas 80/443 em uso" | Outro programa as usa. Feche Docker ou IIS |
| "Não consegue conectar ao backend" | Verifique se o backend está rodando (`start.bat`) |
| "Sem som do alto-falante" | Verifique as conexões MAX98357A |
| "Primeira execução lenta" | Normal - baixando componentes de IA (5-10 min) |

## Aviso de Segurança

⚠️ **AMEFA ajuda mas NÃO substitui médicos profissionais.**

Em emergências, chame a ambulância: **192 ou seu número de emergência local.**

## Obter Ajuda

1. Leia os logs: `start.bat logs`
2. Verifique a documentação: pasta `docs/`
3. Abra uma "Issue" no GitHub descrevendo seu problema
4. Contacte a equipe técnica da sua instituição

## Licença

AMEFA é software de código aberto sob licença MIT.
Você pode usá-lo, modificá-lo e distribuí-lo livremente.

## Próximo Passo

Agora execute:
```text
setup.bat   # Windows, apenas uma vez
start.bat   # Windows, iniciar o backend
```

Ou no Linux/macOS:
```bash
bash setup.sh
bash start.sh
```

E abra no seu navegador: **https://localhost/health**

Seu sistema está pronto! 🎉
