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
   - Clique duplo em `run_backend.bat`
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
bash scripts/run_backend.sh
```

## Ferramentas de Uso Diário

**No Windows, estas são suas ferramentas principais:**

| Arquivo | Função |
|---------|--------|
| `run_backend.bat` | Inicie o sistema |
| `stop_backend.bat` | Interrompa o sistema |
| `restart_backend.bat` | Reinicie se algo falhar |
| `view_logs.bat` | Veja o que está acontecendo |

Simplesmente **clique duplo** nos que você precisa.

## Instale no Android (Opcional)

AMEFA inclui um app Android para consultar do seu telefone:

```bash
# Na pasta raiz do projeto:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

O APK aparecerá em:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

Depois instale-o no seu telefone.

## Configuração de Hardware (Opcional)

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
- Abra a pasta `esp32_firmware`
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
| "Não consegue conectar ao backend" | Verifique se o backend está rodando (`run_backend.bat`) |
| "Sem som do alto-falante" | Verifique as conexões MAX98357A |
| "Primeira execução lenta" | Normal - baixando componentes de IA (5-10 min) |

## Aviso de Segurança

⚠️ **AMEFA ajuda mas NÃO substitui médicos profissionais.**

Em emergências, chame a ambulância: **192 ou seu número de emergência local.**

## Obter Ajuda

1. Leia os logs: `view_logs.bat`
2. Verifique a documentação: pasta `docs/`
3. Abra uma "Issue" no GitHub descrevendo seu problema
4. Contacte a equipe técnica da sua instituição

## Licença

AMEFA é software de código aberto sob licença MIT.
Você pode usá-lo, modificá-lo e distribuí-lo livremente.

## Próximo Passo

Agora execute:
```bash
scripts/run_backend.bat    # Windows
scripts/run_backend.sh     # Linux/macOS
```

E abra no seu navegador: **https://localhost/health**

Seu sistema está pronto! 🎉
