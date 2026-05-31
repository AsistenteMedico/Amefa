#include "api_client.h"
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <mbedtls/base64.h>
#include "include/config.h"

// ─── TLS helper ──────────────────────────────────────────────────────────────
// Use the CA cert defined in user_config.h when non-empty; fall back to
// insecure mode (no cert validation) only when BACKEND_CA_CERT is "".
// Production deployments should always provide a CA cert.
#if !defined(BACKEND_CA_CERT) || (sizeof(BACKEND_CA_CERT) == 1)
#  warning "BACKEND_CA_CERT is empty: TLS certificate validation is DISABLED. " \
           "Set a CA cert in user_config.h before deploying to production."
#endif

static void _configureClient(WiFiClientSecure& client) {
    static const char kCACert[] = BACKEND_CA_CERT;
    if (kCACert[0] != '\0') {
        client.setCACert(kCACert);
    } else {
        // No CA cert configured — accept any certificate.
        // WARNING: vulnerable to MITM attacks. Only use during local development.
        LOGE("TLS: certificate validation disabled (BACKEND_CA_CERT is empty). "
             "Set a CA cert in user_config.h for production use.");
        client.setInsecure();
    }
}

void ApiClient::begin(const char* baseUrl) {
    strncpy(_baseUrl, baseUrl, sizeof(_baseUrl) - 1);
    _baseUrl[sizeof(_baseUrl) - 1] = '\0';
    LOGI("ApiClient ready. Base URL: %s", _baseUrl);
}

bool ApiClient::hasValidToken() const {
    return _token[0] != '\0' && millis() < _tokenExpiry;
}

bool ApiClient::authenticate(const char* deviceId) {
    JsonDocument doc;
    doc["subject"] = deviceId;
    String body;
    serializeJson(doc, body);

    String response;
    int code = _postJson(BACKEND_TOKEN_PATH, body, response);
    if (code != 200) {
        LOGE("Auth failed. HTTP %d", code);
        return false;
    }

    JsonDocument resp;
    DeserializationError err = deserializeJson(resp, response);
    if (err) {
        LOGE("Auth JSON parse error: %s", err.c_str());
        return false;
    }

    const char* token = resp["access_token"];
    int expiresIn     = resp["expires_in"] | 900;

    if (!token) {
        LOGE("Auth: no access_token in response");
        return false;
    }

    strncpy(_token, token, sizeof(_token) - 1);
    // Refresh at JWT_REFRESH_THRESHOLD_PCT % of TTL
    uint32_t refreshMs = (uint32_t)(expiresIn * 1000UL * JWT_REFRESH_THRESHOLD_PCT / 100);
    _tokenExpiry = millis() + refreshMs;

    LOGI("Authenticated. Token expires in %u ms", refreshMs);
    return true;
}

ApiResult ApiClient::postAudio(const char* deviceId,
                               uint32_t    timestamp,
                               uint16_t    sampleRate,
                               uint8_t     channels,
                               const uint8_t* pcmData,
                               size_t      pcmLen) {
    ApiResult result;

    // Base64-encode PCM data
    size_t b64Capacity = ((pcmLen + 2) / 3) * 4 + 1;
    char* b64 = (char*)malloc(b64Capacity);
    if (!b64) { LOGE("postAudio: malloc failed"); return result; }

    size_t b64Len = 0;
    mbedtls_base64_encode((unsigned char*)b64, b64Capacity, &b64Len,
                          pcmData, pcmLen);
    b64[b64Len] = '\0';

    JsonDocument doc;
    doc["device_id"]    = deviceId;
    doc["timestamp"]    = timestamp;
    doc["sample_rate"]  = sampleRate;
    doc["channels"]     = channels;
    doc["audio_base64"] = b64;
    free(b64);

    String body;
    serializeJson(doc, body);

    String response;
    int code = _postJson(BACKEND_AUDIO_PATH, body, response);
    result.http_code = code;

    if (code == 200) {
        JsonDocument resp;
        if (!deserializeJson(resp, response)) {
            strlcpy(result.record_id,     resp["record_id"]     | "", sizeof(result.record_id));
            strlcpy(result.ai_label,      resp["ai_label"]      | "", sizeof(result.ai_label));
            result.ai_confidence = resp["ai_confidence"] | 0.0f;
            result.ok = true;
            LOGI("Audio accepted. record_id=%s label=%s conf=%.2f",
                 result.record_id, result.ai_label, result.ai_confidence);
        }
    } else {
        LOGE("postAudio HTTP %d", code);
    }
    return result;
}

