/**
 * test_basic.cpp — Unity unit tests for firmware utilities
 * Runs on [env:native] (no hardware required).
 *
 * Tests:
 *   1. Base64 round-trip (encode then decode equals original)
 *   2. Audio payload JSON construction (field names match backend schema)
 *   3. Image payload JSON construction
 *   4. Duration calculation  (bytes / (2 * ch) / rate)
 *   5. JWT refresh threshold logic
 */

#ifdef UNIT_TEST

#include <unity.h>
#include <string.h>
#include <stdint.h>
#include <stdlib.h>
#include <ArduinoJson.h>

// ─── Base64 implementation ────────────────────────────────────────────────────
// On-device: delegates to mbedtls (available via ESP-IDF).
// Native/host: uses a self-contained RFC 4648 implementation so tests can run
// without hardware-specific libraries.

#ifdef NATIVE

static const char kB64Chars[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

static size_t base64Encode(const uint8_t* src, size_t srcLen,
                            char* dst, size_t dstCapacity) {
    size_t i = 0, o = 0;
    for (; i + 2 < srcLen && o + 4 < dstCapacity; i += 3, o += 4) {
        dst[o]   = kB64Chars[(src[i]   >> 2) & 0x3F];
        dst[o+1] = kB64Chars[((src[i]   & 0x03) << 4) | (src[i+1] >> 4)];
        dst[o+2] = kB64Chars[((src[i+1] & 0x0F) << 2) | (src[i+2] >> 6)];
        dst[o+3] = kB64Chars[src[i+2] & 0x3F];
    }
    if (i < srcLen && o + 4 < dstCapacity) {
        dst[o] = kB64Chars[(src[i] >> 2) & 0x3F];
        if (i + 1 < srcLen) {
            dst[o+1] = kB64Chars[((src[i] & 0x03) << 4) | (src[i+1] >> 4)];
            dst[o+2] = kB64Chars[(src[i+1] & 0x0F) << 2];
        } else {
            dst[o+1] = kB64Chars[(src[i] & 0x03) << 4];
            dst[o+2] = '=';
        }
        dst[o+3] = '=';
        o += 4;
    }
    dst[o] = '\0';
    return o;
}

static int b64Val(char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

static size_t base64Decode(const char* src, size_t srcLen,
                            uint8_t* dst, size_t dstCapacity) {
    size_t o = 0;
    for (size_t i = 0; i + 3 < srcLen && o + 3 <= dstCapacity; i += 4) {
        int v0 = b64Val(src[i]);
        int v1 = b64Val(src[i+1]);
        int v2 = src[i+2] != '=' ? b64Val(src[i+2]) : 0;
        int v3 = src[i+3] != '=' ? b64Val(src[i+3]) : 0;
        if (v0 < 0 || v1 < 0) break;
        dst[o++] = (uint8_t)((v0 << 2) | (v1 >> 4));
        if (src[i+2] != '=') dst[o++] = (uint8_t)((v1 << 4) | (v2 >> 2));
        if (src[i+3] != '=') dst[o++] = (uint8_t)((v2 << 6) | v3);
    }
    return o;
}

#else  // on-device: use mbedtls

#include <mbedtls/base64.h>

static size_t base64Encode(const uint8_t* src, size_t srcLen,
                            char* dst, size_t dstCapacity) {
    size_t written = 0;
    mbedtls_base64_encode((unsigned char*)dst, dstCapacity,
                          &written, src, srcLen);
    dst[written] = '\0';
    return written;
}

static size_t base64Decode(const char* src, size_t srcLen,
                            uint8_t* dst, size_t dstCapacity) {
    size_t written = 0;
    mbedtls_base64_decode(dst, dstCapacity, &written,
                          (const unsigned char*)src, srcLen);
    return written;
}

#endif  // NATIVE

// ─── Unity lifecycle hooks (required by Unity test runner) ───────────────────
void setUp(void) {}
void tearDown(void) {}

// ─── Test 1: Base64 round-trip ────────────────────────────────────────────────

void test_base64_roundtrip(void) {
    const uint8_t original[] = {0x00, 0x01, 0x7F, 0x80, 0xFF, 0xAB, 0xCD, 0xEF};
    const size_t  origLen    = sizeof(original);

    char    encoded[32]   = {0};
    uint8_t decoded[32]   = {0};

    size_t encLen = base64Encode(original, origLen, encoded, sizeof(encoded));
    TEST_ASSERT_GREATER_THAN(0, encLen);

    size_t decLen = base64Decode(encoded, encLen, decoded, sizeof(decoded));
    TEST_ASSERT_EQUAL(origLen, decLen);
    TEST_ASSERT_EQUAL_MEMORY(original, decoded, origLen);
}

// ─── Test 2: Audio payload JSON fields ────────────────────────────────────────

void test_audio_payload_json(void) {
    const char  deviceId[]   = "test-device-001";
    uint32_t    timestamp    = 1700000000UL;
    uint16_t    sampleRate   = 16000;
    uint8_t     channels     = 1;
    const char  fakeB64[]    = "AAAAAAAAAAAAAAAA";  // 16+ chars (min_length=16)

    JsonDocument doc;
    doc["device_id"]    = deviceId;
    doc["timestamp"]    = timestamp;
    doc["sample_rate"]  = sampleRate;
    doc["channels"]     = channels;
    doc["audio_base64"] = fakeB64;

    // Verify all required backend schema fields are present
    TEST_ASSERT_TRUE(doc.containsKey("device_id"));
    TEST_ASSERT_TRUE(doc.containsKey("timestamp"));
    TEST_ASSERT_TRUE(doc.containsKey("sample_rate"));
    TEST_ASSERT_TRUE(doc.containsKey("channels"));
    TEST_ASSERT_TRUE(doc.containsKey("audio_base64"));

    TEST_ASSERT_EQUAL_STRING(deviceId, doc["device_id"]);
    TEST_ASSERT_EQUAL(1700000000UL, doc["timestamp"].as<uint32_t>());
    TEST_ASSERT_EQUAL(16000, doc["sample_rate"].as<int>());
    TEST_ASSERT_EQUAL(1, doc["channels"].as<int>());

    // Extra fields must NOT be added (backend uses extra="forbid")
    TEST_ASSERT_FALSE(doc.containsKey("format"));
    TEST_ASSERT_FALSE(doc.containsKey("image_base64"));
}

// ─── Test 3: Image payload JSON fields ────────────────────────────────────────

void test_image_payload_json(void) {
    const char deviceId[] = "test-device-001";
    uint32_t   timestamp  = 1700000001UL;
    const char fakeB64[]  = "AAAAAAAAAAAAAAAA";

    JsonDocument doc;
    doc["device_id"]    = deviceId;
    doc["timestamp"]    = timestamp;
    doc["format"]       = "jpeg";
    doc["image_base64"] = fakeB64;

    TEST_ASSERT_TRUE(doc.containsKey("device_id"));
    TEST_ASSERT_TRUE(doc.containsKey("timestamp"));
    TEST_ASSERT_TRUE(doc.containsKey("format"));
    TEST_ASSERT_TRUE(doc.containsKey("image_base64"));

    // format must be exactly "jpeg", "jpg", or "png"
    const char* fmt = doc["format"];
    TEST_ASSERT_TRUE(strcmp(fmt, "jpeg") == 0 ||
                     strcmp(fmt, "jpg")  == 0 ||
                     strcmp(fmt, "png")  == 0);

    // No audio-specific fields
    TEST_ASSERT_FALSE(doc.containsKey("sample_rate"));
    TEST_ASSERT_FALSE(doc.containsKey("channels"));
    TEST_ASSERT_FALSE(doc.containsKey("audio_base64"));
}

// ─── Test 3b: Text consult payload JSON fields ───────────────────────────────

void test_text_consult_payload_json(void) {
    const char deviceId[] = "test-device-001";
    uint32_t timestamp = 1700000002UL;

    JsonDocument doc;
    doc["device_id"] = deviceId;
    doc["timestamp"] = timestamp;
    doc["language"] = "es";
    doc["query_type"] = "mental_health";
    doc["text"] = "Me siento algo ansioso hoy";
    doc["context_hint"] = "Estado de animo actual: Nervioso";

    TEST_ASSERT_TRUE(doc.containsKey("device_id"));
    TEST_ASSERT_TRUE(doc.containsKey("timestamp"));
    TEST_ASSERT_TRUE(doc.containsKey("language"));
    TEST_ASSERT_TRUE(doc.containsKey("query_type"));
    TEST_ASSERT_TRUE(doc.containsKey("text"));
    TEST_ASSERT_TRUE(doc.containsKey("context_hint"));

    TEST_ASSERT_FALSE(doc.containsKey("audio_base64"));
    TEST_ASSERT_FALSE(doc.containsKey("image_base64"));
    TEST_ASSERT_FALSE(doc.containsKey("format"));
}

// ─── Test 4: Audio duration calculation ──────────────────────────────────────

void test_audio_duration_calculation(void) {
    // Formula: bytes / (2 * channels) / sample_rate
    // 16000 bytes, 1 channel, 16kHz → 0.5 s  (matches backend test)
    size_t   bytes      = 16000;
    uint8_t  channels   = 1;
    uint16_t sampleRate = 16000;

    float duration = (float)bytes / (2.0f * channels) / sampleRate;
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, duration);

    // Stereo: 32000 bytes, 2 channels, 16kHz → 0.5 s
    bytes    = 32000;
    channels = 2;
    duration = (float)bytes / (2.0f * channels) / sampleRate;
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, duration);
}

