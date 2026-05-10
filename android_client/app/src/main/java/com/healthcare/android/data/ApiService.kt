package com.healthcare.android.data

import okhttp3.ResponseBody
import retrofit2.http.*

interface ApiService {
    @POST("/auth/token")
    suspend fun authenticate(@Body request: AuthRequest): AuthResponse

    @POST("/consult/audio")
    suspend fun consultAudio(
        @Header("Authorization") token: String,
        @Body payload: ConsultAudioPayload
    ): ConsultResult

    @POST("/consult/image")
    suspend fun consultImage(
        @Header("Authorization") token: String,
        @Body payload: ConsultImagePayload
    ): ConsultResult

    @GET("/consult/{consultId}/tts")
    suspend fun getTTS(
        @Header("Authorization") token: String,
        @Path("consultId") consultId: String
    ): ResponseBody
}
