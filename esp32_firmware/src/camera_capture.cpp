#include "camera_capture.h"
#include "include/config.h"

bool CameraCapture::begin() {
    camera_config_t cfg = {};
    cfg.ledc_channel = LEDC_CHANNEL_0;
    cfg.ledc_timer   = LEDC_TIMER_0;
    cfg.pin_d0       = CAM_PIN_D0;
    cfg.pin_d1       = CAM_PIN_D1;
    cfg.pin_d2       = CAM_PIN_D2;
    cfg.pin_d3       = CAM_PIN_D3;
    cfg.pin_d4       = CAM_PIN_D4;
    cfg.pin_d5       = CAM_PIN_D5;
    cfg.pin_d6       = CAM_PIN_D6;
    cfg.pin_d7       = CAM_PIN_D7;
    cfg.pin_xclk     = CAM_PIN_XCLK;
    cfg.pin_pclk     = CAM_PIN_PCLK;
    cfg.pin_vsync    = CAM_PIN_VSYNC;
    cfg.pin_href     = CAM_PIN_HREF;
    cfg.pin_sccb_sda = CAM_PIN_SIOD;
    cfg.pin_sccb_scl = CAM_PIN_SIOC;
    cfg.pin_pwdn     = CAM_PIN_PWDN;
    cfg.pin_reset    = CAM_PIN_RESET;
    cfg.xclk_freq_hz = CAM_XCLK_FREQ_HZ;
    cfg.pixel_format = PIXFORMAT_JPEG;

    // Use PSRAM for large frame buffers
    if (psramFound()) {
        cfg.frame_size   = FRAMESIZE_VGA;   // 640×480
        cfg.jpeg_quality = 12;              // 0–63, lower = better
        cfg.fb_count     = 2;
        cfg.fb_location  = CAMERA_FB_IN_PSRAM;
    } else {
        cfg.frame_size   = FRAMESIZE_QVGA;  // 320×240
        cfg.jpeg_quality = 20;
        cfg.fb_count     = 1;
        cfg.fb_location  = CAMERA_FB_IN_DRAM;
    }
    cfg.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

    esp_err_t err = esp_camera_init(&cfg);
    if (err != ESP_OK) {
        LOGE("Camera init failed: 0x%x", err);
        return false;
    }
    LOGI("Camera ready. %s", psramFound() ? "VGA/PSRAM" : "QVGA/DRAM");
    return true;
}

const uint8_t* CameraCapture::capture(size_t& outLen) {
    if (_fb) {
        esp_camera_fb_return(_fb);
        _fb = nullptr;
    }
    _fb = esp_camera_fb_get();
    if (!_fb) {
        LOGE("Camera frame capture failed");
        outLen = 0;
        return nullptr;
    }
    outLen = _fb->len;
    LOGD("CameraCapture: %u bytes JPEG", _fb->len);
    return _fb->buf;
}

void CameraCapture::releaseFrame() {
    if (_fb) {
        esp_camera_fb_return(_fb);
        _fb = nullptr;
    }
}

void CameraCapture::end() {
    releaseFrame();
    esp_camera_deinit();
}
