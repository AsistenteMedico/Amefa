package com.healthcare.android.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import java.io.ByteArrayOutputStream

class ImageCompressor(context: Context) {
    private val appContext = context.applicationContext
    private val maxDecodeDimension = 2048

    fun compress(uri: Uri, quality: Int = 75): ByteArray {
        val imageBytes = appContext.contentResolver.openInputStream(uri)?.use { stream ->
            stream.readBytes()
        } ?: return ByteArray(0)

        if (imageBytes.isEmpty()) {
            return ByteArray(0)
        }

        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(imageBytes, 0, imageBytes.size, bounds)

        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) {
            return ByteArray(0)
        }

        val sampleSize = calculateSampleSize(bounds.outWidth, bounds.outHeight, maxDecodeDimension)
        val decodeOpts = BitmapFactory.Options().apply { inSampleSize = sampleSize }
        val bitmap = BitmapFactory.decodeByteArray(imageBytes, 0, imageBytes.size, decodeOpts)
            ?: return ByteArray(0)

        return ByteArrayOutputStream().use { outputStream ->
            bitmap.compress(Bitmap.CompressFormat.JPEG, quality, outputStream)
            outputStream.toByteArray()
        }
    }

    private fun calculateSampleSize(width: Int, height: Int, maxDim: Int): Int {
        var inSampleSize = 1
        var currentWidth = width
        var currentHeight = height

        while (currentWidth > maxDim || currentHeight > maxDim) {
            inSampleSize *= 2
            currentWidth /= 2
            currentHeight /= 2
        }
        return inSampleSize.coerceAtLeast(1)
    }
}