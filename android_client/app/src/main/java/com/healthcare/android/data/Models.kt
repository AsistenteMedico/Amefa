package com.healthcare.android.data

import kotlinx.serialization.Serializable

@Serializable
data class AuthRequest(
    val device_id: String,
    val device_name: String
)

@Serializable
data class AuthResponse(
    val access_token: String,
    val token_type: String
)

@Serializable
data class ConsultAudioPayload(
    val device_id: String,
    val timestamp: String,
    val language: String,
    val query_type: String = "audio",
    val audio_base64: String
)

@Serializable
data class ConsultImagePayload(
    val device_id: String,
    val timestamp: String,
    val language: String,
    val query_type: String = "image",
    val image_base64: String,
    val question_text: String
)

@Serializable
data class ConsultResult(
    val consult_id: String,
    val status: String,
    val response: String? = null,
    val error: String? = null
)

@Serializable
data class TTSResponse(
    val audio_base64: String,
    val duration_ms: Int
)
