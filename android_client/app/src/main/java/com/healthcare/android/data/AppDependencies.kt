package com.healthcare.android.data

import android.content.Context
import androidx.lifecycle.ViewModelProvider
import com.healthcare.android.viewmodel.ConsultViewModel

class AppDependencies(context: Context) {
    private val appContext = context.applicationContext

    val settingsRepository: SettingsRepository = SettingsRepository(appContext)
    val apiClientManager: ApiClientManager = ApiClientManager(appContext)
    val deviceId: String = DeviceIdStore.getOrCreate(appContext)
    private val networkStateProvider: NetworkStateProvider = NetworkStateProvider(appContext)
    private val imageCompressor: ImageCompressor = ImageCompressor(appContext)
    private val tokenManager: TokenManager = TokenManager(apiClientManager, appContext, deviceId)
    val consultRepository: ConsultRepository = ConsultRepository(apiClientManager, tokenManager, deviceId)

    val viewModelFactory: ViewModelProvider.Factory = ConsultViewModelFactory(
        consultRepository = consultRepository,
        settingsRepository = settingsRepository,
        networkStateProvider = networkStateProvider,
        imageCompressor = imageCompressor,
        apiClientManager = apiClientManager
    )
}