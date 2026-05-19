"""Input validation helpers for audio and image consult payloads."""

import base64
import io
import os
import time

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError


def _env_int(name: str, default: int, min_value: int = 1) -> int:
    """Read an integer env var and clamp it to a minimum safe value."""
    try:
        value = int(os.getenv(name, str(default)))
    except (ValueError, TypeError):
        value = default
    return max(min_value, value)


def max_audio_duration_seconds() -> int:
    """Return the maximum accepted PCM audio duration in seconds."""
    return _env_int("AI_INPUT_MAX_AUDIO_SECONDS", 20)


def max_audio_bytes() -> int:
    """Return the maximum accepted raw audio size in bytes.

    The default matches roughly 20 seconds of PCM16 mono at 16 kHz.
    """
    # Default matches ~20s PCM16 mono at 16kHz (20*16000*2 = 640000).
    return _env_int("AI_INPUT_MAX_AUDIO_BYTES", 640_000)


def max_image_bytes() -> int:
    """Return the maximum accepted encoded image size in bytes."""
    return _env_int("AI_INPUT_MAX_IMAGE_BYTES", 5 * 1024 * 1024)


def max_image_side_px() -> int:
    """Return the maximum allowed width or height for input images."""
    return _env_int("AI_INPUT_MAX_IMAGE_SIDE_PX", 1600)


def max_image_pixels() -> int:
    """Return the maximum allowed pixel count for input images."""
    return _env_int("AI_INPUT_MAX_IMAGE_PIXELS", 2_000_000)


def _validate_image_dimensions(width: int, height: int) -> None:
    """Reject images that exceed configured side or pixel-count limits."""
    max_side = max_image_side_px()
    if width > max_side or height > max_side:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "image_base64: resolucion excede el maximo permitido por lado "
                f"({width}x{height} > {max_side} px)"
            ),
        )

    pixel_count = width * height
    max_pixels = max_image_pixels()
    if pixel_count > max_pixels:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "image_base64: cantidad de pixeles excede el maximo permitido "
                f"({pixel_count} > {max_pixels})"
            ),
        )


def _save_preprocessed_image(
    img: Image.Image,
    *,
    width: int,
    height: int,
    source_format: str | None,
) -> bytes:
    """Resize and normalize an image according to OCR preprocessing settings."""
    max_side = max_image_side_px()
    max_pixels = max_image_pixels()
    use_grayscale = ocr_preprocess_grayscale_enabled()
    use_autocontrast = ocr_preprocess_autocontrast_enabled()
    use_threshold = ocr_preprocess_threshold_enabled()
    threshold_value = ocr_preprocess_threshold_value()

    scale = min(1.0, max_side / max(width, height))
    pixel_count = width * height
    if pixel_count > max_pixels:
        pixel_scale = (max_pixels / float(pixel_count)) ** 0.5
        scale = min(scale, pixel_scale)

    processed = img
    if scale < 1.0:
        resampling = Image.Resampling if hasattr(Image, "Resampling") else Image
        new_size = (
            max(1, int(round(width * scale))),
            max(1, int(round(height * scale))),
        )
        processed = img.resize(new_size, resampling.LANCZOS)

    if use_grayscale:
        processed = processed.convert("L")

    if use_autocontrast:
        processed = ImageOps.autocontrast(processed)

    if use_threshold:
        if processed.mode != "L":
            processed = processed.convert("L")
        processed = processed.point(lambda p: 255 if p >= threshold_value else 0)

    out = io.BytesIO()
    save_format = (source_format or "PNG").upper()
    if save_format not in {"JPEG", "PNG", "WEBP"}:
        save_format = "PNG"

    if save_format == "JPEG" and processed.mode not in {"L", "RGB"}:
        processed = processed.convert("RGB")

    processed.save(out, format=save_format)
    return out.getvalue()


def ocr_preprocess_grayscale_enabled() -> bool:
    """Return whether OCR preprocessing should convert images to grayscale."""
    return os.getenv("AI_OCR_PREPROCESS_GRAYSCALE", "false").lower() == "true"


def ocr_preprocess_autocontrast_enabled() -> bool:
    """Return whether OCR preprocessing should apply autocontrast."""
    return os.getenv("AI_OCR_PREPROCESS_AUTOCONTRAST", "false").lower() == "true"


def ocr_preprocess_threshold_enabled() -> bool:
    """Return whether OCR preprocessing should apply binary thresholding."""
    return os.getenv("AI_OCR_PREPROCESS_THRESHOLD_ENABLED", "false").lower() == "true"


def ocr_preprocess_threshold_value() -> int:
    """Return the clamped threshold value used by OCR preprocessing."""
    try:
        value = int(os.getenv("AI_OCR_PREPROCESS_THRESHOLD_VALUE", "160"))
    except (ValueError, TypeError):
        value = 160
    return max(0, min(value, 255))


# ─── Timestamp Validation ──────────────────────────────────────────────────────

def validate_timestamp(timestamp: int, label: str = "timestamp") -> None:
    """
    Validate Unix timestamp (seconds since epoch).
    
    - Must be positive (1970-01-01 or later)
    - Must not be in the future (allow +2 seconds for clock skew)
    - Practical bounds: 1970 to ~2200
    
    Args:
        timestamp: Unix timestamp (seconds)
        label: Field name for error messages
        
    Raises:
        HTTPException(422): If timestamp is invalid
    """
    now = time.time()
    max_future_tolerance = 2.0  # seconds, for clock skew
    
    if timestamp < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label}: timestamp no puede ser negativo (debe ser unix segundos >= 0)",
        )
    
    if timestamp > now + max_future_tolerance:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label}: timestamp en el futuro; usa unix timestamp actual en segundos (no milisegundos)",
        )


