#include "audio_capture.h"
#include "include/config.h"

bool AudioCapture::begin() {
    i2s_config_t cfg = {
        .mode                 = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),
        .sample_rate          = AUDIO_SAMPLE_RATE,
        .bits_per_sample      = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format       = I2S_CHANNEL_FMT_ONLY_LEFT,
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,
        .intr_alloc_flags     = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count        = 8,
        .dma_buf_len          = 512,
        .use_apll             = false,
        .tx_desc_auto_clear   = false,
        .fixed_mclk           = 0,
    };

    i2s_pin_config_t pins = {
        .bck_io_num   = I2S_SCK_PIN,
        .ws_io_num    = I2S_WS_PIN,
        .data_out_num = I2S_PIN_NO_CHANGE,
        .data_in_num  = I2S_SD_PIN,
    };

    esp_err_t err = i2s_driver_install(I2S_PORT, &cfg, 0, nullptr);
    if (err != ESP_OK) {
        LOGE("I2S driver install failed: %d", err);
        return false;
    }
    err = i2s_set_pin(I2S_PORT, &pins);
    if (err != ESP_OK) {
        LOGE("I2S set pin failed: %d", err);
        i2s_driver_uninstall(I2S_PORT);
        return false;
    }
    LOGI("AudioCapture ready. %d Hz / %d ch", AUDIO_SAMPLE_RATE, AUDIO_CHANNELS);
    return true;
}

const uint8_t* AudioCapture::capture(uint32_t durationMs, size_t& outLen) {
    // bytes = sample_rate * channels * bytes_per_sample * duration_s
    size_t needed = (size_t)AUDIO_SAMPLE_RATE * AUDIO_CHANNELS * 2 * durationMs / 1000;

    if (needed > _bufLen) {
        free(_buf);
        _buf = (uint8_t*)ps_malloc(needed);  // allocate from PSRAM
        if (!_buf) {
            _buf = (uint8_t*)malloc(needed);
            if (!_buf) {
                LOGE("AudioCapture: allocation failed (%u bytes)", needed);
                outLen = 0;
                return nullptr;
            }
        }
        _bufLen = needed;
    }

    size_t bytesRead = 0;
    esp_err_t err = i2s_read(I2S_PORT, _buf, needed, &bytesRead, pdMS_TO_TICKS(durationMs + 200));
    if (err != ESP_OK) {
        LOGE("i2s_read error: %d", err);
        outLen = 0;
        return nullptr;
    }
    outLen = bytesRead;
    LOGD("AudioCapture: %u bytes captured (%u ms)", bytesRead, durationMs);
    return _buf;
}

void AudioCapture::end() {
    i2s_driver_uninstall(I2S_PORT);
    free(_buf);
    _buf    = nullptr;
    _bufLen = 0;
}
