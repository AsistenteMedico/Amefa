package com.healthcare.android

import android.Manifest
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.remember
import androidx.core.content.ContextCompat
import android.content.Context
import android.content.pm.PackageManager
import com.healthcare.android.data.ApiService
import com.healthcare.android.data.ConsultRepository
import com.healthcare.android.data.SettingsRepository
import com.healthcare.android.data.TokenManager
import com.healthcare.android.ui.ConsultScreen
import com.healthcare.android.ui.theme.AMEFAAndroidClientTheme
import com.healthcare.android.viewmodel.ConsultViewModel
import kotlinx.serialization.json.Json
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import java.util.UUID

class MainActivity : ComponentActivity() {
    
    private var hasMicroPermission = false
    private var hasCameraPermission = false

    private val requestMicroPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { isGranted ->
        hasMicroPermission = isGranted
    }

    private val requestCameraPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { isGranted ->
        hasCameraPermission = isGranted
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Request permissions
        requestPermissions()

        // Setup API client
        val deviceId = getDeviceId(this)
        val apiService = createApiService()
        val tokenManager = TokenManager(apiService, deviceId)
        val repository = ConsultRepository(apiService, tokenManager, deviceId)
        val viewModel = ConsultViewModel(this, repository, deviceId)

        // Initialize token
        tokenManager.authenticate()

        setContent {
            AMEFAAndroidClientTheme {
                val deviceIdRemember = remember { deviceId }
                val repositoryRemember = remember { repository }
                val viewModelRemember = remember { viewModel }

                ConsultScreen(
                    viewModel = viewModelRemember,
                    onNavigateBack = { finish() }
                )
            }
        }
    }

    private fun requestPermissions() {
        // Microphone permission
        if (ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.RECORD_AUDIO
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            hasMicroPermission = true
        } else {
            requestMicroPermission.launch(Manifest.permission.RECORD_AUDIO)
        }

        // Camera/Storage permission
        val cameraPermission = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            Manifest.permission.READ_MEDIA_IMAGES
        } else {
            Manifest.permission.READ_EXTERNAL_STORAGE
        }

        if (ContextCompat.checkSelfPermission(
                this,
                cameraPermission
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            hasCameraPermission = true
        } else {
            requestCameraPermission.launch(cameraPermission)
        }
    }

    private fun createApiService(): ApiService {
        val json = Json {
            ignoreUnknownKeys = true
            coerceInputValues = true
        }

        val httpClient = OkHttpClient.Builder()
            .addInterceptor(HttpLoggingInterceptor().apply {
                level = HttpLoggingInterceptor.Level.BODY
            })
            .build()

        // Read backend URL from settings (or use default)
        val settingsRepository = SettingsRepository(this)
        val baseUrl = if (settingsRepository.isConfigured()) {
            settingsRepository.buildBaseUrl()
        } else {
            "http://10.0.2.2:8000/" // Default for emulator
        }

        val retrofit = Retrofit.Builder()
            .baseUrl(baseUrl)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .client(httpClient)
            .build()

        return retrofit.create(ApiService::class.java)
    }

    private fun getDeviceId(context: Context): String {
        val sharedPref = context.getSharedPreferences("amefa_prefs", Context.MODE_PRIVATE)
        var deviceId = sharedPref.getString("device_id", null)
        
        if (deviceId == null) {
            deviceId = UUID.randomUUID().toString()
            sharedPref.edit().putString("device_id", deviceId).apply()
        }
        
        return deviceId
    }
}