# ─── Base64 Validation (NO_WRAP format) ────────────────────────────────────────

def _validate_base64_no_wrap(b64_str: str) -> None:
    """
    Validate Base64 string is in NO_WRAP format (no newlines/spaces).
    
    Android must encode with Base64.NO_WRAP; backend rejects multi-line Base64
    to prevent encoding confusion and ensure client compatibility.
    
    Raises:
        HTTPException(422): If Base64 contains whitespace
    """
    if any(c in b64_str for c in ('\n', '\r', ' ', '\t')):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Base64: debe estar en formato NO_WRAP (sin espacios/saltos de línea); "
                   "ver android: Base64.NO_WRAP",
        )


# ─── Audio Decoding ────────────────────────────────────────────────────────────

def decode_audio_pcm_base64(audio_base64: str) -> bytes:
    """
    Decode audio from Base64-encoded PCM 16-bit little-endian.
    
    Args:
        audio_base64: Base64 string (NO_WRAP format)
        
    Returns:
        Raw bytes (PCM audio)
        
    Raises:
        HTTPException(422): If Base64/audio is invalid
    """
    _validate_base64_no_wrap(audio_base64)
    
    try:
        raw = base64.b64decode(audio_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: contenido no es Base64 valido",
        )

    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: el audio decodificado esta vacio",
        )

    # PCM 16-bit little-endian uses 2 bytes per sample.
    if len(raw) % 2 != 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="audio_base64: longitud de bytes impar; se esperan muestras PCM 16-bit",
        )

    return raw


def validate_audio_duration_bytes(raw: bytes, sample_rate: int, channels: int, label: str = "audio") -> float:
    """Validate decoded PCM audio duration against a configurable max."""
    if sample_rate <= 0 or channels <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label}: sample_rate/channels deben ser > 0",
        )

    bytes_per_sample = 2
    total_samples = len(raw) / (bytes_per_sample * channels)
    duration_seconds = total_samples / sample_rate

    max_seconds = float(max_audio_duration_seconds())
    if duration_seconds > max_seconds:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{label}: duracion excede el maximo permitido "
                f"({duration_seconds:.2f}s > {max_seconds:.0f}s)"
            ),
        )

    return round(duration_seconds, 6)


def validate_audio_max_bytes(raw: bytes, label: str = "audio") -> None:
    """Validate decoded audio size against the configured byte ceiling."""
    max_bytes = max_audio_bytes()
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"{label}: tamano de audio excede el maximo permitido "
                f"({len(raw)} bytes > {max_bytes} bytes)"
            ),
        )


# ─── Image Decoding ────────────────────────────────────────────────────────────

def decode_and_validate_image_base64(image_base64: str) -> tuple[bytes, int, int]:
    """
    Decode image from Base64 and validate format + dimensions.
    
    Args:
        image_base64: Base64 string (NO_WRAP format, JPEG/PNG)
        
    Returns:
        Tuple (raw_bytes, width, height)
        
    Raises:
        HTTPException(422): If Base64/image is invalid
    """
    _validate_base64_no_wrap(image_base64)
    
    try:
        raw = base64.b64decode(image_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: contenido no es Base64 valido",
        )

    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: la imagen decodificada esta vacia",
        )

    if len(raw) > max_image_bytes():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "image_base64: la imagen excede el tamano maximo permitido "
                f"({len(raw)} bytes > {max_image_bytes()} bytes)"
            ),
        )

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            width, height = img.size
    except UnidentifiedImageError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: el contenido no es una imagen reconocible (jpeg/png esperado)",
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: imagen corrupta o truncada",
        )

    _validate_image_dimensions(width, height)

    return raw, width, height


def decode_validate_and_preprocess_image_base64(image_base64: str) -> tuple[bytes, int, int, bytes]:
    """Decode, validate and preprocess image in a single open/decode pass."""
    _validate_base64_no_wrap(image_base64)

    try:
        raw = base64.b64decode(image_base64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: contenido no es Base64 valido",
        )

    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: la imagen decodificada esta vacia",
        )

    if len(raw) > max_image_bytes():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "image_base64: la imagen excede el tamano maximo permitido "
                f"({len(raw)} bytes > {max_image_bytes()} bytes)"
            ),
        )

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            width, height = img.size
            _validate_image_dimensions(width, height)
            preprocessed = _save_preprocessed_image(
                img,
                width=width,
                height=height,
                source_format=img.format,
            )
    except UnidentifiedImageError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: el contenido no es una imagen reconocible (jpeg/png esperado)",
        )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="image_base64: imagen corrupta o truncada",
        )

    return raw, width, height, preprocessed


def preprocess_image_for_ocr(raw: bytes) -> bytes:
    """Resize and optionally grayscale images before OCR to cap per-request cost."""
    with Image.open(io.BytesIO(raw)) as img:
        img.load()
        width, height = img.size
        return _save_preprocessed_image(
            img,
            width=width,
            height=height,
            source_format=img.format,
        )