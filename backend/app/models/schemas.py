from pydantic import BaseModel, ConfigDict, Field


class AudioPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    device_id: str = Field(min_length=3, max_length=64)
    timestamp: int = Field(ge=0)
    sample_rate: int = Field(ge=8000, le=96000)
    channels: int = Field(ge=1, le=2)
    audio_base64: str


class ImagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    device_id: str = Field(min_length=3, max_length=64)
    timestamp: int = Field(ge=0)
    format: str = Field(pattern="^(jpeg|jpg|png)$")
    image_base64: str


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str = Field(min_length=3, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: str = Field(pattern="^(user|admin)$")


class AudioResult(BaseModel):
    status: str = "processed"
    record_id: str
    device_id: str
    timestamp: int
    duration_seconds: float
    ai_label: str
    ai_confidence: float


class ImageResult(BaseModel):
    status: str = "processed"
    record_id: str
    device_id: str
    timestamp: int
    size_bytes: int
    width: int
    height: int
    ai_label: str
    ai_confidence: float


class ConsultAudioPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    device_id: str = Field(min_length=3, max_length=64)
    timestamp: int = Field(ge=0)
    language: str = Field(default="es", min_length=2, max_length=8)
    query_type: str = Field(pattern="^(symptoms|medication|general)$")
    audio_base64: str
    transcript_hint: str | None = Field(default=None, min_length=3, max_length=3000)


class ConsultImagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    device_id: str = Field(min_length=3, max_length=64)
    timestamp: int = Field(ge=0)
    language: str = Field(default="es", min_length=2, max_length=8)
    query_type: str = Field(pattern="^(skin|medication|document|general)$")
    format: str = Field(pattern="^(jpeg|jpg|png)$")
    image_base64: str
    question: str | None = Field(default=None, min_length=3, max_length=1500)
    ocr_hint: str | None = Field(default=None, min_length=3, max_length=3000)


class ConsultTextPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    device_id: str = Field(min_length=3, max_length=64)
    timestamp: int = Field(ge=0)
    language: str = Field(default="es", min_length=2, max_length=8)
    query_type: str = Field(pattern="^(symptoms|medication|general|mental_health)$")
    text: str = Field(min_length=3, max_length=4000)
    context_hint: str | None = Field(default=None, min_length=3, max_length=4000)


class ConsultResult(BaseModel):
    status: str = "completed"
    consult_id: str
    device_id: str
    timestamp: int
    language: str
    modality: str
    query_type: str
    transcript: str
    ocr_text: str
    response_text: str
    urgency_level: str
    recommended_action: str
    disclaimer: str
    citations: list[str]
    structured_response: dict[str, str | list[str]]
    ai_confidence: float
