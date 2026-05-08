import base64
import io

from fastapi import HTTPException, status
from PIL import Image, UnidentifiedImageError


def decode_audio_pcm_base64(audio_base64: str) -> bytes:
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


def decode_and_validate_image_base64(image_base64: str) -> tuple[bytes, int, int]:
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