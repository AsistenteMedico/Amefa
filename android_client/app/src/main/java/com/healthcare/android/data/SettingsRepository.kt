package com.healthcare.android.data

import android.content.Context
import android.content.SharedPreferences

class SettingsRepository(context: Context) {
    private val appContext = context.applicationContext
    private val sharedPreferences: SharedPreferences =
        SecurePreferences.create(appContext, "amefa_settings")

    companion object {
        private const val KEY_BACKEND_URL = "backend_url"
        private const val KEY_BACKEND_PORT = "backend_port"
        private const val KEY_USE_HTTPS = "use_https"
        private const val KEY_RECORDING_DURATION_MS = "recording_duration_ms"
        
        private const val DEFAULT_BACKEND_URL = "10.0.2.2"
        private const val DEFAULT_BACKEND_PORT = "8000"
        private const val DEFAULT_USE_HTTPS = true
        private const val DEFAULT_RECORDING_DURATION_MS = 4000
    }

    // Backend URL
    fun getBackendUrl(): String {
        return sharedPreferences.getString(KEY_BACKEND_URL, DEFAULT_BACKEND_URL) ?: DEFAULT_BACKEND_URL
    }

    fun setBackendUrl(url: String) {
        sharedPreferences.edit().putString(KEY_BACKEND_URL, url).apply()
    }

    // Backend Port
    fun getBackendPort(): String {
        return sharedPreferences.getString(KEY_BACKEND_PORT, DEFAULT_BACKEND_PORT) ?: DEFAULT_BACKEND_PORT
    }

    fun setBackendPort(port: String) {
        sharedPreferences.edit().putString(KEY_BACKEND_PORT, port).apply()
    }

    // Use HTTPS
    fun useHttps(): Boolean {
        return sharedPreferences.getBoolean(KEY_USE_HTTPS, DEFAULT_USE_HTTPS)
    }

    fun setUseHttps(useHttps: Boolean) {
        sharedPreferences.edit().putBoolean(KEY_USE_HTTPS, useHttps).apply()
    }

    // Recording duration
    fun getRecordingDurationMs(): Int {
        return sharedPreferences.getInt(KEY_RECORDING_DURATION_MS, DEFAULT_RECORDING_DURATION_MS)
    }

    fun setRecordingDurationMs(durationMs: Int) {
        sharedPreferences.edit().putInt(KEY_RECORDING_DURATION_MS, durationMs).apply()
    }

    // Build complete URL
    fun buildBaseUrl(): String {
        val protocol = if (useHttps()) "https" else "http"
        val url = getBackendUrl()
        val port = getBackendPort()
        
        // Handle different URL formats
        val cleanUrl = url
            .removePrefix("http://")
            .removePrefix("https://")
            .removeSuffix("/")
        
        return "$protocol://$cleanUrl:$port/"
    }

    // Reset to defaults
    fun resetToDefaults() {
        sharedPreferences.edit()
            .remove(KEY_BACKEND_URL)
            .remove(KEY_BACKEND_PORT)
            .remove(KEY_USE_HTTPS)
            .remove(KEY_RECORDING_DURATION_MS)
            .apply()
    }

    // Check if configured
    fun isConfigured(): Boolean {
        return sharedPreferences.contains(KEY_BACKEND_URL) || sharedPreferences.contains(KEY_BACKEND_PORT)
    }

    fun getSettingsContext(): Context = appContext
}
