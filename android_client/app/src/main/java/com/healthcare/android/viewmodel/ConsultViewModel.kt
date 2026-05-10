package com.healthcare.android.viewmodel

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.AudioRecord
import android.media.MediaRecorder
import android.net.ConnectivityManager
import android.net.Uri
import androidx.compose.runtime.State
import androidx.compose.runtime.mutableStateOf
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.healthcare.android.data.ConsultRepository
import com.healthcare.android.data.SettingsRepository
import kotlinx.coroutines.launch
import java.io.ByteArrayOutputStream

sealed class ConsultMode {
    object Audio : ConsultMode()
    object Image : ConsultMode()
}

data class ConsultUiState(
    val selectedMode: ConsultMode = ConsultMode.Audio,
    val isRecording: Boolean = false,
    val selectedImageUri: Uri? = null,
    val imageQuestion: String = "",
    val isLoading: Boolean = false,
    val consultResponse: String = "",
    val errorMessage: String? = null,
    val cameraPermissionGranted: Boolean = false,
    val microPermissionGranted: Boolean = false
)

class ConsultViewModel(
    private val context: Context,
    private val repository: ConsultRepository,
    private val deviceId: String
) : ViewModel() {

    private val settingsRepository = SettingsRepository(context)

    private val _uiState = mutableStateOf(ConsultUiState())
    val uiState: State<ConsultUiState> = _uiState

    private var audioRecorder: AudioRecord? = null
    private var recordingThread: Thread? = null
    private var audioData: ByteArray? = null

    fun selectMode(mode: ConsultMode) {
        _uiState.value = _uiState.value.copy(selectedMode = mode)
    }

    fun setMicroPermission(granted: Boolean) {
        _uiState.value = _uiState.value.copy(microPermissionGranted = granted)
    }

    fun setCameraPermission(granted: Boolean) {
        _uiState.value = _uiState.value.copy(cameraPermissionGranted = granted)
    }

    fun setSelectedImage(uri: Uri) {
        _uiState.value = _uiState.value.copy(selectedImageUri = uri)
    }

    fun setImageQuestion(question: String) {
        _uiState.value = _uiState.value.copy(imageQuestion = question)
    }

    fun isWiFiAvailable(): Boolean {
        val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val network = connectivityManager.activeNetwork
        return network != null
    }

    fun startAudioRecording() {
        if (!isWiFiAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "WiFi is required for audio consultation"
            )
            return
        }

        _uiState.value = _uiState.value.copy(isRecording = true, errorMessage = null)
        
        recordingThread = Thread {
            try {
                // Configurar grabación de audio
                val sampleRate = 16000
                val channelConfig = android.media.AudioFormat.CHANNEL_IN_MONO
                val audioFormat = android.media.AudioFormat.ENCODING_PCM_16BIT
                val bufferSize = AudioRecord.getMinBufferSize(sampleRate, channelConfig, audioFormat)
                
                audioRecorder = AudioRecord(
                    MediaRecorder.AudioSource.MIC,
                    sampleRate,
                    channelConfig,
                    audioFormat,
                    bufferSize
                )
                
                audioRecorder?.startRecording()
                
                val audioBuffer = ByteArray(bufferSize)
                val output = ByteArrayOutputStream()
                val recordingDuration = settingsRepository.getRecordingDurationMs() // Read from settings
                val startTime = System.currentTimeMillis()
                
                while (System.currentTimeMillis() - startTime < recordingDuration) {
                    val read = audioRecorder?.read(audioBuffer, 0, bufferSize) ?: 0
                    if (read > 0) {
                        output.write(audioBuffer, 0, read)
                    }
                }
                
                audioRecorder?.stop()
                audioRecorder?.release()
                
                audioData = output.toByteArray()
                output.close()
                
                _uiState.value = _uiState.value.copy(isRecording = false)
                submitAudioConsult()
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    isRecording = false,
                    errorMessage = "Recording error: ${e.message}"
                )
            }
        }
        recordingThread?.start()
    }

    fun submitAudioConsult() {
        if (!isWiFiAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "WiFi is required for audio consultation"
            )
            return
        }

        val audio = audioData ?: return
        
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            try {
                val result = repository.submitAudioConsult(audio)
                _uiState.value = _uiState.value.copy(
                    consultResponse = result.response ?: "Consultation submitted",
                    isLoading = false
                )
                // Obtener audio TTS si está disponible
                fetchTTSAudio(result.consult_id)
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    errorMessage = "Error: ${e.message}",
                    isLoading = false
                )
            }
        }
    }

    fun submitImageConsultWithUri() {
        if (!isWiFiAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "WiFi is required for image consultation"
            )
            return
        }

        val imageUri = _uiState.value.selectedImageUri ?: return
        val question = _uiState.value.imageQuestion
        
        if (question.isBlank()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "Please enter a question about the image"
            )
            return
        }

        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true, errorMessage = null)
            try {
                val imageBytes = compressImageFromUri(imageUri)
                val result = repository.submitImageConsult(question, imageBytes)
                _uiState.value = _uiState.value.copy(
                    consultResponse = result.response ?: "Image consultation submitted",
                    isLoading = false
                )
                // Obtener audio TTS si está disponible
                fetchTTSAudio(result.consult_id)
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    errorMessage = "Error: ${e.message}",
                    isLoading = false
                )
            }
        }
    }

    private fun compressImageFromUri(uri: Uri): ByteArray {
        return try {
            val inputStream = context.contentResolver.openInputStream(uri) ?: return ByteArray(0)
            val bitmap = BitmapFactory.decodeStream(inputStream)
            inputStream.close()

            val outputStream = ByteArrayOutputStream()
            bitmap.compress(Bitmap.CompressFormat.JPEG, 75, outputStream)
            
            return outputStream.toByteArray()
        } catch (e: Exception) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "Failed to process image: ${e.message}"
            )
            ByteArray(0)
        }
    }

    private fun fetchTTSAudio(consultId: String) {
        viewModelScope.launch {
            try {
                val audioBytes = repository.getTTSAudio(consultId)
                // Aquí se reproduciría el audio si está disponible
                // TODO: Implementar reproducción de TTS
            } catch (e: Exception) {
                // TTS opcional, no fallar si no está disponible
            }
        }
    }

    override fun onCleared() {
        super.onCleared()
        audioRecorder?.release()
        recordingThread?.interrupt()
    }
}
