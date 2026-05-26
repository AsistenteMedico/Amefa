# AMEFA - Guia do Usuario para Iniciantes

Este guia explica o AMEFA em termos simples para pessoas nao tecnicas.
Se algo parecer complicado, pense no AMEFA como um sistema com 3 partes:

- um servidor central que pensa e responde
- um firmware para a placa ESP32 que captura audio, imagem e reproduz respostas
- um aplicativo Android para usar o sistema do celular

Se quiser a versao tecnica completa, consulte [README.pt.md](README.pt.md).

Se precisar seguir um guia simples de implantacao e producao, consulte [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

Para detalhes avancados (variaveis de ambiente, CI/CD), consulte [SETUP.md](SETUP.md).

## 1. O que o AMEFA faz

O AMEFA ajuda a capturar informacoes por voz ou imagem, envia-las ao backend e devolver uma resposta.
O fluxo basico e:

1. O dispositivo captura audio ou imagem.
2. O backend processa a informacao.
3. O sistema gera uma resposta em texto ou audio.
4. Se voce usar a placa ESP32, o alto-falante pode reproduzir a resposta.
5. Se voce usar o aplicativo Android, pode ver o resultado na tela e ouvir.

## 2. O que voce precisa antes de comecar

### Para usar o backend

- Windows, Linux ou macOS
- Docker Desktop se quiser a instalacao mais facil
- Python 3.9+ se preferir executar o backend sem Docker
- Git para baixar o projeto

### Para usar o firmware ESP32

- Uma placa ESP32 compativel
- Um cabo USB de dados
- Visual Studio Code com PlatformIO, ou a CLI do PlatformIO
- A rede Wi-Fi em que o dispositivo vai se conectar

### Para usar o aplicativo Android

- Um telefone Android
- Android SDK e Java 17 se quiser compilar o APK
- Um cabo USB ou ADB para instalar o aplicativo no telefone

## 3. Instalacao do backend

A forma mais facil para iniciantes e usar Docker.

### Opcao recomendada: Docker

1. Instale o Docker Desktop.
2. Abra um terminal na pasta do projeto.
3. Execute o script de preparacao:

```powershell
scripts\setup.bat
```

4. Inicie o backend:

```powershell
start.bat
```

5. Abra o navegador e verifique se o sistema responde:

```text
https://localhost/health
```

Se tudo estiver certo, voce vera algo como:

```json
{"status":"ok"}
```

### Opcao avancada: executar sem Docker

Esta opcao e util se voce quiser mais liberdade para alterar o backend.

1. Crie o ambiente virtual do Python.
2. Instale as dependencias do backend.
3. Inicie o FastAPI com Uvicorn.

Exemplo no Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Opcional (~500MB): apenas se quiser OCR avancado com IA (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> O AMEFA funciona sem o pacote opcional usando Tesseract OCR (incluido). Instale `requirements-optional.txt` apenas se precisar de reconhecimento de texto com IA mais avancado.

### O que cada passo faz

- `setup.bat` prepara arquivos basicos de configuracao.
- `start.bat` sobe os containers.
- `/health` verifica se o backend esta ativo.

## 4. Configuracao basica do backend

Antes de usar o AMEFA, revise o arquivo `.env`.

Os valores mais importantes sao:

- `JWT_SECRET`: protege a autenticacao.
- `JWT_EXPIRES_SECONDS`: tempo de vida do acesso.
- `CORS_ALLOWED_ORIGINS`: permite que seu app ou navegador fale com o backend.
- `RATE_LIMIT_PER_MINUTE`: limite de requisicoes.
- `STORAGE_PERSIST`: decide se os dados ficam apenas em memoria ou tambem em disco.

Se nao souber o que colocar, use os valores do arquivo de exemplo e mude apenas o IP ou dominio da sua maquina.

## 5. Instalacao e carga do firmware ESP32

O firmware e o programa que vive dentro da placa ESP32.
Ele faz tres coisas principais:

- conecta a placa ao Wi-Fi
- captura audio ou imagem
- envia as informacoes ao backend e reproduz a resposta

### Passo 1: abrir a pasta correta

Abra `esp32_firmware/` no Visual Studio Code ou no terminal.

### Passo 2: configurar sua rede e o backend

Edite [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) e preencha:

- nome da rede Wi-Fi
- senha do Wi-Fi
- endereco do backend
- credenciais do dispositivo, se houver

### Passo 3: compilar o firmware

Se usar a CLI do PlatformIO, compile com:

```bash
pio run -e esp32s3
```

Se sua placa for uma variante legacy, o projeto tambem suporta o ambiente `esp32cam`.

### Passo 4: enviar o firmware para a placa

Quando a compilacao terminar, envie o firmware via USB:

```bash
pio run -e esp32s3 -t upload
```

### Passo 5: conferir se funciona

Quando a placa inicia corretamente, normalmente ela:

- se conecta ao Wi-Fi
- pede um token ao backend
- grava um pequeno trecho de audio
- envia a requisicao ao backend
- reproduz a resposta se tudo der certo

### O que esperar se deu certo

- o LED de status para de piscar como erro
- o console mostra mensagens de conexao bem-sucedida
- o backend recebe consultas da placa

## 6. Instalacao do APK Android

O aplicativo Android permite usar o AMEFA pelo celular.

### Passo 1: preparar o ambiente

No Windows, a forma mais facil e usar o script automatico:

```text
scripts\setup_android_tools.bat
```

Esse script ajuda a preparar Java, Android SDK e as ferramentas necessarias.

### Passo 2: construir o APK

Quando o ambiente estiver pronto, compile o aplicativo:

```text
scripts\build_android_apk.bat
```

No Linux ou macOS, use:

```bash
bash scripts/build_android_apk.sh
```

### Passo 3: localizar o APK gerado

O arquivo normalmente fica em:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Passo 4: instalar no telefone

Voce tem duas formas simples:

#### Opcao A: copiar o arquivo para o telefone

1. Conecte o telefone por USB.
2. Copie o APK para o armazenamento do telefone.
3. Abra o arquivo no gerenciador de arquivos.
4. Aceite a instalacao.

#### Opcao B: usar ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Passo 5: configurar o endereco do backend no app

Ao abrir o aplicativo:

1. Entre em Configuracoes.
2. Digite o IP ou dominio do backend.
3. Salve as alteracoes.
4. Verifique se o app consegue conectar.

## 7. Como usar o AMEFA no dia a dia

### Se voce usar o backend no navegador

1. Inicie o backend.
2. Confira `/health`.
3. Use o app ou a placa para enviar audio ou imagem.

### Se voce usar a placa ESP32

1. Ligue a placa.
2. Aguarde a conexao Wi-Fi.
3. Fale perto do microfone ou ative a captura.
4. Aguarde a resposta em audio ou LED, conforme a configuracao.

### Se voce usar Android

1. Abra o app.
2. Verifique se o backend esta configurado.
3. Toque na funcao de audio ou imagem.
4. Leia ou escute a resposta.

## 8. Problemas comuns e solucao simples

### O backend nao abre

- Verifique se o Docker esta rodando.
- Verifique se o container do backend iniciou corretamente.
- Abra `https://localhost/health`.

### A ESP32 nao conecta

- Verifique o nome e a senha do Wi-Fi.
- Verifique o endereco do backend.
- Recompile o firmware se alterou a configuracao.

### O app Android nao conecta

- Verifique o IP ou dominio do backend.
- Garanta que o telefone esteja na rede certa.
- Confirme que o backend esta em execucao.

### Onde pedir ajuda

- Se o problema for tecnico, abra o README tecnico do seu idioma.
- Se voce precisar apenas dos passos de implantacao, abra [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
