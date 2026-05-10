package com.healthcare.android.data

import android.content.Context
import android.net.ConnectivityManager

class NetworkStateProvider(context: Context) {
    private val connectivityManager =
        context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager

    fun isNetworkAvailable(): Boolean {
        return connectivityManager.activeNetwork != null
    }
}