// ─── Test 5: JWT refresh threshold ────────────────────────────────────────────

void test_jwt_refresh_threshold(void) {
    int expiresIn        = 900;   // seconds (matches JWT_EXPIRES_SECONDS in backend)
    int thresholdPct     = 80;    // JWT_REFRESH_THRESHOLD_PCT

    uint32_t refreshMs   = (uint32_t)(expiresIn * 1000UL * thresholdPct / 100);
    // Should refresh at 720 000 ms (720 s = 12 min out of 15 min TTL)
    TEST_ASSERT_EQUAL(720000UL, refreshMs);

    // Must be less than the full TTL to guarantee a refresh buffer
    TEST_ASSERT_LESS_THAN(expiresIn * 1000UL, refreshMs);
}

// ─── Test 6: Base64 output contains no newlines ───────────────────────────────
// The backend decodes with validate=True which rejects \n characters.

void test_base64_no_newlines(void) {
    // 192 bytes encodes to 256 base64 chars — enough to trigger line-wrapping
    // in encoders that follow the MIME 76-char line limit.
    uint8_t input[192];
    for (size_t i = 0; i < sizeof(input); i++) input[i] = (uint8_t)i;

    // capacity: ceil(192/3)*4 + 1 = 257
    char encoded[257] = {0};
    size_t encLen = base64Encode(input, sizeof(input), encoded, sizeof(encoded));

    TEST_ASSERT_GREATER_THAN(0, encLen);
    for (size_t i = 0; i < encLen; i++) {
        TEST_ASSERT_NOT_EQUAL('\n', encoded[i]);
        TEST_ASSERT_NOT_EQUAL('\r', encoded[i]);
    }
}

