#pragma once

// ── User-configurable values live in user_config.h ────────────────────────────
// Only edit user_config.h — do NOT modify this file.
#include "user_config.h"

#define BACKEND_TOKEN_PATH    "/auth/token"
#define BACKEND_AUDIO_PATH    "/audio"
#define BACKEND_IMAGE_PATH    "/image"
#define BACKEND_HEALTH_PATH   "/health"
#define BACKEND_CONSULT_AUDIO "/consult/audio"
#define BACKEND_CONSULT_TEXT  "/consult/text"
#define BACKEND_CONSULT_TTS   "/consult/%s/tts"   // sprintf: consult_id

// ─── JWT ──────────────────────────────────────────────────────────────────────
// Token is refreshed automatically when 80 % of TTL has elapsed.
#define JWT_REFRESH_THRESHOLD_PCT 80

// ─── Audio (I2S) ──────────────────────────────────────────────────────────────
#define AUDIO_SAMPLE_RATE   16000   // Hz
#define AUDIO_CHANNELS      1       // mono
#define AUDIO_BITS          16      // bits per sample
#define AUDIO_CAPTURE_MS    4000    // ms per capture window (4 s — long enough for a question)
#define I2S_PORT            I2S_NUM_0

#ifdef ESP32_S3
// ─── Freenove ESP32-S3-WROOM ─────────────────────────────────────────────────
// Microphone (I2S input — INMP441 or equivalent)
#  define I2S_WS_PIN          41
#  define I2S_SCK_PIN         42
#  define I2S_SD_PIN          40
// Speaker/DAC (I2S output — MAX98357A or equivalent)
#  define I2S_OUT_BCK_PIN     38
#  define I2S_OUT_WS_PIN      39
#  define I2S_OUT_DATA_PIN    37
// Camera (OV2640) — no GPIO sharing on S3
#  define CAM_PIN_PWDN        -1
#  define CAM_PIN_RESET       -1
#  define CAM_PIN_XCLK        15
#  define CAM_PIN_SIOD         4
#  define CAM_PIN_SIOC         5
#  define CAM_PIN_D7          16
#  define CAM_PIN_D6          17
#  define CAM_PIN_D5          18
#  define CAM_PIN_D4          12
#  define CAM_PIN_D3          10
#  define CAM_PIN_D2           8
#  define CAM_PIN_D1           9
#  define CAM_PIN_D0          11
#  define CAM_PIN_VSYNC        6
#  define CAM_PIN_HREF         7
#  define CAM_PIN_PCLK        13
#  define CAM_XCLK_FREQ_HZ    20000000
// Status LED (GPIO built-in on Freenove S3)
#  define STATUS_LED_PIN       2
#else
// ─── AI Thinker ESP32-CAM (legacy) ───────────────────────────────────────────
// NOTA: GPIO32 compartido entre cámara PWDN e I2S DATA_IN.
#  define I2S_WS_PIN          15
#  define I2S_SCK_PIN         14
#  define I2S_SD_PIN          32
#  define I2S_OUT_BCK_PIN     26
#  define I2S_OUT_WS_PIN      25
#  define I2S_OUT_DATA_PIN    -1   // DAC interno — no DATA_OUT externo
#  define CAM_PIN_PWDN        32
#  define CAM_PIN_RESET       -1
#  define CAM_PIN_XCLK         0
#  define CAM_PIN_SIOD        26
#  define CAM_PIN_SIOC        27
#  define CAM_PIN_D7          35
#  define CAM_PIN_D6          34
#  define CAM_PIN_D5          39
#  define CAM_PIN_D4          36
#  define CAM_PIN_D3          21
#  define CAM_PIN_D2          19
#  define CAM_PIN_D1          18
#  define CAM_PIN_D0           5
#  define CAM_PIN_VSYNC       25
#  define CAM_PIN_HREF        23
#  define CAM_PIN_PCLK        22
#  define CAM_XCLK_FREQ_HZ    20000000
#  define STATUS_LED_PIN      33
#endif

// ─── Servo ────────────────────────────────────────────────────────────────────
#define SERVO_PIN           13
#define SERVO_MIN_US        500
#define SERVO_MAX_US        2400
#define SERVO_FREQ_HZ       50

// ─── Timing ───────────────────────────────────────────────────────────────────
#define WIFI_CONNECT_TIMEOUT_MS     15000
#define HTTP_TIMEOUT_MS             15000
#define CONSULT_HTTP_TIMEOUT_MS     60000  // LLM puede tardar hasta 60 s
#define TTS_HTTP_TIMEOUT_MS         35000  // síntesis de voz
#define CAPTURE_INTERVAL_MS          5000  // pausa entre consultas

// ─── Debug ────────────────────────────────────────────────────────────────────
#define LOG_TAG "HDP"
#define LOGD(fmt, ...) Serial.printf("[D][" LOG_TAG "] " fmt "\n", ##__VA_ARGS__)
#define LOGI(fmt, ...) Serial.printf("[I][" LOG_TAG "] " fmt "\n", ##__VA_ARGS__)
#define LOGW(fmt, ...) Serial.printf("[W][" LOG_TAG "] " fmt "\n", ##__VA_ARGS__)
#define LOGE(fmt, ...) Serial.printf("[E][" LOG_TAG "] " fmt "\n", ##__VA_ARGS__)