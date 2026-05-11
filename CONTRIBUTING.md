# Contributing

Esta guia define un flujo de contribucion simple y seguro para AMEFA.

## 1. Requisitos

- Python 3.10+
- Docker + Docker Compose
- Git
- Entorno local inicializado con `setup.sh` o `setup.ps1`

## 2. Flujo de trabajo

1. Crea una rama desde `main`.
2. Implementa cambios pequenos y atomicos.
3. Ejecuta pruebas locales antes de commit.
4. Realiza commit con mensaje claro.
5. Abre Pull Request con descripcion tecnica y pasos de validacion.

## 3. Estandares de codigo

### Backend Python

- Mantener tipado en funciones nuevas.
- Evitar `except Exception` sin logging.
- No agregar dependencias nuevas sin justificar en PR.
- No romper contratos API existentes (ver `backend/tests/test_api_contract.py`).

### Tests

- Todo fix debe incluir test o ampliar uno existente.
- Si cambias validaciones de input, actualiza contract tests.
- Si cambias services internos, agrega unit tests del modulo.

### Commits

- Un objetivo por commit.
- Mensajes en imperativo y con alcance:
  - `Week 2: Harden LLM client lifecycle`
  - `Fix: Reject future timestamps in consult endpoints`

## 4. Checklist antes de PR

Ejecutar en raiz del repo:

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests -q
```

Si tocas Android:

```powershell
cd android_client
./gradlew testDebugUnitTest assembleDebug
```

Si tocas firmware:

```powershell
# desde esp32_firmware
pio test
```

## 5. Buenas practicas de seguridad

- Nunca commitear `.env` con secretos reales.
- Mantener `JWT_SECRET` y `JWT_PREVIOUS_SECRET` diferentes.
- No desactivar validaciones de entrada para pasar tests.

## 6. Reglas de documentacion

- Actualiza `SETUP.md` si agregas o cambias variables de entorno.
- Actualiza `docs/ARCHITECTURE.md` si alteras flujos o componentes.
- Mantener ejemplos copy-paste funcionales.
