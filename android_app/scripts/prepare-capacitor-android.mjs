import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, "..");
const nodeModulesOnly = process.argv.includes("--node-modules-only");

function readIfExists(filePath) {
  return fs.existsSync(filePath) ? fs.readFileSync(filePath, "utf8") : null;
}

function writeIfChanged(filePath, nextContent) {
  const current = readIfExists(filePath);
  if (current === null || current === nextContent) {
    return false;
  }

  fs.writeFileSync(filePath, nextContent, "utf8");
  return true;
}

function replaceAll(content, from, to) {
  return content.includes(from) ? content.split(from).join(to) : content;
}

function patchJava17(filePath) {
  const current = readIfExists(filePath);
  if (!current) {
    return false;
  }

  const next = replaceAll(current, "JavaVersion.VERSION_21", "JavaVersion.VERSION_17");
  return writeIfChanged(filePath, next);
}

function patchVariablesGradle(filePath) {
  const current = readIfExists(filePath);
  if (!current) {
    return false;
  }

  let next = current
    .replace(/compileSdkVersion\s*=\s*\d+/g, "compileSdkVersion = 35")
    .replace(/targetSdkVersion\s*=\s*\d+/g, "targetSdkVersion = 35");

  if (/buildToolsVersion\s*=/.test(next)) {
    next = next.replace(/buildToolsVersion\s*=\s*'[^']+'/g, "buildToolsVersion = '34.0.0'");
  } else {
    next = next.replace(
      /targetSdkVersion\s*=\s*35/g,
      "targetSdkVersion = 35\n    buildToolsVersion = '34.0.0'",
    );
  }

  return writeIfChanged(filePath, next);
}

function ensureLineAfter(content, anchor, lineToInsert) {
  if (content.includes(lineToInsert)) {
    return content;
  }
  return content.replace(anchor, `${anchor}\n${lineToInsert}`);
}

function patchBuildToolsLine(filePath, anchor, lineToInsert) {
  const current = readIfExists(filePath);
  if (!current) {
    return false;
  }

  const next = ensureLineAfter(current, anchor, lineToInsert);
  return writeIfChanged(filePath, next);
}

function patchManifest(filePath) {
  const current = readIfExists(filePath);
  if (!current) {
    return false;
  }

  let next = current;
  if (!next.includes('android:usesCleartextTraffic="true"')) {
    next = next.replace(
      '        android:roundIcon="@mipmap/ic_launcher_round"',
      '        android:roundIcon="@mipmap/ic_launcher_round"\n        android:usesCleartextTraffic="true"',
    );
  }

  if (!next.includes('android.permission.CAMERA')) {
    next = next.replace(
      '    <!-- Permissions -->\n\n    <uses-permission android:name="android.permission.INTERNET" />',
      '    <!-- Permissions -->\n\n    <uses-permission android:name="android.permission.CAMERA" />\n    <uses-permission android:name="android.permission.INTERNET" />',
    );
  }

  if (!next.includes('android.permission.RECORD_AUDIO')) {
    next = next.replace(
      '    <uses-permission android:name="android.permission.INTERNET" />',
      '    <uses-permission android:name="android.permission.INTERNET" />\n    <uses-permission android:name="android.permission.RECORD_AUDIO" />',
    );
  }

  return writeIfChanged(filePath, next);
}

const changedFiles = [];

if (patchJava17(path.join(rootDir, "node_modules", "@capacitor", "android", "capacitor", "build.gradle"))) {
  changedFiles.push("node_modules/@capacitor/android/capacitor/build.gradle");
}

if (!nodeModulesOnly) {
  if (patchJava17(path.join(rootDir, "android", "app", "capacitor.build.gradle"))) {
    changedFiles.push("android/app/capacitor.build.gradle");
  }
  if (patchJava17(path.join(rootDir, "android", "capacitor-cordova-android-plugins", "build.gradle"))) {
    changedFiles.push("android/capacitor-cordova-android-plugins/build.gradle");
  }
  if (patchVariablesGradle(path.join(rootDir, "android", "variables.gradle"))) {
    changedFiles.push("android/variables.gradle");
  }
  if (
    patchBuildToolsLine(
      path.join(rootDir, "android", "app", "build.gradle"),
      '    namespace "com.amefa.mobile"',
      '    buildToolsVersion rootProject.ext.buildToolsVersion',
    )
  ) {
    changedFiles.push("android/app/build.gradle");
  }
  if (
    patchBuildToolsLine(
      path.join(rootDir, "android", "capacitor-cordova-android-plugins", "build.gradle"),
      '    namespace "capacitor.cordova.android.plugins"',
      "    buildToolsVersion project.hasProperty('buildToolsVersion') ? rootProject.ext.buildToolsVersion : '34.0.0'",
    )
  ) {
    changedFiles.push("android/capacitor-cordova-android-plugins/build.gradle");
  }
  if (patchManifest(path.join(rootDir, "android", "app", "src", "main", "AndroidManifest.xml"))) {
    changedFiles.push("android/app/src/main/AndroidManifest.xml");
  }
}

if (changedFiles.length > 0) {
  console.log(`[OK] Capacitor Android ajustado: ${changedFiles.join(", ")}`);
} else {
  console.log("[OK] Capacitor Android ya estaba normalizado.");
}