ApiResult ApiClient::postImage(const char* deviceId,
                               uint32_t    timestamp,
                               const uint8_t* jpegData,
                               size_t      jpegLen) {
    ApiResult result;

    size_t b64Capacity = ((jpegLen + 2) / 3) * 4 + 1;
    char* b64 = (char*)malloc(b64Capacity);
    if (!b64) { LOGE("postImage: malloc failed"); return result; }

    size_t b64Len = 0;
    mbedtls_base64_encode((unsigned char*)b64, b64Capacity, &b64Len,
                          jpegData, jpegLen);
    b64[b64Len] = '\0';

    JsonDocument doc;
    doc["device_id"]    = deviceId;
    doc["timestamp"]    = timestamp;
    doc["format"]       = "jpeg";
    doc["image_base64"] = b64;
    free(b64);

    String body;
    serializeJson(doc, body);

    String response;
    int code = _postJson(BACKEND_IMAGE_PATH, body, response);
    result.http_code = code;

    if (code == 200) {
        JsonDocument resp;
        if (!deserializeJson(resp, response)) {
            strlcpy(result.record_id,     resp["record_id"]     | "", sizeof(result.record_id));
            strlcpy(result.ai_label,      resp["ai_label"]      | "", sizeof(result.ai_label));
            result.ai_confidence = resp["ai_confidence"] | 0.0f;
            result.ok = true;
            LOGI("Image accepted. record_id=%s label=%s conf=%.2f",
                 result.record_id, result.ai_label, result.ai_confidence);
        }
    } else {
        LOGE("postImage HTTP %d", code);
    }
    return result;
}

bool ApiClient::checkHealth() {
    WiFiClientSecure client;
    _configureClient(client);

    HTTPClient http;
    String url = String(_baseUrl) + BACKEND_HEALTH_PATH;
    http.begin(client, url);
    http.setTimeout(HTTP_TIMEOUT_MS);

    int code = http.GET();
    http.end();
    return code == 200;
}

int ApiClient::_postJson(const char* path, const String& body, String& responseOut,
                         uint32_t timeoutMs) {
    WiFiClientSecure client;
    _configureClient(client);

    HTTPClient http;
    String url = String(_baseUrl) + path;
    http.begin(client, url);
    http.setTimeout(timeoutMs > 0 ? timeoutMs : HTTP_TIMEOUT_MS);
    http.addHeader("Content-Type", "application/json");

    if (_token[0] != '\0') {
        http.addHeader("Authorization", String("Bearer ") + _token);
    }

    int code = http.POST(body);
    if (code > 0) {
        responseOut = http.getString();
    }
    http.end();
    return code;
}

// ─── postConsultAudio ─────────────────────────────────────────────────────────
ConsultResult ApiClient::postConsultAudio(const char* deviceId,
                                          uint32_t    timestamp,
                                          const char* language,
                                          const char* queryType,
                                          const uint8_t* pcmData,
                                          size_t      pcmLen) {
    ConsultResult result;

    size_t b64Capacity = ((pcmLen + 2) / 3) * 4 + 1;
    char* b64 = (char*)malloc(b64Capacity);
    if (!b64) { LOGE("postConsultAudio: malloc failed"); return result; }

    size_t b64Len = 0;
    mbedtls_base64_encode((unsigned char*)b64, b64Capacity, &b64Len, pcmData, pcmLen);
    b64[b64Len] = '\0';

    JsonDocument doc;
    doc["device_id"]    = deviceId;
    doc["timestamp"]    = timestamp;
    doc["language"]     = language;
    doc["query_type"]   = queryType;
    doc["audio_base64"] = b64;
    free(b64);

    String body;
    serializeJson(doc, body);

    String response;
    int code = _postJson(BACKEND_CONSULT_AUDIO, body, response, CONSULT_HTTP_TIMEOUT_MS);
    result.http_code = code;

    if (code == 200) {
        JsonDocument resp;
        if (!deserializeJson(resp, response)) {
            strlcpy(result.consult_id,         resp["consult_id"]         | "", sizeof(result.consult_id));
            strlcpy(result.urgency_level,       resp["urgency_level"]      | "normal", sizeof(result.urgency_level));
            strlcpy(result.response_text,       resp["response_text"]      | "", sizeof(result.response_text));
            strlcpy(result.recommended_action,  resp["recommended_action"] | "", sizeof(result.recommended_action));
            result.ai_confidence = resp["ai_confidence"] | 0.0f;
            result.ok = true;
            LOGI("Consult OK. id=%s urgency=%s", result.consult_id, result.urgency_level);
        }
    } else {
        LOGE("postConsultAudio HTTP %d", code);
    }
    return result;
}

