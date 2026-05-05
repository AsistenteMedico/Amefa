#pragma once
#include <Arduino.h>
#include "esp_camera.h"

class CameraCapture {
public:
    // Initialise OV2640 camera. Returns false on error.
    bool begin();

    // Capture one JPEG frame. Returns pointer to JPEG bytes and sets outLen.
    // The returned pointer is owned by the camera driver — copy before next call.
    const uint8_t* capture(size_t& outLen);

    // Release the last captured frame buffer back to the driver.
    void releaseFrame();

    void end();

private:
    camera_fb_t* _fb = nullptr;
};
