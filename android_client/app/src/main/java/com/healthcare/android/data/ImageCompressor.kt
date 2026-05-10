package com.healthcare.android.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.ByteArrayOutputStream

class ImageCompressor(context: Context) {
    private val appContext = context.applicationContext

    fun compress(uri: Uri, quality: Int = 75): ByteArray {
        val inputStream = appContext.contentResolver.openInputStream(uri) ?: return ByteArray(0)
        return inputStream.use { stream ->
            val bitmap = BitmapFactory.decodeStream(stream) ?: return ByteArray(0)
            ByteArrayOutputStream().use { outputStream ->
                bitmap.compress(Bitmap.CompressFormat.JPEG, quality, outputStream)
                outputStream.toByteArray()
            }
        }
    }
}