package com.healthcare.android.data

import android.content.pm.ApplicationInfo
import android.content.Context
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

interface ApiServiceProvider {
    fun getApiService(): ApiService
}

class ApiClientManager(context: Context) : ApiServiceProvider {
    private val settingsRepository = SettingsRepository(context.applicationContext)
    private val appContext = context.applicationContext

    @Volatile
    private var cachedBaseUrl: String? = null

    @Volatile
    private var cachedApiService: ApiService? = null

    private val json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
    }

    override fun getApiService(): ApiService {
        val desiredBaseUrl = settingsRepository.buildBaseUrl()
        val currentService = cachedApiService
        if (currentService != null && cachedBaseUrl == desiredBaseUrl) {
            return currentService
        }

        synchronized(this) {
            val recheckedService = cachedApiService
            if (recheckedService != null && cachedBaseUrl == desiredBaseUrl) {
                return recheckedService
            }

            val rebuilt = createApiService(desiredBaseUrl)
            cachedApiService = rebuilt
            cachedBaseUrl = desiredBaseUrl
            return rebuilt
        }
    }

    fun getSettingsRepository(): SettingsRepository = settingsRepository

    fun invalidate() {
        cachedBaseUrl = null
        cachedApiService = null
    }

    private fun createApiService(baseUrl: String): ApiService {
        val isDebuggable = (appContext.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0
        val loggingLevel = if (isDebuggable) {
            HttpLoggingInterceptor.Level.BASIC
        } else {
            HttpLoggingInterceptor.Level.NONE
        }

        val httpClient = OkHttpClient.Builder()
            .connectTimeout(20, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .callTimeout(60, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .addInterceptor(HttpLoggingInterceptor().apply {
                level = loggingLevel
            })
            .build()

        val retrofit = Retrofit.Builder()
            .baseUrl(baseUrl)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .client(httpClient)
            .build()

        return retrofit.create(ApiService::class.java)
    }
}