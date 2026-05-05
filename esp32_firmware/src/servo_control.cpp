#include "servo_control.h"
#include "include/config.h"

void ServoControl::begin(int pin) {
    _servo.setPeriodHertz(SERVO_FREQ_HZ);
    _servo.attach(pin, SERVO_MIN_US, SERVO_MAX_US);
    setAngle(90);  // centre on startup
    LOGI("Servo ready on pin %d", pin);
}

void ServoControl::setAngle(int angle) {
    _angle = constrain(angle, 0, 180);
    _servo.write(_angle);
    LOGD("Servo -> %d°", _angle);
}

void ServoControl::detach() {
    _servo.detach();
}