ConsultResult ApiClient::postConsultText(const char* deviceId,
                                         uint32_t    timestamp,
                                         const char* language,
                                         const char* queryType,
                                         const char* text,
                                         const char* contextHint) {
    ConsultResult result;
    if (!text || text[0] == '\0') {
        LOGE("postConsultText: empty text");
        return result;
    }

    JsonDocument doc;
    doc["device_id"]  = deviceId;
    doc["timestamp"]  = timestamp;
    doc["language"]   = language;
    doc["query_type"] = queryType;
    doc["text"]       = text;
    if (contextHint && contextHint[0] != '\0') {
        doc["context_hint"] = contextHint;
    }

    String body;
    serializeJson(doc, body);

    String response;
    int code = _postJson(BACKEND_CONSULT_TEXT, body, response, CONSULT_HTTP_TIMEOUT_MS);
    result.http_code = code;

    if (code == 200) {
        JsonDocument resp;
        if (!deserializeJson(resp, response)) {
            strlcpy(result.consult_id,         resp["consult_id"]         | "", sizeof(result.consult_id));
            strlcpy(result.urgency_level,      resp["urgency_level"]      | "normal", sizeof(result.urgency_level));
            strlcpy(result.response_text,      resp["response_text"]      | "", sizeof(result.response_text));
            strlcpy(result.recommended_action, resp["recommended_action"] | "", sizeof(result.recommended_action));
            result.ai_confidence = resp["ai_confidence"] | 0.0f;
            result.ok = true;
            LOGI("Text consult OK. id=%s urgency=%s", result.consult_id, result.urgency_level);
        }
    } else {
        LOGE("postConsultText HTTP %d", code);
    }
    return result;
}

// ─── getTTSAudio ──────────────────────────────────────────────────────────────
int ApiClient::_getBinary(const char* path, uint8_t** dataOut, size_t* lenOut,
                           uint32_t timeoutMs) {
    WiFiClientSecure client;
    _configureClient(client);

    HTTPClient http;
    String url = String(_baseUrl) + path;
    http.begin(client, url);
    http.setTimeout(timeoutMs > 0 ? timeoutMs : HTTP_TIMEOUT_MS);

    if (_token[0] != '\0') {
        http.addHeader("Authorization", String("Bearer ") + _token);
    }

    int code = http.GET();
    if (code == 200) {
        int contentLen = http.getSize();
        // Prefer PSRAM for large buffers; dynamic growth avoids silent truncation.
        size_t bufSize = (contentLen > 0) ? (size_t)contentLen : 64 * 1024;
        const size_t maxBufSize = 4 * 1024 * 1024;
        uint8_t* buf = nullptr;
#if defined(BOARD_HAS_PSRAM)
        buf = (uint8_t*)ps_malloc(bufSize);
#endif
        if (!buf) buf = (uint8_t*)malloc(bufSize);
        if (!buf) { LOGE("getTTS: malloc %u bytes failed", bufSize); http.end(); return -1; }

        WiFiClient* stream = http.getStreamPtr();
        size_t written = 0;
        uint32_t deadline = millis() + (timeoutMs > 0 ? timeoutMs : TTS_HTTP_TIMEOUT_MS);
        while ((contentLen < 0 || written < (size_t)contentLen) && millis() < deadline) {
            if (stream->available()) {
                if (written >= bufSize) {
                    if (bufSize >= maxBufSize) {
                        LOGE("getTTS: reached max buffer size (%u bytes)", maxBufSize);
                        break;
                    }

                    size_t newSize = bufSize * 2;
                    if (newSize > maxBufSize) newSize = maxBufSize;
                    uint8_t* grown = (uint8_t*)realloc(buf, newSize);
                    if (!grown) {
                        LOGE("getTTS: realloc failed (%u -> %u)", bufSize, newSize);
                        break;
                    }
                    buf = grown;
                    bufSize = newSize;
                }

                int c = stream->read(buf + written, bufSize - written);
                if (c > 0) written += c;
            } else {
                delay(5);
            }
        }
        *dataOut = buf;
        *lenOut  = written;
        LOGI("TTS audio received: %u bytes", written);
    }
    http.end();
    return code;
}

TtsResult ApiClient::getTTSAudio(const char* consultId) {
    TtsResult result;
    char path[80];
    snprintf(path, sizeof(path), "/consult/%s/tts", consultId);

    int code = _getBinary(path, &result.data, &result.len, TTS_HTTP_TIMEOUT_MS);
    result.http_code = code;
    result.ok = (code == 200 && result.data && result.len > 0);
    if (!result.ok) LOGE("getTTSAudio HTTP %d", code);
    return result;
}
