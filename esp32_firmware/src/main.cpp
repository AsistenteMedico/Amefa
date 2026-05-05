/**
 * main.cpp — Healthcare Device Platform firmware
 *
 * Placa    : Freenove ESP32-S3-WROOM (N8R8) — recomendada
 *            AI Thinker ESP32-CAM               — compatible (legacy)
 *
 * Flujo principal:
 *   1. WiFi + autenticación JWT
 *   2. Captura audio 4 s (micrófono INMP441 vía I2S)
 *   3. POST /consult/audio  → pipeline STT → RAG → LLM → respuesta clínica
 *   4. GET  /consult/{id}/tts → audio WAV sintetizado (TTS)
 *   5. Reproduce la respuesta por altavoz (MAX98357A vía I2S)
 *   6. Si urgencia == "emergency" → parpadeo LED de alerta
 *   7. Captura imagen opcional y POST /consult/image para análisis visual
 */

#include <Arduino.h>
#include "include/config.h"
#include "wifi_manager.h"
#include "api_client.h"
#include "audio_capture.h"
#include "audio_playback.h"
#include "camera_capture.h"
#include "servo_control.h"

static WiFiManager   wifi;
static ApiClient     api;
static AudioCapture  audio;
static AudioPlayback playback;
static CameraCapture camera;
static ServoControl  servo;

// ─── helpers ──────────────────────────────────────────────────────────────────

static void ensureAuthenticated() {
    if (!api.hasValidToken()) {
        LOGI("Token missing or expired, re-authenticating...");
        int retries = 3;
        while (retries-- > 0) {
            if (api.authenticate(DEVICE_ID)) return;
            delay(2000);
        }
        LOGE("Authentication failed after retries — rebooting in 15 s");
        delay(15000);
        ESP.restart();
    }
}

static bool handleAuthError(int httpCode) {
    if (httpCode == 401) {
        LOGI("401 received — refreshing token");
        return api.authenticate(DEVICE_ID);
    }
    if (httpCode == 429) {
        LOGI("429 rate-limited — backing off 10 s");
        delay(10000);
    }
    return false;
}

static void blinkAlert(int times) {
    for (int i = 0; i < times; i++) {
        digitalWrite(STATUS_LED_PIN, HIGH);
        delay(150);
        digitalWrite(STATUS_LED_PIN, LOW);
        delay(150);
    }
}

// ─── setup ────────────────────────────────────────────────────────────────────

void setup() {
    Serial.begin(115200);
    delay(500);
    LOGI("Healthcare Device Platform v2.0 starting...");
    LOGI("Device ID: %s", DEVICE_ID);

    pinMode(STATUS_LED_PIN, OUTPUT);
    digitalWrite(STATUS_LED_PIN, LOW);

    if (!wifi.connect(WIFI_SSID, WIFI_PASSWORD, WIFI_CONNECT_TIMEOUT_MS)) {
        LOGE("Fatal: cannot connect to WiFi. Restarting in 10 s...");
        delay(10000);
        ESP.restart();
    }

    api.begin(BACKEND_BASE_URL);

    if (!api.checkHealth()) {
        LOGE("Backend health check failed — continuing anyway");
    }

    ensureAuthenticated();

    servo.begin(SERVO_PIN);

    if (!camera.begin()) {
        LOGE("Camera init failed — image uploads disabled");
    }

    // Playback ready with default sample rate; will reinitialise per-call if needed
    playback.begin(16000);

    LOGI("Setup complete. Iniciando ciclo de consulta...");
    blinkAlert(3);
}

// ─── loop ─────────────────────────────────────────────────────────────────────

void loop() {
    wifi.maintain();
    ensureAuthenticated();

    // ── 1. Captura de audio ───────────────────────────────────────────────────
#ifdef ESP32_S3
    // ESP32-S3: pines I2S dedicados, sin conflicto con cámara
    if (!audio.begin()) {
        LOGE("Audio init failed, skipping cycle");
        delay(CAPTURE_INTERVAL_MS);
        return;
    }
#else
    // ESP32-CAM: apagar cámara para liberar GPIO32 compartido con I2S DATA_IN
    gpio_set_level((gpio_num_t)CAM_PIN_PWDN, 1);
    delay(10);
    if (!audio.begin()) {
        LOGE("Audio init failed, skipping cycle");
        gpio_set_level((gpio_num_t)CAM_PIN_PWDN, 0);
        delay(CAPTURE_INTERVAL_MS);
        return;
    }
#endif

    size_t pcmLen = 0;
    const uint8_t* pcmData = audio.capture(AUDIO_CAPTURE_MS, pcmLen);
    audio.end();

#ifndef ESP32_S3
    gpio_set_level((gpio_num_t)CAM_PIN_PWDN, 0);
    delay(10);
#endif

    if (!pcmData || pcmLen == 0) {
        LOGE("Audio capture empty, skipping");
        delay(CAPTURE_INTERVAL_MS);
        return;
    }

    // ── 2. POST /consult/audio — pipeline clínico completo ────────────────────
    LOGI("Enviando audio (%u bytes) al backend...", pcmLen);
    uint32_t ts = (uint32_t)(millis() / 1000);

    ConsultResult consult = api.postConsultAudio(
        DEVICE_ID, ts, "es", "symptoms", pcmData, pcmLen);

    if (!consult.ok) {
        handleAuthError(consult.http_code);
        delay(CAPTURE_INTERVAL_MS);
        return;
    }

    LOGI("Consulta recibida: urgencia=%s conf=%.2f",
         consult.urgency_level, consult.ai_confidence);
    LOGI("Respuesta: %.80s...", consult.response_text);

    // ── 3. Alerta de emergencia ───────────────────────────────────────────────
    if (strncmp(consult.urgency_level, "emergency", 9) == 0) {
        LOGE("!! EMERGENCIA detectada — %s", consult.recommended_action);
        blinkAlert(10);
    }

    // ── 4. GET /consult/{id}/tts — síntesis de voz de la respuesta ───────────
    if (consult.consult_id[0] != '\0') {
        LOGI("Solicitando audio TTS para consult_id=%s", consult.consult_id);
        TtsResult tts = api.getTTSAudio(consult.consult_id);

        if (tts.ok && tts.data && tts.len > 0) {
            // ── 5. Reproducir respuesta clínica por altavoz ───────────────────
            LOGI("Reproduciendo respuesta: %u bytes WAV", tts.len);

            // El WAV contiene cabecera de 44 bytes; saltar para reproducir PCM puro
            const size_t WAV_HEADER = 44;
            if (tts.len > WAV_HEADER) {
                playback.play(tts.data + WAV_HEADER, tts.len - WAV_HEADER);
            }
            free(tts.data);
        } else {
            LOGE("TTS no disponible (HTTP %d) — solo log de respuesta", tts.http_code);
        }
    }

    // ── 6. Captura de imagen adicional (si hay actividad de voz) ─────────────
    {
        size_t jpegLen = 0;
        const uint8_t* jpegData = camera.capture(jpegLen);

        if (jpegData && jpegLen > 0) {
            ApiResult imgResult = api.postImage(DEVICE_ID, ts, jpegData, jpegLen);
            camera.releaseFrame();

            if (imgResult.ok) {
                LOGI("Imagen procesada: label=%s conf=%.2f",
                     imgResult.ai_label, imgResult.ai_confidence);
                if (strcmp(imgResult.ai_label, "activity_detected") == 0) {
                    servo.setAngle(45);
                    delay(500);
                    servo.setAngle(90);
                }
            } else {
                handleAuthError(imgResult.http_code);
            }
        }
    }

    delay(CAPTURE_INTERVAL_MS);
}
