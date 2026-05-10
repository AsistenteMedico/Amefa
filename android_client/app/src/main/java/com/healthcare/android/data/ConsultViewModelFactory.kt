package com.healthcare.android.data

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.healthcare.android.viewmodel.ConsultViewModel

class ConsultViewModelFactory(
    private val consultRepository: ConsultRepository,
    private val settingsRepository: SettingsRepository,
    private val networkStateProvider: NetworkStateProvider,
    private val imageCompressor: ImageCompressor,
    private val apiClientManager: ApiClientManager
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        if (modelClass.isAssignableFrom(ConsultViewModel::class.java)) {
            return ConsultViewModel(
                repository = consultRepository,
                settingsRepository = settingsRepository,
                networkStateProvider = networkStateProvider,
                imageCompressor = imageCompressor,
                apiClientManager = apiClientManager
            ) as T
        }

        throw IllegalArgumentException("Unknown ViewModel class: ${modelClass.name}")
    }
}