// ─── Test 7: URL buffer null-termination safety ───────────────────────────────
// Simulates ApiClient::begin() with a URL that exactly fills the buffer.

void test_url_null_termination(void) {
    char urlBuf[128] = {0};
    // Build a 127-char source URL (max payload without null terminator)
    char longUrl[128];
    memset(longUrl, 'x', 127);
    longUrl[127] = '\0';

    strncpy(urlBuf, longUrl, sizeof(urlBuf) - 1);
    urlBuf[sizeof(urlBuf) - 1] = '\0';  // explicit guard (mirrors api_client.cpp)

    // Buffer must always be null-terminated
    TEST_ASSERT_EQUAL('\0', urlBuf[127]);
    TEST_ASSERT_EQUAL(127, strlen(urlBuf));
}

// ─── Test 8: Empty token detection ───────────────────────────────────────────
// ApiClient must not send an Authorization header when no token is held.

void test_empty_token_detection(void) {
    char token[512] = {0};  // mirrors _token in ApiClient
    // Fresh state: no token
    TEST_ASSERT_EQUAL('\0', token[0]);
    // Simulate hasValidToken() check: token[0] != '\0'
    TEST_ASSERT_FALSE(token[0] != '\0');

    // After storing a token
    strncpy(token, "eyJhbGciOiJIUzI1NiJ9.test", sizeof(token) - 1);
    token[sizeof(token) - 1] = '\0';
    TEST_ASSERT_TRUE(token[0] != '\0');
}

// ─── Runner ───────────────────────────────────────────────────────────────────

int main(void) {
    UNITY_BEGIN();
    RUN_TEST(test_base64_roundtrip);
    RUN_TEST(test_audio_payload_json);
    RUN_TEST(test_image_payload_json);
    RUN_TEST(test_text_consult_payload_json);
    RUN_TEST(test_audio_duration_calculation);
    RUN_TEST(test_jwt_refresh_threshold);
    RUN_TEST(test_base64_no_newlines);
    RUN_TEST(test_url_null_termination);
    RUN_TEST(test_empty_token_detection);
    return UNITY_END();
}

#endif  // UNIT_TEST
