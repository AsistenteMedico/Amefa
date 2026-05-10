/*
 * ╔══════════════════════════════════════════════════════════════════╗
 * ║          user_config.h — TU ARCHIVO DE CONFIGURACIÓN            ║
 * ║                                                                  ║
 * ║  Sólo necesitas cambiar los 3 valores de abajo.                 ║
 * ║  NO toques ningún otro archivo del firmware.                    ║
 * ╚══════════════════════════════════════════════════════════════════╝
 */
#pragma once

// ── 1. Nombre de tu red WiFi ─────────────────────────────────────────────────
//      Es el mismo nombre que ves en tu teléfono o router.
//      ¡Distingue mayúsculas! Ejemplo: "MiCasa_2.4GHz"
#define WIFI_SSID     "TU_WIFI_AQUI"

// ── 2. Contraseña de tu WiFi ──────────────────────────────────────────────────
//      La contraseña que usas para conectarte.
#define WIFI_PASSWORD "TU_CONTRASEÑA_AQUI"

// ── 3. Dirección del servidor donde instalaste el backend ─────────────────────
//      Si lo instalaste en el mismo PC que usas en casa, usa su IP local.
//      Para encontrar la IP de tu PC:
//        Windows → Inicio → "cmd" → escribe: ipconfig  → busca "Dirección IPv4"
//        Linux/Mac → abre Terminal → escribe: hostname -I
//      Ejemplo con IP local:  "https://192.168.1.50"
//      Ejemplo con dominio:   "https://mi-servidor.com"
#define BACKEND_BASE_URL "https://192.168.1.100"

// ── 4. Identificador único de este dispositivo (opcional) ─────────────────────
//      Si tienes varios ESP32-CAM, cambia este nombre en cada uno.
//      Usa sólo letras, números y guiones. Sin espacios.
#define DEVICE_ID "esp32cam-001"

// ── 5. Certificado CA para validar el servidor HTTPS (recomendado) ────────────
//      Copia aquí el certificado PEM de tu CA (o del servidor en modo auto-firmado).
//      Si se deja vacío (""), el firmware acepta cualquier certificado (inseguro;
//      sólo para desarrollo local).
//      Ejemplo: #define BACKEND_CA_CERT "-----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----\n"
#define BACKEND_CA_CERT ""
