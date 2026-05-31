#pragma once
#include <Arduino.h>

// ─── Resultado genérico (audio crudo / imagen) ────────────────────────────────
struct ApiResult {
    bool    ok            = false;
    char    record_id[37] = {0};   // UUID v4 from server
    char    ai_label[32]  = {0};
    float   ai_confidence = 0.0f;
    int     http_code     = 0;
};

// ─── Resultado de consulta clínica (/consult/audio) ───────────────────────────
struct ConsultResult {
    bool    ok                      = false;
    int     http_code               = 0;
    char    consult_id[37]          = {0};   // UUID para llamar /tts
    char    urgency_level[16]       = {0};   // "normal" | "urgent" | "emergency"
    char    response_text[512]      = {0};   // respuesta al paciente (truncada 511 chars)
    char    recommended_action[256] = {0};
    float   ai_confidence           = 0.0f;
};

// ─── Resultado de síntesis de voz (/consult/{id}/tts) ─────────────────────────
struct TtsResult {
    bool     ok        = false;
    int      http_code = 0;
    uint8_t* data      = nullptr;  // heap-allocated (PSRAM si disponible); liberar con free()
    size_t   len       = 0;
};

class ApiClient {
public:
    // Must be called once before any other method.
    void begin(const char* baseUrl);

    // Request a JWT from POST /auth/token.
    bool authenticate(const char* deviceId);

    // Returns true if a valid, non-expired token is held.
    bool hasValidToken() const;

    // POST /audio  — raw PCM 16-bit little-endian, base64-encoded internally.
    ApiResult postAudio(const char* deviceId,
                        uint32_t    timestamp,
                        uint16_t    sampleRate,
                        uint8_t     channels,
                        const uint8_t* pcmData,
                        size_t      pcmLen);

    // POST /image  — raw JPEG bytes, base64-encoded internally.
    ApiResult postImage(const char* deviceId,
                        uint32_t    timestamp,
                        const uint8_t* jpegData,
                        size_t      jpegLen);

    // POST /consult/audio — consulta clínica completa (STT->RAG->LLM pipeline).
    // Timeout largo (CONSULT_HTTP_TIMEOUT_MS) porque LLM puede tardar ~30 s.
    ConsultResult postConsultAudio(const char* deviceId,
                                   uint32_t    timestamp,
                                   const char* language,
                                   const char* queryType,
                                   const uint8_t* pcmData,
                                   size_t      pcmLen);

    // POST /consult/text — consulta textual directa al backend clínico.
    ConsultResult postConsultText(const char* deviceId,
                                  uint32_t    timestamp,
                                  const char* language,
                                  const char* queryType,
                                  const char* text,
                                  const char* contextHint = nullptr);

    // GET /consult/{consult_id}/tts — obtiene audio WAV de la respuesta clínica.
    // TtsResult.data debe liberarse con free() cuando ya no se necesite.
    TtsResult getTTSAudio(const char* consultId);

    // GET /health — returns true if server responds 200.
    bool checkHealth();

private:
    char     _baseUrl[128] = {0};
    char     _token[512]   = {0};
    uint32_t _tokenExpiry  = 0;

    // POST helper; returns HTTP status code.
    int _postJson(const char* path, const String& body, String& responseOut,
                  uint32_t timeoutMs = 0);

    // GET binary helper; allocates buffer (PSRAM when available).
    int _getBinary(const char* path, uint8_t** dataOut, size_t* lenOut,
                   uint32_t timeoutMs = 0);
};
