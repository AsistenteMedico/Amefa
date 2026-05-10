package com.healthcare.android.data

import android.content.Context
import java.util.UUID

object DeviceIdStore {
    private const val PREFS_NAME = "amefa_prefs"
    private const val KEY_DEVICE_ID = "device_id"

    fun getOrCreate(context: Context): String {
        val sharedPref = context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val existing = sharedPref.getString(KEY_DEVICE_ID, null)
        if (existing != null) return existing

        val deviceId = UUID.randomUUID().toString()
        sharedPref.edit().putString(KEY_DEVICE_ID, deviceId).apply()
        return deviceId
    }
}