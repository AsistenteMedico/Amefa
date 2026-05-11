import base64
import io
import time

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError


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

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()  # Detecta imagen truncada/corrupta.
        with Image.open(io.BytesIO(raw)) as img:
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

    return raw, width, height