"""
AI Engine — deterministic stub.

Returns typed (label, confidence) tuples consumed by processors.
Replace the bodies with real model calls when the ML pipeline is ready;
the processors and tests remain unchanged.
"""


def classify_audio(raw: bytes, sample_rate: int, channels: int) -> tuple[str, float]:
    """Classify raw PCM audio (16-bit little-endian)."""
    if len(raw) == 0:
        return "silence", 0.99

    # Energy proxy: mean absolute value of signed 16-bit samples.
    import struct

    n_samples = len(raw) // 2
    samples = struct.unpack_from(f"<{n_samples}h", raw, 0)
    mean_energy = sum(abs(s) for s in samples) / max(n_samples, 1)

    if mean_energy > 3000:
        return "speech", 0.80
    if mean_energy > 300:
        return "noise", 0.65
    return "silence", 0.90


def classify_image(raw: bytes, fmt: str) -> tuple[str, float]:
    """Classify image from raw bytes."""
    size_kb = len(raw) / 1024

    if size_kb < 2:
        return "blank", 0.92
    if size_kb < 20:
        return "low_activity", 0.72
    return "activity_detected", 0.68
