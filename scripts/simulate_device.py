#!/usr/bin/env python3
"""
simulate_device.py — Software simulator for the ESP32-CAM device.

Mimics the full firmware cycle without real hardware:
  1. GET /health  — verify backend is reachable
  2. POST /auth/token  — obtain JWT (uses DEVICE_ID as subject)
  3. POST /audio  — send synthetic PCM sine-wave (500 ms @ 16 kHz, mono)
  4. POST /image  — send a minimal valid JPEG (1×1 pixel)
  5. Print structured results

Usage:
    python scripts/simulate_device.py

Environment variables:
    BACKEND_URL     — default: https://localhost (self-signed cert accepted)
    DEVICE_ID       — default: simulator-001
    VERIFY_SSL      — set to "true" to enable certificate verification
"""

import base64
import io
import json
import math
import os
import struct
import sys
import time
import urllib.request
import urllib.error
import ssl

# ─── Configuration ────────────────────────────────────────────────────────────

BACKEND_URL = os.environ.get("BACKEND_URL", "https://localhost").rstrip("/")
DEVICE_ID   = os.environ.get("DEVICE_ID",   "simulator-001")
VERIFY_SSL  = os.environ.get("VERIFY_SSL",  "false").lower() == "true"

SAMPLE_RATE = 16000
CHANNELS    = 1
DURATION_MS = 500  # ms

# ─── SSL context ──────────────────────────────────────────────────────────────

def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not VERIFY_SSL:
        ctx.check_hostname = False
        ctx.verify_mode    = ssl.CERT_NONE
    return ctx

SSL_CTX = _ssl_context()

# ─── HTTP helpers ─────────────────────────────────────────────────────────────

def _post(path: str, payload: dict, token: str | None = None) -> dict:
    url  = BACKEND_URL + path
    data = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, context=SSL_CTX, timeout=10) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")
        print(f"[ERROR] POST {path} → HTTP {exc.code}: {body}", file=sys.stderr)
        sys.exit(1)


def _get(path: str) -> dict:
    url = BACKEND_URL + path
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, context=SSL_CTX, timeout=10) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        print(f"[ERROR] GET {path} → HTTP {exc.code}", file=sys.stderr)
        sys.exit(1)

# ─── Audio synthesis ──────────────────────────────────────────────────────────

def _generate_pcm_sine(frequency: int = 440) -> bytes:
    """Generate a 16-bit signed PCM sine wave (single cycle × many samples)."""
    n_samples = SAMPLE_RATE * DURATION_MS // 1000
    samples   = [
        int(32767 * math.sin(2 * math.pi * frequency * i / SAMPLE_RATE))
        for i in range(n_samples)
    ]
    return struct.pack(f"<{n_samples}h", *samples)


# ─── Minimal JPEG (1×1 red pixel) ─────────────────────────────────────────────

_MINIMAL_JPEG_1X1 = bytes([
    0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46,
    0x49, 0x46, 0x00, 0x01, 0x01, 0x00, 0x00, 0x01,
    0x00, 0x01, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
    0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08,
    0x07, 0x07, 0x07, 0x09, 0x09, 0x08, 0x0A, 0x0C,
    0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
    0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D,
    0x1A, 0x1C, 0x1C, 0x20, 0x24, 0x2E, 0x27, 0x20,
    0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
    0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27,
    0x39, 0x3D, 0x38, 0x32, 0x3C, 0x2E, 0x33, 0x34,
    0x32, 0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01,
    0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0xFF, 0xC4,
    0x00, 0x1F, 0x00, 0x00, 0x01, 0x05, 0x01, 0x01,
    0x01, 0x01, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x01, 0x02, 0x03, 0x04,
    0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0xFF,
    0xC4, 0x00, 0xB5, 0x10, 0x00, 0x02, 0x01, 0x03,
    0x03, 0x02, 0x04, 0x03, 0x05, 0x05, 0x04, 0x04,
    0x00, 0x00, 0x01, 0x7D, 0x01, 0x02, 0x03, 0x00,
    0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06,
    0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32,
    0x81, 0x91, 0xA1, 0x08, 0x23, 0x42, 0xB1, 0xC1,
    0x15, 0x52, 0xD1, 0xF0, 0x24, 0x33, 0x62, 0x72,
    0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A,
    0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x34, 0x35,
    0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45,
    0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55,
    0x56, 0x57, 0x58, 0x59, 0x5A, 0x63, 0x64, 0x65,
    0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75,
    0x76, 0x77, 0x78, 0x79, 0x7A, 0x83, 0x84, 0x85,
    0x86, 0x87, 0x88, 0x89, 0x8A, 0x92, 0x93, 0x94,
    0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3,
    0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xB2,
    0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBA,
    0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9,
    0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8,
    0xD9, 0xDA, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6,
    0xE7, 0xE8, 0xE9, 0xEA, 0xF1, 0xF2, 0xF3, 0xF4,
    0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA, 0xFF, 0xDA,
    0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00,
    0xFB, 0xD3, 0xFF, 0xD9,
])

# ─── Main simulation cycle ─────────────────────────────────────────────────────

def main() -> None:
    print(f"Healthcare Device Simulator")
    print(f"  Backend : {BACKEND_URL}")
    print(f"  Device  : {DEVICE_ID}")
    print(f"  SSL     : {'verified' if VERIFY_SSL else 'self-signed accepted'}")
    print()

    # 1. Health check
    print("[1/4] GET /health ...")
    health = _get("/health")
    assert health.get("status") == "ok", f"Unexpected health response: {health}"
    print(f"      ✓ {health}")

    # 2. Authenticate
    print("[2/4] POST /auth/token ...")
    token_resp = _post("/auth/token", {"subject": DEVICE_ID})
    token      = token_resp["access_token"]
    expires_in = token_resp.get("expires_in", "?")
    print(f"      ✓ token obtained (expires_in={expires_in}s)")

    # 3. POST /audio
    print("[3/4] POST /audio (sine 440 Hz, 500 ms, 16 kHz mono) ...")
    pcm_bytes  = _generate_pcm_sine(frequency=440)
    audio_b64  = base64.b64encode(pcm_bytes).decode()
    ts         = int(time.time())

    audio_result = _post("/audio", {
        "device_id":    DEVICE_ID,
        "timestamp":    ts,
        "sample_rate":  SAMPLE_RATE,
        "channels":     CHANNELS,
        "audio_base64": audio_b64,
    }, token=token)

    print(f"      ✓ status={audio_result['status']}")
    print(f"        record_id={audio_result['record_id']}")
    print(f"        duration={audio_result['duration_seconds']:.3f}s")
    print(f"        ai_label={audio_result['ai_label']}  conf={audio_result['ai_confidence']:.2f}")

    # 4. POST /image
    print("[4/4] POST /image (1×1 JPEG) ...")
    image_b64  = base64.b64encode(_MINIMAL_JPEG_1X1).decode()

    image_result = _post("/image", {
        "device_id":    DEVICE_ID,
        "timestamp":    ts,
        "format":       "jpeg",
        "image_base64": image_b64,
    }, token=token)

    print(f"      ✓ status={image_result['status']}")
    print(f"        record_id={image_result['record_id']}")
    print(f"        size_bytes={image_result['size_bytes']}")
    print(f"        dimensions={image_result['width']}×{image_result['height']}")
    print(f"        ai_label={image_result['ai_label']}  conf={image_result['ai_confidence']:.2f}")

    print()
    print("Simulation complete.")


if __name__ == "__main__":
    main()
