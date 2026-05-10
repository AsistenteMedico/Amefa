package com.healthcare.android.ui

import android.graphics.BitmapFactory
import android.net.Uri
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil.compose.AsyncImage
import com.healthcare.android.SettingsActivity
import com.healthcare.android.viewmodel.ConsultMode
import com.healthcare.android.viewmodel.ConsultViewModel

@Composable
fun ConsultScreen(
    viewModel: ConsultViewModel,
    onNavigateBack: () -> Unit
) {
    val context = LocalContext.current
    val uiState by viewModel.uiState
    
    val imageLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        uri?.let { viewModel.setSelectedImage(it) }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Header
        Text(
            text = "AMEFA - Medical Consultation",
            style = MaterialTheme.typography.headlineMedium,
            modifier = Modifier.fillMaxWidth()
        )

        // Mode Selection
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(50.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = { viewModel.selectMode(ConsultMode.Audio) },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = if (uiState.selectedMode is ConsultMode.Audio)
                        MaterialTheme.colorScheme.primary
                    else
                        MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Text("🎤 Audio")
            }
            
            Button(
                onClick = { viewModel.selectMode(ConsultMode.Image) },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = if (uiState.selectedMode is ConsultMode.Image)
                        MaterialTheme.colorScheme.primary
                    else
                        MaterialTheme.colorScheme.surfaceVariant
                )
            ) {
                Text("🖼️ Image")
            }
        }

        // Mode-specific content
        when (uiState.selectedMode) {
            ConsultMode.Audio -> AudioConsultContent(viewModel, uiState)
            ConsultMode.Image -> ImageConsultContent(viewModel, uiState, imageLauncher)
        }

        // Response section
        if (uiState.consultResponse.isNotEmpty()) {
            Card(
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        text = "Response",
                        style = MaterialTheme.typography.titleMedium
                    )
                    Text(
                        text = uiState.consultResponse,
                        style = MaterialTheme.typography.bodyMedium
                    )
                    TextButton(onClick = { viewModel.clearResponse() }) {
                        Text("Clear response")
                    }
                }
            }
        }

        // Error message
        if (uiState.errorMessage != null) {
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(MaterialTheme.colorScheme.errorContainer)
            ) {
                Text(
                    text = uiState.errorMessage!!,
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier.padding(16.dp),
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }

        // Loading indicator
        if (uiState.isLoading) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(50.dp),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        }

        // Bottom action buttons
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(45.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = onNavigateBack,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.secondary
                )
            ) {
                Text("← Back")
            }
            
            Button(
                onClick = {
                    val intent = Intent(context, SettingsActivity::class.java)
                    context.startActivity(intent)
                },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.tertiary
                )
            ) {
                Text("⚙️ Settings")
            }
        }
    }
}

@Composable
fun AudioConsultContent(
    viewModel: ConsultViewModel,
    uiState: com.healthcare.android.viewmodel.ConsultUiState
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text(
                text = "Audio Consultation",
                style = MaterialTheme.typography.titleMedium
            )
            
            Text(
                text = "Press record to capture ${uiState.recordingDurationMs / 1000} seconds of audio",
                style = MaterialTheme.typography.bodySmall,
                fontSize = 12.sp
            )

            if (uiState.isRecording) {
                Text(
                    text = "🔴 Recording... ${uiState.recordingSecondsRemaining}s remaining",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }

            Button(
                onClick = { viewModel.startAudioRecording() },
                modifier = Modifier
                    .width(150.dp)
                    .height(50.dp),
                enabled = !uiState.isRecording && !uiState.isLoading && uiState.microPermissionGranted
            ) {
                Text("🎤 Record")
            }

            if (!uiState.microPermissionGranted) {
                Text(
                    text = "Microphone permission required",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
        }
    }
}

@Composable
fun ImageConsultContent(
    viewModel: ConsultViewModel,
    uiState: com.healthcare.android.viewmodel.ConsultUiState,
    imageLauncher: androidx.activity.result.ActivityResultLauncher<androidx.activity.result.PickVisualMediaRequest>
) {
    Card(
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Image Consultation",
                style = MaterialTheme.typography.titleMedium
            )

            // Image preview
            if (uiState.selectedImageUri != null) {
                AsyncImage(
                    model = uiState.selectedImageUri,
                    contentDescription = "Selected image",
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(200.dp),
                    contentScale = ContentScale.Crop
                )
            } else {
                Surface(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(150.dp)
                        .background(MaterialTheme.colorScheme.surfaceVariant),
                    color = MaterialTheme.colorScheme.surface
                ) {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center
                    ) {
                        Text("No image selected")
                    }
                }
            }

            // Pick image button
            Button(
                onClick = {
                    imageLauncher.launch(
                        androidx.activity.result.PickVisualMediaRequest(
                            mediaType = androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia.ImageOnly
                        )
                    )
                },
                modifier = Modifier.fillMaxWidth(),
                enabled = !uiState.isLoading
            ) {
                Text("📁 Select Image")
            }

            // Question input
            OutlinedTextField(
                value = uiState.imageQuestion,
                onValueChange = { viewModel.setImageQuestion(it) },
                label = { Text("Question about the image") },
                modifier = Modifier.fillMaxWidth(),
                maxLines = 3,
                enabled = !uiState.isLoading && uiState.selectedImageUri != null
            )

            // Submit button
            Button(
                onClick = { viewModel.submitImageConsultWithUri() },
                modifier = Modifier.fillMaxWidth(),
                enabled = !uiState.isLoading && 
                         uiState.selectedImageUri != null && 
                         uiState.imageQuestion.isNotBlank()
            ) {
                Text("📤 Submit")
            }

        }
    }
}
