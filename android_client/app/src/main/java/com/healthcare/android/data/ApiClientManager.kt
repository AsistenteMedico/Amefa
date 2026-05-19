package com.healthcare.android.data

import android.content.pm.ApplicationInfo
import android.content.Context
import com.healthcare.android.BuildConfig
import kotlinx.serialization.json.Json
import okhttp3.CertificatePinner
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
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
        val resolvedBaseUrl = baseUrl.toHttpUrl()
        val isDebuggable = (appContext.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0
        val loggingLevel = if (isDebuggable) {
            HttpLoggingInterceptor.Level.BASIC
        } else {
            HttpLoggingInterceptor.Level.NONE
        }

        val httpClientBuilder = OkHttpClient.Builder()
            .connectTimeout(20, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .callTimeout(60, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .addInterceptor(HttpLoggingInterceptor().apply {
                level = loggingLevel
            })

        buildCertificatePinner(resolvedBaseUrl)?.let(httpClientBuilder::certificatePinner)

        val httpClient = httpClientBuilder.build()

        val retrofit = Retrofit.Builder()
            .baseUrl(resolvedBaseUrl)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .client(httpClient)
            .build()

        return retrofit.create(ApiService::class.java)
    }

    companion object {
        internal fun buildCertificatePinner(
            baseUrl: HttpUrl,
            configuredHost: String = BuildConfig.PINNED_BACKEND_HOST,
            configuredPins: List<String> = listOf(
                BuildConfig.PINNED_BACKEND_SHA256_PRIMARY,
                BuildConfig.PINNED_BACKEND_SHA256_BACKUP,
            ),
        ): CertificatePinner? {
            if (!baseUrl.isHttps) {
                return null
            }

            val normalizedConfiguredHost = configuredHost.trim().lowercase()
            if (normalizedConfiguredHost.isBlank()) {
                return null
            }

            val requestHost = baseUrl.host.lowercase()
            if (requestHost != normalizedConfiguredHost || isLocalDevelopmentHost(requestHost)) {
                return null
            }

            val normalizedPins = configuredPins
                .map { it.trim() }
                .filter { it.isNotBlank() }
            if (normalizedPins.isEmpty()) {
                return null
            }

            require(normalizedPins.all { it.startsWith("sha256/") }) {
                "Pinned backend certificates must use sha256/ pins"
            }

            return CertificatePinner.Builder().apply {
                normalizedPins.forEach { pin ->
                    add(normalizedConfiguredHost, pin)
                }
            }.build()
        }

        internal fun isLocalDevelopmentHost(host: String): Boolean {
            val normalizedHost = host.trim().lowercase()
            return normalizedHost == "localhost" ||
                normalizedHost == "127.0.0.1" ||
                normalizedHost == "10.0.2.2" ||
                normalizedHost.endsWith(".local")
        }
    }
}