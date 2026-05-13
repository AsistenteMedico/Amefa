package com.healthcare.android.viewmodel

import android.graphics.Bitmap
import android.media.AudioRecord
import android.media.MediaDataSource
import android.media.MediaRecorder
import android.media.MediaPlayer
import android.net.Uri
import androidx.compose.runtime.State
import androidx.compose.runtime.mutableStateOf
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.healthcare.android.data.ApiClientManager
import com.healthcare.android.data.ConsultRepository
import com.healthcare.android.data.ImageCompressor
import com.healthcare.android.data.NetworkStateProvider
import com.healthcare.android.data.SettingsRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream


private class ByteArrayBackedMediaDataSource(
    private val data: ByteArray
) : MediaDataSource() {
    override fun readAt(position: Long, buffer: ByteArray, offset: Int, size: Int): Int {
        if (position < 0 || position >= data.size) {
            return -1
        }
        val length = minOf(size, data.size - position.toInt())
        if (length <= 0) {
            return -1
        }
        System.arraycopy(data, position.toInt(), buffer, offset, length)
        return length
    }

    override fun getSize(): Long = data.size.toLong()

    override fun close() {
        // No-op: data is heap-backed.
    }
}

sealed class ConsultMode {
    object Audio : ConsultMode()
    object Image : ConsultMode()
}

data class ConsultUiState(
    val selectedMode: ConsultMode = ConsultMode.Audio,
    val isRecording: Boolean = false,
    val recordingDurationMs: Int = 4000,
    val recordingSecondsRemaining: Int = 0,
    val selectedImageUri: Uri? = null,
    val imageQuestion: String = "",
    val isLoading: Boolean = false,
    val consultResponse: String = "",
    val errorMessage: String? = null,
    val microPermissionGranted: Boolean = false
)

