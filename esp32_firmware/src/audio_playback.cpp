/**
 * audio_playback.cpp — Reproducción de audio por I2S.
 *
 * ESP32-S3 (ESP32_S3 definido):
 *   Usa I2S_NUM_1 en modo maestro TX hacia un amplificador I2S externo
 *   (p.ej. MAX98357A). Pines definidos en config.h como I2S_OUT_BCK_PIN,
 *   I2S_OUT_WS_PIN, I2S_OUT_DATA_PIN.
 *
 * ESP32-CAM (legacy):
 *   Usa I2S_NUM_1 con DAC interno (GPIO25 / GPIO26).
 */
#include "audio_playback.h"
#include <driver/i2s.h>
#include "include/config.h"

static constexpr i2s_port_t I2S_OUT_PORT = I2S_NUM_1;

bool AudioPlayback::begin(uint32_t sampleRate) {
    i2s_config_t cfg = {};
    cfg.sample_rate          = sampleRate;
    cfg.bits_per_sample      = I2S_BITS_PER_SAMPLE_16BIT;
    cfg.channel_format       = I2S_CHANNEL_FMT_ONLY_LEFT;
    cfg.intr_alloc_flags     = ESP_INTR_FLAG_LEVEL1;
    cfg.dma_buf_count        = 8;
    cfg.dma_buf_len          = 512;
    cfg.use_apll             = false;
    cfg.tx_desc_auto_clear   = true;

#ifdef ESP32_S3
    // Modo I2S estándar hacia DAC externo (MAX98357A)
    cfg.mode                 = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX);
    cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;

    esp_err_t err = i2s_driver_install(I2S_OUT_PORT, &cfg, 0, nullptr);
    if (err != ESP_OK) { LOGE("AudioPlayback init failed: %d", err); return false; }

    i2s_pin_config_t pins = {};
    pins.bck_io_num    = I2S_OUT_BCK_PIN;
    pins.ws_io_num     = I2S_OUT_WS_PIN;
    pins.data_out_num  = I2S_OUT_DATA_PIN;
    pins.data_in_num   = I2S_PIN_NO_CHANGE;
    i2s_set_pin(I2S_OUT_PORT, &pins);
    LOGI("AudioPlayback ready (I2S external DAC) at %u Hz", sampleRate);
#else
    // Modo DAC interno del ESP32 original (GPIO25 / GPIO26)
    cfg.mode                 = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX | I2S_MODE_DAC_BUILT_IN);
    cfg.communication_format = I2S_COMM_FORMAT_STAND_MSB;

    esp_err_t err = i2s_driver_install(I2S_OUT_PORT, &cfg, 0, nullptr);
    if (err != ESP_OK) { LOGE("AudioPlayback init failed: %d", err); return false; }

    i2s_set_dac_mode(I2S_DAC_CHANNEL_BOTH_EN);
    LOGI("AudioPlayback ready (DAC interno) at %u Hz", sampleRate);
#endif

    return true;
}

void AudioPlayback::play(const uint8_t* pcmData, size_t len) {
    size_t written = 0;
    i2s_write(I2S_OUT_PORT, pcmData, len, &written, pdMS_TO_TICKS(1500));
    LOGD("AudioPlayback: %u/%u bytes written", written, len);
}

void AudioPlayback::end() {
    i2s_driver_uninstall(I2S_OUT_PORT);
}
