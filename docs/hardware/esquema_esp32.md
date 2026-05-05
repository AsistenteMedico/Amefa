# ESP32-CAM AI Thinker — Hardware Reference

## Pinout completo del módulo

```
                    ┌─────────────────────┐
             GND ───┤  1              40  ├─── 3V3
             3V3 ───┤  2              39  ├─── GND
              IO0 ──┤  3  ESP32-CAM   38  ├─── GPIO16 (PSRAM CLK)
             GND ───┤  4   AI Thinker 37  ├─── GPIO17 (PSRAM CS)
              U0T ──┤  5              36  ├─── GPIO36 (CAM_D4 / SVP)
              U0R ──┤  6              35  ├─── GPIO39 (CAM_D5 / SVN)
             IO4* ──┤  7    (OV2640)  34  ├─── GPIO34 (CAM_D6)
              IO2 ──┤  8              33  ├─── GPIO35 (CAM_D7)
             IO14 ──┤  9              32  ├─── GPIO32 (CAM_PWDN / I2S_SD)
             IO15 ──┤ 10              31  ├─── GPIO33 (LED Flash)
              IO1 ──┤ 11              30  ├─── GPIO22 (CAM_PCLK)
              IO3 ──┤ 12              29  ├─── GPIO21 (CAM_D3)
             IO21 ──┤ 13              28  ├─── GPIO19 (CAM_D2)
             IO19 ──┤ 14              27  ├─── GPIO18 (CAM_D1)
             IO18 ──┤ 15              26  ├─── GPIO5  (CAM_D0)
              IO5 ──┤ 16              25  ├─── GPIO25 (CAM_VSYNC / I2S_WS_OUT)
             IO25 ──┤ 17              24  ├─── GPIO23 (CAM_HREF)
             IO26 ──┤ 18              23  ├─── GPIO27 (CAM_SIOC)
             IO27 ──┤ 19              22  ├─── GPIO26 (CAM_SIOD)
             IO23 ──┤ 20              21  ├─── GPIO0  (CAM_XCLK / BOOT)
                    └─────────────────────┘

  * IO4 controla la luz LED Flash integrada (activa en HIGH)
```

---

## Cámara OV2640 — Conexiones internas

| Señal | GPIO | Descripción |
|---|---|---|
| `PWDN` | 32 | Power down (HIGH = apagada) |
| `RESET` | — | Reset por software (`-1`) |
| `XCLK` | 0 | Reloj maestro para el sensor |
| `SIOD` | 26 | SCCB Data (I2C-like) |
| `SIOC` | 27 | SCCB Clock |
| `D7` | 35 | Datos pixel bit 7 (MSB) |
| `D6` | 34 | Datos pixel bit 6 |
| `D5` | 39 | Datos pixel bit 5 |
| `D4` | 36 | Datos pixel bit 4 |
| `D3` | 21 | Datos pixel bit 3 |
| `D2` | 19 | Datos pixel bit 2 |
| `D1` | 18 | Datos pixel bit 1 |
| `D0` | 5 | Datos pixel bit 0 (LSB) |
| `VSYNC` | 25 | Sincronismo vertical |
| `HREF` | 23 | Sincronismo horizontal |
| `PCLK` | 22 | Pixel clock |

---

## Micrófono I2S — Conexiones externas

> El GPIO32 está compartido entre `CAM_PWDN` y `I2S_SD`.
> La cámara debe estar en **power-down** (`GPIO32 = HIGH`) antes de activar el I2S.

Micrófono recomendado: **INMP441** (I2S digital, 3.3 V, SNR 61 dB)

```
ESP32-CAM          INMP441
─────────          ───────
GPIO14 ──────────► SCK  (I2S bit clock)
GPIO15 ──────────► WS   (I2S word select / left-right clock)
GPIO32 ◄────────── SD   (I2S serial data — ¡solo cuando PWDN=HIGH!)
3V3    ──────────► VDD
GND    ──────────► GND
GND    ──────────► L/R  (conectar a GND para canal izquierdo)
```

| Parámetro | Valor |
|---|---|
| Puerto I2S | I2S_NUM_0 |
| BCK pin | GPIO14 |
| WS pin | GPIO15 |
| DATA_IN pin | GPIO32 |
| Frecuencia de muestreo | 16 000 Hz |
| Bits por muestra | 16 |
| Canales | 1 (mono, canal izquierdo) |

---

## Servo — Conexiones externas

Servo recomendado: **SG90** (5 V, 180°, 1–2 kg·cm)

```
ESP32-CAM          SG90
─────────          ────
GPIO13 ──────────► Señal PWM (cable naranja/amarillo)
5V ext ──────────► VCC    (cable rojo — NO usar el 3V3 del ESP32)
GND    ──────────► GND    (cable marrón/negro)
```

> **IMPORTANTE**: El servo debe alimentarse desde una fuente de 5 V externa.
> Alimentarlo desde el pin 3V3 del ESP32-CAM puede causar brownouts y reinicios.

| Parámetro | Valor |
|---|---|
| Pin señal | GPIO13 |
| Frecuencia PWM | 50 Hz |
| Pulso mínimo | 500 µs (0°) |
| Pulso máximo | 2 400 µs (180°) |

---

## Alimentación

| Fuente | Voltaje | Corriente mínima |
|---|---|---|
| Módulo ESP32-CAM | 5 V (pin 5V) | 500 mA (picos en WiFi) |
| Micrófono INMP441 | 3.3 V (interno) | < 5 mA |
| Servo SG90 | 5 V (externo) | 250 mA pico |

Recomendado: fuente regulada 5 V / 2 A con condensador de desacoplo 100 µF / 10 V en los pines de alimentación.

---

## Requisitos de flash y RAM

| Recurso | Uso típico | Disponible |
|---|---|---|
| Flash | ~1.5 MB (firmware) | 4 MB (partición `huge_app`) |
| PSRAM | ~300 KB (frame buffer VGA) | 4 MB (PSRAM externo) |
| DRAM | ~80 KB | ~320 KB |

Partición recomendada: `huge_app.csv` (configurado en `platformio.ini`).

---

## Notas de programación

1. **IO0 debe estar en LOW** durante el flash (conectar a GND momentáneamente).
2. **Velocidad de subida**: `upload_speed = 921600` (configurado en `platformio.ini`).
3. **Monitor serie**: 115200 baudios.
4. **Resetear** tras el flash: desconectar IO0 de GND y pulsar EN.
