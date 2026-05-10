package com.healthcare.android.data

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class AuthRequest(
    val subject: String
)

@Serializable
data class AuthResponse(
    val access_token: String,
    val token_type: String,
    val expires_in: Long? = null
)

@Serializable
data class ConsultAudioPayload(
    val device_id: String,
    val timestamp: Long,
    val language: String,
    val query_type: String = "symptoms",
    val audio_base64: String,
    val transcript_hint: String? = null
)

@Serializable
data class ConsultImagePayload(
    val device_id: String,
    val timestamp: Long,
    val language: String,
    val query_type: String = "general",
    val format: String = "jpeg",
    val image_base64: String,
    val question: String? = null
)

@Serializable
data class ConsultResult(
    val status: String,
    val consult_id: String,
    val device_id: String,
    val timestamp: Long,
    val modality: String,
    val query_type: String,
    val transcript: String,
    val ocr_text: String,
    val response_text: String,
    val urgency_level: String,
    val recommended_action: String,
    val disclaimer: String,
    val citations: List<String>,
    val structured_response: Map<String, JsonElement>,
    val ai_confidence: Double
)
