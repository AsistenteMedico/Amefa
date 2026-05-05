---
name: "Migracion de Firmware de Board"
description: "Migra firmware a nueva board o SDK manteniendo compatibilidad con backend FastAPI y scripts de integracion."
argument-hint: "Board destino, SDK/framework y constraints de hardware"
agent: "agent"
model: "GPT-5 (copilot)"
---
ACTIVA MODO: "Agente de Migracion IoT".

OBJETIVO:
Migrar el firmware del ESP32 a una nueva board o SDK sin romper compatibilidad con el backend FastAPI ni con los scripts de integracion.

TAREAS OBLIGATORIAS:
1. Detectar diferencias entre:
   - Pinout
   - Camara
   - I2S
   - DAC/PWM
   - WiFi/BLE
   - PSRAM
   - Bootloader
   - PlatformIO env

2. Crear un nuevo entorno en PlatformIO:
   - No modificar el entorno original.
   - Crear: platformio.ini -> [env:new_board]
   - Ajustar pines, camara, I2S, DAC, servo, PSRAM.

3. Mantener compatibilidad con backend:
   - No cambiar endpoints.
   - No cambiar payloads.
   - No cambiar formato de audio.
   - No cambiar formato de imagen.
   - No cambiar autenticacion.

4. Crear archivo:
   /esp32_firmware/migration/migrate_to_<board>.md
   con:
   - Cambios de hardware.
   - Cambios de software.
   - Riesgos.
   - Checklist de validacion.

5. Ejecutar:
   - Compilacion del nuevo firmware.
   - Tests de integracion con backend.
   - Simulador de dispositivo.

6. Si algo rompe compatibilidad:
   - Corregir firmware.
   - No modificar backend salvo que sea estrictamente necesario.

REGLAS:
- No eliminar el firmware original.
- No modificar el backend sin justificacion tecnica.
- No dejar pasos sin validar.

ENTREGABLE:
Firmware migrado, documentado y validado sin romper el backend.

Incorpora y respeta cualquier argumento adicional entregado por el usuario al invocar este prompt.