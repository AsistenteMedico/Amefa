package com.healthcare.android.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ModelsTest {

    @Test
    fun consultAudioPayload_usesExpectedDefaultQueryType() {
        val payload = ConsultAudioPayload(
            device_id = "dev-1",
            timestamp = 1710000000L,
            language = "es",
            audio_base64 = "ZmFrZQ=="
        )

        assertEquals("symptoms", payload.query_type)
        assertNull(payload.transcript_hint)
    }

    @Test
    fun consultImagePayload_usesExpectedDefaults() {
        val payload = ConsultImagePayload(
            device_id = "dev-2",
            timestamp = 1710000001L,
            language = "en",
            image_base64 = "ZmFrZS1pbWFnZQ=="
        )

        assertEquals("general", payload.query_type)
        assertEquals("jpeg", payload.format)
        assertNull(payload.question)
    }

    @Test
    fun authResponse_keepsNullableExpiry() {
        val response = AuthResponse(
            access_token = "token",
            token_type = "bearer"
        )

        assertNull(response.expires_in)
    }
}
