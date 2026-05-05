---
name: "Generar Instrucciones de Estandares"
description: "Crea el archivo raiz .instructions.md con estandares obligatorios de codigo, testing, commits, infraestructura y documentacion."
argument-hint: "Cobertura minima deseada, stack de CI y politicas de PR"
agent: "agent"
model: "GPT-5 (copilot)"
---
ACTIVA MODO: "Agente Arquitecto de Software".

OBJETIVO:
Generar un archivo raiz llamado .instructions.md que defina estandares obligatorios para todo el monorepo.

CONTENIDO OBLIGATORIO DEL ARCHIVO:
1. Estandares de codigo:
   - Convenciones de nombres (Python, C++).
   - Estructura de modulos.
   - Reglas de documentacion.
   - Reglas de imports.
   - Reglas de manejo de errores.
   - Estilo de logs.

2. Estandares de pruebas:
   - Tipos de tests: unitarios, integracion, contract tests.
   - Cobertura minima.
   - Como escribir mocks para el ESP32.
   - Como simular el backend.
   - Como ejecutar tests localmente y en CI.

3. Estandares de commits:
   - Conventional Commits.
   - Reglas para PRs.
   - Reglas para versionado semantico.

4. Estandares de infraestructura:
   - Estructura de Docker.
   - Reglas de variables de entorno.
   - Reglas de seguridad.

5. Estandares de documentacion:
   - Como actualizar /docs.
   - Como documentar endpoints.
   - Como documentar cambios de firmware.

REGLAS:
- El archivo debe ser claro, exhaustivo y no ambiguo.
- No incluir ejemplos irrelevantes.
- No dejar secciones vacias.

ENTREGABLE:
Un archivo .instructions.md completo y profesional.

Incorpora y respeta cualquier argumento adicional entregado por el usuario al invocar este prompt.