class ConsultViewModel(
    private val repository: ConsultRepository,
    private val settingsRepository: SettingsRepository,
    private val networkStateProvider: NetworkStateProvider,
    private val imageCompressor: ImageCompressor,
    private val apiClientManager: ApiClientManager
) : ViewModel() {

    private val _uiState = mutableStateOf(ConsultUiState())
    val uiState: State<ConsultUiState> = _uiState

    private var audioRecorder: AudioRecord? = null
    private var audioData: ByteArray? = null
    private var recordingTimerJob: Job? = null
    private var ttsPlayer: MediaPlayer? = null

    fun selectMode(mode: ConsultMode) {
        _uiState.value = _uiState.value.copy(selectedMode = mode)
    }

    fun setMicroPermission(granted: Boolean) {
        _uiState.value = _uiState.value.copy(microPermissionGranted = granted)
    }

    fun syncConfiguration() {
        _uiState.value = _uiState.value.copy(
            recordingDurationMs = settingsRepository.getRecordingDurationMs()
        )
        apiClientManager.invalidate()
    }

    fun setSelectedImage(uri: Uri) {
        _uiState.value = _uiState.value.copy(selectedImageUri = uri)
    }

    fun setImageQuestion(question: String) {
        _uiState.value = _uiState.value.copy(imageQuestion = question)
    }

    fun clearResponse() {
        _uiState.value = _uiState.value.copy(
            consultResponse = "",
            errorMessage = null
        )
    }

    fun isNetworkAvailable(): Boolean {
        return networkStateProvider.isNetworkAvailable()
    }

    fun startAudioRecording() {
        if (_uiState.value.isRecording || _uiState.value.isLoading) {
            return
        }
        if (!isNetworkAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "A network connection is required for audio consultation"
            )
            return
        }

        val recordingDuration = settingsRepository.getRecordingDurationMs()
        clearResponse()
        _uiState.value = _uiState.value.copy(
            isRecording = true,
            errorMessage = null,
            recordingDurationMs = recordingDuration,
            recordingSecondsRemaining = (recordingDuration / 1000).coerceAtLeast(1)
        )

        startRecordingTimer(recordingDuration)

        viewModelScope.launch(Dispatchers.IO) {
            try {
                val sampleRate = 16000
                val channelConfig = android.media.AudioFormat.CHANNEL_IN_MONO
                val audioFormat = android.media.AudioFormat.ENCODING_PCM_16BIT
                val minBufferSize = AudioRecord.getMinBufferSize(sampleRate, channelConfig, audioFormat)
                val bufferSize = (minBufferSize * 4).coerceAtLeast(8192)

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
                val startTime = System.currentTimeMillis()

                while (isActive && System.currentTimeMillis() - startTime < recordingDuration) {
                    val read = audioRecorder?.read(audioBuffer, 0, bufferSize) ?: 0
                    if (read > 0) {
                        output.write(audioBuffer, 0, read)
                    }
                }
                audioData = output.toByteArray()
                output.close()

                withContext(Dispatchers.Main) {
                    _uiState.value = _uiState.value.copy(isRecording = false, recordingSecondsRemaining = 0)
                }
                submitAudioConsult()
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    _uiState.value = _uiState.value.copy(
                        isRecording = false,
                        recordingSecondsRemaining = 0,
                        errorMessage = "Recording error: ${e.message}"
                    )
                }
            } finally {
                runCatching { audioRecorder?.stop() }
                audioRecorder?.release()
                audioRecorder = null
            }
        }
    }

    fun submitAudioConsult() {
        if (_uiState.value.isRecording || _uiState.value.isLoading) {
            return
        }
        if (!isNetworkAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "A network connection is required for audio consultation"
            )
            return
        }

        val audio = audioData ?: return
        
        viewModelScope.launch {
            clearResponse()
            _uiState.value = _uiState.value.copy(isLoading = true)
            try {
                val result = repository.submitAudioConsult(audio)
                _uiState.value = _uiState.value.copy(
                    consultResponse = result.response_text.ifBlank { "Consultation submitted" },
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
        if (!isNetworkAvailable()) {
            _uiState.value = _uiState.value.copy(
                errorMessage = "A network connection is required for image consultation"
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
            clearResponse()
            _uiState.value = _uiState.value.copy(isLoading = true)
            try {
                val imageBytes = imageCompressor.compress(imageUri)
                val result = repository.submitImageConsult(question, imageBytes)
                _uiState.value = _uiState.value.copy(
                    consultResponse = result.response_text.ifBlank { "Image consultation submitted" },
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

    private fun fetchTTSAudio(consultId: String) {
        viewModelScope.launch {
            try {
                val audioBytes = repository.getTTSAudio(consultId)
                playTtsAudio(audioBytes)
            } catch (e: Exception) {
                // TTS opcional, no fallar si no está disponible
            }
        }
    }

    private fun playTtsAudio(audioBytes: ByteArray) {
        viewModelScope.launch(Dispatchers.Main) {
            try {
                ttsPlayer?.stop()
                ttsPlayer?.release()
                ttsPlayer = null
                val mediaSource = ByteArrayBackedMediaDataSource(audioBytes)

                ttsPlayer = MediaPlayer().apply {
                    setDataSource(mediaSource)
                    setOnCompletionListener {
                        runCatching { mediaSource.close() }
                        release()
                        ttsPlayer = null
                    }
                    setOnErrorListener { player, _, _ ->
                        runCatching { mediaSource.close() }
                        player.release()
                        ttsPlayer = null
                        true
                    }
                    prepare()
                    start()
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    errorMessage = "TTS playback failed: ${e.message}"
                )
            }
        }
    }

    private fun startRecordingTimer(durationMs: Int) {
        recordingTimerJob?.cancel()
        recordingTimerJob = viewModelScope.launch {
            val totalSeconds = (durationMs / 1000).coerceAtLeast(1)
            for (remainingSeconds in totalSeconds downTo 1) {
                _uiState.value = _uiState.value.copy(recordingSecondsRemaining = remainingSeconds)
                delay(1000)
            }
        }
    }

    override fun onCleared() {
        super.onCleared()
        runCatching {
            audioRecorder?.stop()
        }
        audioRecorder?.release()
        audioRecorder = null
        recordingTimerJob?.cancel()
        ttsPlayer?.release()
        ttsPlayer = null
    }
}
