# Proguard rules for AMEFA Android Client

# Keep application classes
-keep class com.healthcare.android.** { *; }

# Keep Retrofit interfaces
-keep interface com.healthcare.android.data.ApiService { *; }

# Keep Serialization classes
-keep class kotlinx.serialization.** { *; }
-keepattributes InnerClasses,EnclosingMethod
-keepattributes Signature

# Keep Compose
-keep class androidx.compose.** { *; }

# Keep Coil
-keep class coil.** { *; }

# Keep OkHttp
-keep class okhttp3.** { *; }
-keep class okio.** { *; }

# Suppress warnings
-dontwarn com.squareup.**
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn org.slf4j.**
