package com.healthcare.android.data

import android.util.Base64
import kotlinx.coroutines.delay
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import retrofit2.HttpException
import java.io.IOException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class ConsultRepository(
    private val apiServiceProvider: ApiServiceProvider,
    private val tokenManager: TokenManager,
    private val deviceId: String,
    private val language: String = "es"
) {
    
    suspend fun submitAudioConsult(audioBytes: ByteArray): ConsultResult = withContext(Dispatchers.IO) {
        val audioBase64 = Base64.encodeToString(audioBytes, Base64.NO_WRAP)
        val payload = ConsultAudioPayload(
            device_id = deviceId,
            timestamp = getCurrentTimestampSeconds(),
            language = language,
            audio_base64 = audioBase64
        )

        executeConsultation { token, apiService ->
            apiService.consultAudio("Bearer $token", payload)
        }
    }

    suspend fun submitImageConsult(question: String, imageBytes: ByteArray): ConsultResult = 
        withContext(Dispatchers.IO) {
            val imageBase64 = Base64.encodeToString(imageBytes, Base64.NO_WRAP)
            val payload = ConsultImagePayload(
                device_id = deviceId,
                timestamp = getCurrentTimestampSeconds(),
                language = language,
                image_base64 = imageBase64,
                question = question
            )

            executeConsultation { token, apiService ->
                apiService.consultImage("Bearer $token", payload)
            }
        }

    suspend fun getTTSAudio(consultId: String): ByteArray = withContext(Dispatchers.IO) {
        executeWithRetry {
            val token = tokenManager.getValidToken()
            val response = apiServiceProvider.getApiService().getTTS("Bearer $token", consultId)
            response.bytes()
        }
    }

    private suspend fun executeConsultation(
        block: suspend (token: String, apiService: ApiService) -> ConsultResult
    ): ConsultResult {
        return executeWithRetry {
            val token = tokenManager.getValidToken()
            try {
                block(token, apiServiceProvider.getApiService())
            } catch (exception: HttpException) {
                if (exception.code() == 401) {
                    tokenManager.refreshToken()
                    val refreshedToken = tokenManager.getValidToken()
                    block(refreshedToken, apiServiceProvider.getApiService())
                } else {
                    throw exception
                }
            }
        }
    }

    private suspend fun <T> executeWithRetry(maxAttempts: Int = 3, block: suspend () -> T): T {
        var lastError: Exception? = null
        var delayMs = 400L

        repeat(maxAttempts) { attempt ->
            try {
                return block()
            } catch (exception: IOException) {
                lastError = exception
                if (attempt < maxAttempts - 1) {
                    delay(delayMs)
                    delayMs *= 2
                }
            } catch (exception: HttpException) {
                lastError = exception
                throw exception
            }
        }

        throw lastError ?: IllegalStateException("Unknown network error")
    }

    private fun getCurrentTimestampSeconds(): Long {
        return System.currentTimeMillis() / 1000L
    }
}

// TokenManager para gestionar JWT
class TokenManager(
    private val apiServiceProvider: ApiServiceProvider,
    context: android.content.Context,
    private val deviceId: String
) {
    private val sharedPreferences = SecurePreferences.create(context.applicationContext, "amefa_token")
    private val mutex = Mutex()

    @Volatile
    private var currentToken: String = sharedPreferences.getString(KEY_TOKEN, "") ?: ""

    @Volatile
    private var tokenExpiryTime: Long = sharedPreferences.getLong(KEY_EXPIRY_TIME, 0L)

    suspend fun getValidToken(): String = mutex.withLock {
        val token = currentToken
        if (token.isBlank() || isTokenExpired()) {
            authenticateLocked()
        }
        currentToken
    }

    suspend fun refreshToken() = mutex.withLock {
        authenticateLocked()
    }

    fun getToken(): String = currentToken

    fun isTokenExpired(): Boolean = currentToken.isBlank() || System.currentTimeMillis() > tokenExpiryTime - TOKEN_REFRESH_BUFFER_MS

    private suspend fun authenticateLocked() {
        val response = apiServiceProvider.getApiService().authenticate(
            AuthRequest(subject = deviceId)
        )

        currentToken = response.access_token
        tokenExpiryTime = calculateExpiryTime(response)
        sharedPreferences.edit()
            .putString(KEY_TOKEN, currentToken)
            .putLong(KEY_EXPIRY_TIME, tokenExpiryTime)
            .apply()
    }

    private fun calculateExpiryTime(response: AuthResponse): Long {
        val expiresInMillis = (response.expires_in ?: DEFAULT_TOKEN_LIFETIME_SECONDS).coerceAtLeast(60L) * 1000L
        return System.currentTimeMillis() + expiresInMillis
    }

    companion object {
        private const val KEY_TOKEN = "access_token"
        private const val KEY_EXPIRY_TIME = "token_expiry_time"
        private const val DEFAULT_TOKEN_LIFETIME_SECONDS = 3600L
        private const val TOKEN_REFRESH_BUFFER_MS = 5 * 60 * 1000L
    }
}
