package com.healthcare.android.data

import android.util.Base64
import java.text.SimpleDateFormat
import java.util.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class ConsultRepository(
    private val apiService: ApiService,
    private val tokenManager: TokenManager,
    private val deviceId: String,
    private val language: String = "es"
) {
    
    suspend fun submitAudioConsult(audioBytes: ByteArray): ConsultResult = withContext(Dispatchers.IO) {
        val token = ensureValidToken()
        val audioBase64 = Base64.encodeToString(audioBytes, Base64.DEFAULT)
        val payload = ConsultAudioPayload(
            device_id = deviceId,
            timestamp = getCurrentTimestamp(),
            language = language,
            audio_base64 = audioBase64
        )
        try {
            apiService.consultAudio("Bearer $token", payload)
        } catch (e: Exception) {
            if (e.message?.contains("401") == true) {
                // Token expirado, refresh y reintentar
                tokenManager.refreshToken()
                val newToken = tokenManager.getToken()
                apiService.consultAudio("Bearer $newToken", payload)
            } else {
                throw e
            }
        }
    }

    suspend fun submitImageConsult(question: String, imageBytes: ByteArray): ConsultResult = 
        withContext(Dispatchers.IO) {
            val token = ensureValidToken()
            val imageBase64 = Base64.encodeToString(imageBytes, Base64.DEFAULT)
            val payload = ConsultImagePayload(
                device_id = deviceId,
                timestamp = getCurrentTimestamp(),
                language = language,
                image_base64 = imageBase64,
                question_text = question
            )
            try {
                apiService.consultImage("Bearer $token", payload)
            } catch (e: Exception) {
                if (e.message?.contains("401") == true) {
                    // Token expirado, refresh y reintentar
                    tokenManager.refreshToken()
                    val newToken = tokenManager.getToken()
                    apiService.consultImage("Bearer $newToken", payload)
                } else {
                    throw e
                }
            }
        }

    suspend fun getTTSAudio(consultId: String): ByteArray = withContext(Dispatchers.IO) {
        val token = ensureValidToken()
        try {
            val response = apiService.getTTS("Bearer $token", consultId)
            Base64.decode(response.audio_base64, Base64.DEFAULT)
        } catch (e: Exception) {
            if (e.message?.contains("401") == true) {
                tokenManager.refreshToken()
                val newToken = tokenManager.getToken()
                val response = apiService.getTTS("Bearer $newToken", consultId)
                Base64.decode(response.audio_base64, Base64.DEFAULT)
            } else {
                throw e
            }
        }
    }

    private suspend fun ensureValidToken(): String {
        val token = tokenManager.getToken()
        if (tokenManager.isTokenExpired()) {
            tokenManager.refreshToken()
            return tokenManager.getToken()
        }
        return token
    }

    private fun getCurrentTimestamp(): String {
        val sdf = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.UTC)
        return sdf.format(Date())
    }
}

// TokenManager para gestionar JWT
class TokenManager(private val apiService: ApiService, private val deviceId: String) {
    private var currentToken: String = ""
    private var tokenExpiryTime: Long = 0

    suspend fun authenticate() {
        val response = apiService.authenticate(
            AuthRequest(
                device_id = deviceId,
                device_name = android.os.Build.MODEL
            )
        )
        currentToken = response.access_token
        tokenExpiryTime = System.currentTimeMillis() + (3600 * 1000) // 1 hora
    }

    fun getToken(): String = currentToken

    fun isTokenExpired(): Boolean = System.currentTimeMillis() > tokenExpiryTime - (5 * 60 * 1000) // 5 min antes

    suspend fun refreshToken() {
        authenticate()
    }
}
