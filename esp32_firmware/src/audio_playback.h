#pragma once
#include <Arduino.h>

class AudioPlayback {
public:
    // Inicializa I2S de salida.
    // ESP32-S3: usa I2S hacia DAC externo MAX98357A (pines I2S_OUT_*).
    // ESP32-CAM: usa DAC interno (GPIO25/26).
    bool begin(uint32_t sampleRate = 16000);

    // Reproduce buffer PCM 16-bit little-endian.
    void play(const uint8_t* pcmData, size_t len);

    void end();
};
