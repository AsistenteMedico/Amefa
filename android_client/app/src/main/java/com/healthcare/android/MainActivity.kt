package com.healthcare.android

import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import android.content.pm.PackageManager
import androidx.lifecycle.ViewModelProvider
import com.healthcare.android.data.AppDependencies
import com.healthcare.android.ui.ConsultScreen
import com.healthcare.android.ui.theme.AMEFAAndroidClientTheme
import com.healthcare.android.viewmodel.ConsultViewModel

class MainActivity : ComponentActivity() {
    
    private var hasMicroPermission = false
    private lateinit var viewModel: ConsultViewModel
    private lateinit var appDependencies: AppDependencies

    private val requestMicroPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { isGranted ->
        hasMicroPermission = isGranted
        if (::viewModel.isInitialized) {
            viewModel.setMicroPermission(isGranted)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        appDependencies = AppDependencies(applicationContext)
        viewModel = ViewModelProvider(this, appDependencies.viewModelFactory)[ConsultViewModel::class.java]

        requestPermissions()
        viewModel.syncConfiguration()

        setContent {
            AMEFAAndroidClientTheme {
                ConsultScreen(
                    viewModel = viewModel,
                    onNavigateBack = { finish() }
                )
            }
        }
    }

    override fun onResume() {
        super.onResume()
        if (::viewModel.isInitialized) {
            viewModel.syncConfiguration()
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
            viewModel.setMicroPermission(true)
        } else {
            requestMicroPermission.launch(Manifest.permission.RECORD_AUDIO)
        }
    }

}
