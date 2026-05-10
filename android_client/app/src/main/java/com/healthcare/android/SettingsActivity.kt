package com.healthcare.android

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.healthcare.android.data.SettingsRepository
import com.healthcare.android.ui.theme.AMEFAAndroidClientTheme

class SettingsActivity : ComponentActivity() {
    private lateinit var settingsRepository: SettingsRepository

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        settingsRepository = SettingsRepository(this)

        setContent {
            AMEFAAndroidClientTheme {
                SettingsScreen(
                    settingsRepository = settingsRepository,
                    onBackClick = { finish() }
                )
            }
        }
    }
}

@Composable
fun SettingsScreen(
    settingsRepository: SettingsRepository,
    onBackClick: () -> Unit
) {
    var backendUrl by remember { mutableStateOf(settingsRepository.getBackendUrl()) }
    var backendPort by remember { mutableStateOf(settingsRepository.getBackendPort()) }
    var useHttps by remember { mutableStateOf(settingsRepository.useHttps()) }
    var recordingDuration by remember { mutableStateOf(settingsRepository.getRecordingDurationMs().toString()) }
    var saveSuccess by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Header
        Text(
            text = "⚙️ Backend Settings",
            style = MaterialTheme.typography.headlineMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.fillMaxWidth()
        )

        // Info card
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant
            )
        ) {
            Column(
                modifier = Modifier.padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    text = "Configure Backend Server",
                    style = MaterialTheme.typography.bodySmall,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "Enter the address and port of your AMEFA backend server (local IP or domain)",
                    style = MaterialTheme.typography.bodySmall,
                    fontSize = 11.sp
                )
            }
        }

        // Backend URL input
        OutlinedTextField(
            value = backendUrl,
            onValueChange = { backendUrl = it },
            label = { Text("Backend Host") },
            placeholder = { Text("192.168.1.100 or example.com") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            supportingText = { Text("IP address or domain") }
        )

        // Backend Port input
        OutlinedTextField(
            value = backendPort,
            onValueChange = { 
                if (it.all { c -> c.isDigit() } || it.isEmpty()) {
                    backendPort = it
                }
            },
            label = { Text("Port") },
            placeholder = { Text("8000") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )

        // HTTPS toggle
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "Use HTTPS (Secure)",
                style = MaterialTheme.typography.bodyMedium
            )
            Switch(
                checked = useHttps,
                onCheckedChange = { useHttps = it }
            )
        }

        Divider()

        // Recording duration
        Text(
            text = "Recording Duration",
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.Bold
        )

        OutlinedTextField(
            value = recordingDuration,
            onValueChange = {
                if (it.all { c -> c.isDigit() } || it.isEmpty()) {
                    recordingDuration = it
                }
            },
            label = { Text("Duration (milliseconds)") },
            placeholder = { Text("4000") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            supportingText = { Text("Default: 4000 ms (4 seconds)") }
        )

        // Success message
        if (saveSuccess) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.15f)
                )
            ) {
                Text(
                    text = "✅ Settings saved successfully!",
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }

        // Error message
        errorMessage?.let {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer
                )
            ) {
                Text(
                    text = "❌ Error: $it",
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodySmall
                )
            }
        }

        // Display current configuration
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.secondaryContainer
            )
        ) {
            Column(
                modifier = Modifier.padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                Text(
                    text = "Current Configuration",
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "URL: ${settingsRepository.buildBaseUrl()}",
                    style = MaterialTheme.typography.bodySmall,
                    fontSize = 10.sp,
                    modifier = Modifier.padding(top = 4.dp)
                )
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        // Buttons
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(50.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = {
                    // Validate inputs
                    if (backendUrl.isBlank()) {
                        errorMessage = "Backend host cannot be empty"
                        return@Button
                    }
                    if (backendPort.isBlank()) {
                        errorMessage = "Port cannot be empty"
                        return@Button
                    }
                    val port = backendPort.toIntOrNull()
                    if (port == null || port !in 1..65535) {
                        errorMessage = "Port must be between 1 and 65535"
                        return@Button
                    }

                    // Save settings
                    settingsRepository.setBackendUrl(backendUrl)
                    settingsRepository.setBackendPort(backendPort)
                    settingsRepository.setUseHttps(useHttps)
                    
                    val duration = recordingDuration.toIntOrNull() ?: 4000
                    if (duration in 1000..60000) {
                        settingsRepository.setRecordingDurationMs(duration)
                    }

                    saveSuccess = true
                    errorMessage = null
                    
                    // Clear message after 2 seconds
                    android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                        saveSuccess = false
                    }, 2000)
                },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary
                )
            ) {
                Text("💾 Save Settings")
            }

            Button(
                onClick = {
                    settingsRepository.resetToDefaults()
                    backendUrl = "localhost"
                    backendPort = "8000"
                    useHttps = false
                    recordingDuration = "4000"
                    errorMessage = null
                    saveSuccess = false
                },
                modifier = Modifier
                    .weight(1f)
                    .fillMaxHeight(),
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.secondary
                )
            ) {
                Text("🔄 Reset")
            }
        }

        Button(
            onClick = onBackClick,
            modifier = Modifier
                .fillMaxWidth()
                .height(45.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.tertiary
            )
        ) {
            Text("← Back")
        }
    }
}

// Helper function for TextField hint
@Composable
fun OutlinedTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: @Composable (() -> Unit)? = null,
    placeholder: @Composable (() -> Unit)? = null,
    helperText: String? = null,
    modifier: Modifier = Modifier,
    singleLine: Boolean = false
) {
    Column {
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            label = label,
            placeholder = placeholder,
            modifier = modifier,
            singleLine = singleLine
        )
        if (helperText != null) {
            Text(
                text = helperText,
                style = MaterialTheme.typography.bodySmall,
                fontSize = 10.sp,
                modifier = Modifier.padding(start = 12.dp, top = 4.dp),
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}
