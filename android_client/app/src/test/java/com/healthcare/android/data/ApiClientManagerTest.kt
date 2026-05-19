package com.healthcare.android.data

import okhttp3.HttpUrl.Companion.toHttpUrl
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class ApiClientManagerTest {

    @Test
    fun buildCertificatePinner_returnsNullForLocalDevelopmentHosts() {
        val pinner = ApiClientManager.buildCertificatePinner(
            baseUrl = "https://10.0.2.2:8443/".toHttpUrl(),
            configuredHost = "10.0.2.2",
            configuredPins = listOf("sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        )

        assertNull(pinner)
    }

    @Test
    fun buildCertificatePinner_returnsNullWhenHostDoesNotMatch() {
        val pinner = ApiClientManager.buildCertificatePinner(
            baseUrl = "https://api.example.com/".toHttpUrl(),
            configuredHost = "api.other.example.com",
            configuredPins = listOf("sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        )

        assertNull(pinner)
    }

    @Test
    fun buildCertificatePinner_returnsConfiguredPinsForMatchingHttpsHost() {
        val primaryPin = "sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
        val backupPin = "sha256/BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="

        val pinner = ApiClientManager.buildCertificatePinner(
            baseUrl = "https://api.example.com/".toHttpUrl(),
            configuredHost = "api.example.com",
            configuredPins = listOf(primaryPin, backupPin),
        )

        assertNotNull(pinner)
        assertEquals(2, pinner!!.findMatchingPins("api.example.com").size)
    }

    @Test(expected = IllegalArgumentException::class)
    fun buildCertificatePinner_rejectsNonSha256Pins() {
        ApiClientManager.buildCertificatePinner(
            baseUrl = "https://api.example.com/".toHttpUrl(),
            configuredHost = "api.example.com",
            configuredPins = listOf("invalid-pin"),
        )
    }

    @Test
    fun isLocalDevelopmentHost_matchesKnownLocalTargets() {
        assertFalse(ApiClientManager.isLocalDevelopmentHost("api.example.com"))
        assertEquals(true, ApiClientManager.isLocalDevelopmentHost("localhost"))
        assertEquals(true, ApiClientManager.isLocalDevelopmentHost("127.0.0.1"))
        assertEquals(true, ApiClientManager.isLocalDevelopmentHost("10.0.2.2"))
        assertEquals(true, ApiClientManager.isLocalDevelopmentHost("printer.local"))
    }
}