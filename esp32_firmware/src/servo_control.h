#pragma once
#include <Arduino.h>
#include <ESP32Servo.h>

class ServoControl {
public:
    void begin(int pin);
    // angle: 0–180 degrees
    void setAngle(int angle);
    int  currentAngle() const { return _angle; }
    void detach();

private:
    Servo _servo;
    int   _angle = 90;
};
