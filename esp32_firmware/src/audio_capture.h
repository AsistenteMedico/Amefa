#pragma once
#include <Arduino.h>
#include <driver/i2s.h>

class AudioCapture {
public:
    // Initialise I2S peripheral. Returns false on error.
    bool begin();

    // Capture durationMs of audio into an internal PSRAM buffer.
    // Returns pointer to PCM data and writes byte count to outLen.
    // Caller must NOT free the pointer; it is reused on the next call.
    const uint8_t* capture(uint32_t durationMs, size_t& outLen);

    void end();

private:
    uint8_t* _buf    = nullptr;
    size_t   _bufLen = 0;
};
