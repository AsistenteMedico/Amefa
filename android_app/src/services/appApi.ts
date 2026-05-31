import type {
  ChatMessage,
  ClinicalResult,
  ConsultationHistoryItem,
  MedicationReminder,
  MoodLog,
  WearableStats,
} from "../types";

export type RuntimeMode = "proxy" | "direct";

export type RuntimeSettings = {
  backendBaseUrl: string;
  deviceId: string;
  language: string;
};

export type ConfigStatus = {
  hasGeminiKey: boolean;
  backendMode: boolean;
  appName: string;
  timestamp: string;
  runtimeMode: RuntimeMode;
  backendBaseUrl: string;
  backendReachable: boolean;
  deviceId: string;
  language: string;
};

export type DashboardData = {
  history: ConsultationHistoryItem[];
  reminders: MedicationReminder[];
  wearable: WearableStats;
  clinical: ClinicalResult[];
  moodLogs: MoodLog[];
};

type BackendTokenCache = {
  accessToken: string;
  expiresAtMs: number;
};

type BackendConsultResult = {
  consult_id?: string;
  response_text?: string;
};

type AsyncJobEnqueueResponse = {
  job_id: string;
  modality: "text" | "audio" | "image";
  status: string;
  status_url: string;
  events_url: string;
  result_url: string;
};

export type AsyncConsultJobStatus = {
  job_id: string;
  status: string;
  stage: string;
  progress: number;
  created_at: number;
  updated_at: number;
  error?: string | null;
  result_ready: boolean;
};

type ReminderMutationResponse = {
  success: boolean;
  reminders: MedicationReminder[];
};

type HistoryMutationResponse = {
  success: boolean;
};

type ClinicalFetchResponse = {
  success: boolean;
  adjustmentMessage: string;
};

const SETTINGS_KEY = "amefa-runtime-settings-v1";
const DASHBOARD_KEY = "amefa-dashboard-store-v1";
const FORCE_DIRECT_KEY = "amefa-force-direct-mode";

const DEFAULT_SETTINGS: RuntimeSettings = {
  backendBaseUrl: "",
  deviceId: "android-app-client",
  language: "es",
};

const DEFAULT_DASHBOARD: DashboardData = {
  history: [],
  reminders: [
    {
      id: "r1",
      name: "Amoxicilina 500mg",
      dosage: "1 cápsula cada 8 horas",
      frequency: "Cada 8 horas",
      time: "08:00 / 16:00 / 00:00",
      active: true,
      notes: "Tomar después de comer",
    },
    {
      id: "r2",
      name: "Ibuprofeno 400mg",
      dosage: "1 comprimido si hay dolor",
      frequency: "Sintomático",
      time: "Bajo demanda",
      active: true,
      notes: "No exceder 3 al día",
    },
  ],
  wearable: {
    bloodPressureHistory: [
      { date: "2026-05-21", systolic: 120, diastolic: 80, pr: 72 },
      { date: "2026-05-22", systolic: 122, diastolic: 81, pr: 75 },
      { date: "2026-05-23", systolic: 118, diastolic: 79, pr: 68 },
      { date: "2026-05-24", systolic: 121, diastolic: 80, pr: 70 },
      { date: "2026-05-25", systolic: 124, diastolic: 82, pr: 74 },
      { date: "2026-05-26", systolic: 119, diastolic: 78, pr: 71 },
      { date: "2026-05-27", systolic: 120, diastolic: 80, pr: 72 },
    ],
    heartRateHistory: [
      { time: "08:00", hr: 68, activeEnergy: 45 },
      { time: "10:00", hr: 72, activeEnergy: 90 },
      { time: "12:00", hr: 110, activeEnergy: 340 },
      { time: "14:00", hr: 78, activeEnergy: 80 },
      { time: "16:00", hr: 70, activeEnergy: 60 },
      { time: "18:00", hr: 85, activeEnergy: 150 },
      { time: "20:00", hr: 74, activeEnergy: 95 },
      { time: "22:00", hr: 64, activeEnergy: 30 },
    ],
    pedometerSum: 8420,
    caloriesBurned: 480,
    sleepHours: 7.5,
  },
  clinical: [
    {
      id: "clin-1",
      date: "2026-04-15",
      type: "Hemograma & Bioquímica",
      laboratory: "Laboratorios Central-Salud",
      status: "Completado",
      recommendations: "Todo dentro del rango normal. Mantener hidratación adecuada.",
      parameters: [
        { name: "Glóbulos Rojos", value: "4.8 M/µL", status: "NORMAL" },
        { name: "Hemoglobina", value: "14.2 g/dL", status: "NORMAL" },
        { name: "Glucosa en ayunas", value: "92 mg/dL", status: "NORMAL" },
        { name: "Colesterol Total", value: "185 mg/dL", status: "NORMAL" },
      ],
    },
  ],
  moodLogs: [
    { date: "2026-05-24", mood: "Optimista", level: 8, notes: "Buen día de caminata" },
    { date: "2026-05-25", mood: "Cansado", level: 5, notes: "Mucho trabajo acumulado" },
    { date: "2026-05-26", mood: "Bien", level: 7, notes: "Charlé con una amiga" },
    { date: "2026-05-27", mood: "Tranquilo", level: 8, notes: "Tomando una infusión relajante" },
  ],
};

let backendTokenCache: BackendTokenCache | null = null;

function hasWindow(): boolean {
  return typeof window !== "undefined";
}

function deepClone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function safeJsonParse<T>(rawValue: string | null, fallback: T): T {
  if (!rawValue) {
    return fallback;
  }
  try {
    return JSON.parse(rawValue) as T;
  } catch {
    return fallback;
  }
}

function normalizeBaseUrl(url: string): string {
  return url.trim().replace(/\/+$/, "");
}

function detectNativeRuntime(): boolean {
  if (!hasWindow()) {
    return false;
  }

  const candidate = (window as any).Capacitor;
  if (candidate?.isNativePlatform) {
    try {
      return !!candidate.isNativePlatform();
    } catch {
      return true;
    }
  }

  return Boolean(candidate) || window.location.protocol === "capacitor:";
}

export function isDirectApiMode(): boolean {
  if (!hasWindow()) {
    return false;
  }

  if (window.localStorage.getItem(FORCE_DIRECT_KEY) === "true") {
    return true;
  }

  return detectNativeRuntime();
}

export function loadRuntimeSettings(): RuntimeSettings {
  if (!hasWindow()) {
    return { ...DEFAULT_SETTINGS };
  }

  const stored = safeJsonParse<Partial<RuntimeSettings>>(window.localStorage.getItem(SETTINGS_KEY), {});
  return {
    backendBaseUrl: normalizeBaseUrl(stored.backendBaseUrl || DEFAULT_SETTINGS.backendBaseUrl),
    deviceId: (stored.deviceId || DEFAULT_SETTINGS.deviceId).trim() || DEFAULT_SETTINGS.deviceId,
    language: (stored.language || DEFAULT_SETTINGS.language).trim() || DEFAULT_SETTINGS.language,
  };
}

export function saveRuntimeSettings(partial: Partial<RuntimeSettings>): RuntimeSettings {
  const merged = {
    ...loadRuntimeSettings(),
    ...partial,
  };

  const normalized: RuntimeSettings = {
    backendBaseUrl: normalizeBaseUrl(merged.backendBaseUrl || ""),
    deviceId: (merged.deviceId || DEFAULT_SETTINGS.deviceId).trim() || DEFAULT_SETTINGS.deviceId,
    language: (merged.language || DEFAULT_SETTINGS.language).trim() || DEFAULT_SETTINGS.language,
  };

  if (hasWindow()) {
    window.localStorage.setItem(SETTINGS_KEY, JSON.stringify(normalized));
  }
  backendTokenCache = null;
  return normalized;
}

function readDashboardStore(): DashboardData {
  if (!hasWindow()) {
    return deepClone(DEFAULT_DASHBOARD);
  }

  const defaults = deepClone(DEFAULT_DASHBOARD);
  const stored = safeJsonParse<Partial<DashboardData>>(window.localStorage.getItem(DASHBOARD_KEY), {});
  return {
    history: Array.isArray(stored.history) ? stored.history : defaults.history,
    reminders: Array.isArray(stored.reminders) ? stored.reminders : defaults.reminders,
    wearable: stored.wearable || defaults.wearable,
    clinical: Array.isArray(stored.clinical) ? stored.clinical : defaults.clinical,
    moodLogs: Array.isArray(stored.moodLogs) ? stored.moodLogs : defaults.moodLogs,
  };
}

function writeDashboardStore(store: DashboardData): DashboardData {
  if (hasWindow()) {
    window.localStorage.setItem(DASHBOARD_KEY, JSON.stringify(store));
  }
  return store;
}

function nowSeconds(): number {
  return Math.floor(Date.now() / 1000);
}

function parseError(error: unknown): string {
  return error instanceof Error ? error.message : "Error desconocido";
}

function normalizeImageBase64(imageBase64: string): string {
  return imageBase64.replace(/^data:image\/\w+;base64,/, "");
}

function detectImageFormat(mimeType?: string): "jpeg" | "png" {
  return (mimeType || "").toLowerCase().includes("png") ? "png" : "jpeg";
}

function extractBackendError(payload: any, fallback: string): string {
  if (typeof payload?.detail === "string" && payload.detail.trim()) {
    return payload.detail.trim();
  }
  if (Array.isArray(payload?.detail)) {
    const messages = payload.detail
      .map((item: any) => (typeof item?.msg === "string" ? item.msg.trim() : ""))
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join(" | ");
    }
  }
  if (typeof payload?.error === "string" && payload.error.trim()) {
    return payload.error.trim();
  }
  return fallback;
}

async function parseJsonResponse(response: Response): Promise<any> {
  const text = await response.text();
  if (!text.trim()) {
    return {};
  }
  try {
    return JSON.parse(text);
  } catch {
    return { raw: text };
  }
}

async function fetchProxyJson<T>(pathname: string, init?: RequestInit): Promise<T> {
  const response = await fetch(pathname, init);
  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(extractBackendError(payload, `${response.status} ${response.statusText}`));
  }
  return payload as T;
}

async function getBackendToken(forceRefresh = false): Promise<string> {
  const settings = loadRuntimeSettings();
  if (!settings.backendBaseUrl) {
    throw new Error("Configura la URL del backend en Ajustes antes de consultar.");
  }

  const now = Date.now();
  if (!forceRefresh && backendTokenCache && now < backendTokenCache.expiresAtMs - 60_000) {
    return backendTokenCache.accessToken;
  }

  const response = await fetch(`${settings.backendBaseUrl}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject: settings.deviceId }),
    signal: AbortSignal.timeout(20_000),
  });

  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(`Auth backend HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }

  const accessToken = typeof payload?.access_token === "string" ? payload.access_token.trim() : "";
  if (!accessToken) {
    throw new Error("El backend no devolvió access_token.");
  }

  const expiresInSeconds = Number(payload?.expires_in || 900);
  backendTokenCache = {
    accessToken,
    expiresAtMs: now + Math.max(60, expiresInSeconds) * 1000,
  };
  return accessToken;
}

async function postDirectBackendJson(pathname: string, body: object, retryWithFreshToken = true): Promise<any> {
  const settings = loadRuntimeSettings();
  const token = await getBackendToken(!retryWithFreshToken);
  const response = await fetch(`${settings.backendBaseUrl}${pathname}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(120_000),
  });

  if (response.status === 401 && retryWithFreshToken) {
    backendTokenCache = null;
    return postDirectBackendJson(pathname, body, false);
  }

  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(`Backend HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }

  return payload;
}

async function getDirectBackendJson(pathname: string, retryWithFreshToken = true): Promise<any> {
  const settings = loadRuntimeSettings();
  const token = await getBackendToken(!retryWithFreshToken);
  const response = await fetch(`${settings.backendBaseUrl}${pathname}`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    signal: AbortSignal.timeout(120_000),
  });

  if (response.status === 401 && retryWithFreshToken) {
    backendTokenCache = null;
    return getDirectBackendJson(pathname, false);
  }

  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(`Backend HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }
  return payload;
}

function parseSseLine(line: string): AsyncConsultJobStatus | null {
  if (!line.startsWith("data:")) {
    return null;
  }
  const data = line.slice(5).trim();
  if (!data || data === "{}") {
    return null;
  }
  try {
    const parsed = JSON.parse(data) as AsyncConsultJobStatus;
    if (!parsed || typeof parsed !== "object") {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

async function consumeSseEvents(url: string, token: string, onProgress?: (status: AsyncConsultJobStatus) => void): Promise<void> {
  const response = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "text/event-stream",
      Cache: "no-cache",
    },
  });

  if (!response.ok || !response.body) {
    const payload = await parseJsonResponse(response);
    throw new Error(`SSE HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      const parsed = parseSseLine(line);
      if (parsed && onProgress) {
        onProgress(parsed);
      }
    }
  }
}

export async function submitMedicalChatAsyncWithProgress(input: {
  message: string;
  chatHistory: ChatMessage[];
  onProgress?: (status: AsyncConsultJobStatus) => void;
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return submitMedicalChat({ message: input.message, chatHistory: input.chatHistory });
  }

  const settings = loadRuntimeSettings();
  const recentContext = Array.isArray(input.chatHistory)
    ? input.chatHistory
        .slice(-4)
        .map((message) => `${message.sender === "user" ? "Paciente" : "Asistente"}: ${message.text}`)
        .join("\n")
    : "";

  const enqueuePayload: AsyncJobEnqueueResponse = await postDirectBackendJson("/consult/async/text", {
    device_id: settings.deviceId,
    timestamp: nowSeconds(),
    language: settings.language,
    query_type: "symptoms",
    text: input.message,
    context_hint: recentContext || undefined,
  });

  const token = await getBackendToken();
  await consumeSseEvents(`${settings.backendBaseUrl}${enqueuePayload.events_url}`, token, input.onProgress);

  const finalStatus = (await getDirectBackendJson(enqueuePayload.status_url)) as AsyncConsultJobStatus;
  if (finalStatus.status !== "completed") {
    throw new Error(finalStatus.error || "La consulta asíncrona no se completó correctamente.");
  }

  const resultPayload: BackendConsultResult = await getDirectBackendJson(enqueuePayload.result_url);
  const resultText = resultPayload.response_text || "No obtuve respuesta del backend médico.";
  const historyItem = pushHistoryItem("Consulta Médica", input.message, resultText, false, resultPayload.consult_id);
  return { result: resultText, historyItem, consultId: resultPayload.consult_id };
}

export async function submitDrugConsultationAsyncWithProgress(input: {
  imageBase64: string | null;
  mimeType: string | null;
  prompt: string;
  onProgress?: (status: AsyncConsultJobStatus) => void;
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return submitDrugConsultation({
      imageBase64: input.imageBase64,
      mimeType: input.mimeType,
      prompt: input.prompt,
    });
  }

  const settings = loadRuntimeSettings();
  const finalPrompt = input.prompt || "¿Para qué sirve este fármaco?";

  const enqueuePayload: AsyncJobEnqueueResponse = input.imageBase64
    ? await postDirectBackendJson("/consult/async/image", {
        device_id: settings.deviceId,
        timestamp: nowSeconds(),
        language: settings.language,
        query_type: "medication",
        format: detectImageFormat(input.mimeType || undefined),
        image_base64: normalizeImageBase64(input.imageBase64),
        question: finalPrompt,
      })
    : await postDirectBackendJson("/consult/async/text", {
        device_id: settings.deviceId,
        timestamp: nowSeconds(),
        language: settings.language,
        query_type: "medication",
        text: finalPrompt,
      });

  const token = await getBackendToken();
  await consumeSseEvents(`${settings.backendBaseUrl}${enqueuePayload.events_url}`, token, input.onProgress);

  const finalStatus = (await getDirectBackendJson(enqueuePayload.status_url)) as AsyncConsultJobStatus;
  if (finalStatus.status !== "completed") {
    throw new Error(finalStatus.error || "La consulta asíncrona de fármacos no se completó correctamente.");
  }

  const resultPayload: BackendConsultResult = await getDirectBackendJson(enqueuePayload.result_url);
  const resultText = resultPayload.response_text || "No se pudo extraer respuesta clínica del backend.";
  const historyItem = pushHistoryItem("Fármaco/Prospecto", finalPrompt, resultText, !!input.imageBase64, resultPayload.consult_id);
  return { result: resultText, historyItem, consultId: resultPayload.consult_id };
}

export async function submitPsychologyChatAsyncWithProgress(input: {
  message: string;
  moodValue: string;
  chatHistory: ChatMessage[];
  onProgress?: (status: AsyncConsultJobStatus) => void;
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return submitPsychologyChat({
      message: input.message,
      moodValue: input.moodValue,
      chatHistory: input.chatHistory,
    });
  }

  const settings = loadRuntimeSettings();
  const recentContext = Array.isArray(input.chatHistory)
    ? input.chatHistory
        .slice(-4)
        .map((message) => `${message.sender === "user" ? "Consultante" : "Terapeuta"}: ${message.text}`)
        .join("\n")
    : "";
  const contextHint = [`Estado de ánimo actual: ${input.moodValue || "Normal"}`, recentContext]
    .filter(Boolean)
    .join("\n");

  const enqueuePayload: AsyncJobEnqueueResponse = await postDirectBackendJson("/consult/async/text", {
    device_id: settings.deviceId,
    timestamp: nowSeconds(),
    language: settings.language,
    query_type: "mental_health",
    text: input.message,
    context_hint: contextHint,
  });

  const token = await getBackendToken();
  await consumeSseEvents(`${settings.backendBaseUrl}${enqueuePayload.events_url}`, token, input.onProgress);

  const finalStatus = (await getDirectBackendJson(enqueuePayload.status_url)) as AsyncConsultJobStatus;
  if (finalStatus.status !== "completed") {
    throw new Error(finalStatus.error || "El soporte asíncrono no se completó correctamente.");
  }

  const resultPayload: BackendConsultResult = await getDirectBackendJson(enqueuePayload.result_url);
  const resultText = resultPayload.response_text || "No se ha podido procesar el soporte emocional desde backend.";
  const historyItem = pushHistoryItem("Soporte Psicoemocional", input.message, resultText, false, resultPayload.consult_id);
  return { result: resultText, historyItem, consultId: resultPayload.consult_id };
}

function pushHistoryItem(
  type: ConsultationHistoryItem["type"],
  query: string,
  response: string,
  hasImage = false,
  id?: string,
): ConsultationHistoryItem {
  const store = readDashboardStore();
  const historyItem: ConsultationHistoryItem = {
    id: id || `h-${Date.now()}`,
    date: new Date().toLocaleString(),
    type,
    query,
    response,
    hasImage,
  };
  store.history.unshift(historyItem);
  writeDashboardStore(store);
  return historyItem;
}

function updateStore(mutator: (store: DashboardData) => void): DashboardData {
  const store = readDashboardStore();
  mutator(store);
  return writeDashboardStore(store);
}

async function generateClinicalAdjustmentMessage(): Promise<string> {
  const settings = loadRuntimeSettings();
  const store = readDashboardStore();
  const latestClinical = store.clinical[0];
  if (!settings.backendBaseUrl || !latestClinical) {
    return "Nuevo informe clínico detectado. Revísalo junto con tus recordatorios y controla la evolución con un profesional si aparecen síntomas de alarma.";
  }

  try {
    const summary = latestClinical.parameters
      .map((parameter) => `${parameter.name}: ${parameter.value} (${parameter.status})`)
      .join("; ");
    const consultResult: BackendConsultResult = await postDirectBackendJson("/consult/text", {
      device_id: settings.deviceId,
      timestamp: nowSeconds(),
      language: settings.language,
      query_type: "general",
      text: `Resume de forma preventiva el siguiente informe clínico en 2 o 3 frases claras: ${latestClinical.type}. Parámetros: ${summary}.`,
      context_hint: `Recordatorios activos: ${store.reminders
        .filter((reminder) => reminder.active)
        .map((reminder) => `${reminder.name} (${reminder.dosage}, ${reminder.time})`)
        .join(" | ")}`,
    });
    return consultResult.response_text || latestClinical.recommendations;
  } catch {
    return latestClinical.recommendations;
  }
}

export async function getConfigStatus(): Promise<ConfigStatus> {
  const settings = loadRuntimeSettings();
  if (!isDirectApiMode()) {
    try {
      const payload = await fetchProxyJson<any>("/api/config-status");
      return {
        hasGeminiKey: Boolean(payload?.hasGeminiKey),
        backendMode: Boolean(payload?.backendMode),
        appName: payload?.appName || "Consulta Médica y Soporte Emocional",
        timestamp: payload?.timestamp || new Date().toISOString(),
        runtimeMode: "proxy",
        backendBaseUrl: settings.backendBaseUrl,
        backendReachable: Boolean(payload?.backendMode),
        deviceId: settings.deviceId,
        language: settings.language,
      };
    } catch {
      return {
        hasGeminiKey: false,
        backendMode: false,
        appName: "Consulta Médica y Soporte Emocional",
        timestamp: new Date().toISOString(),
        runtimeMode: "proxy",
        backendBaseUrl: settings.backendBaseUrl,
        backendReachable: false,
        deviceId: settings.deviceId,
        language: settings.language,
      };
    }
  }

  let backendReachable = false;
  if (settings.backendBaseUrl) {
    try {
      const response = await fetch(`${settings.backendBaseUrl}/health`, {
        method: "GET",
        signal: AbortSignal.timeout(8_000),
      });
      backendReachable = response.ok;
    } catch {
      backendReachable = false;
    }
  }

  return {
    hasGeminiKey: Boolean(settings.backendBaseUrl),
    backendMode: Boolean(settings.backendBaseUrl),
    appName: "Consulta Médica y Soporte Emocional",
    timestamp: new Date().toISOString(),
    runtimeMode: "direct",
    backendBaseUrl: settings.backendBaseUrl,
    backendReachable,
    deviceId: settings.deviceId,
    language: settings.language,
  };
}

export async function getDashboardData(): Promise<DashboardData> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<DashboardData>("/api/dashboard-data");
  }

  return readDashboardStore();
}

export async function addBloodPressure(systolic: number, diastolic: number, pulse: number): Promise<{ success: boolean }> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<{ success: boolean }>("/api/wearable/bp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ systolic, diastolic, pr: pulse }),
    });
  }

  updateStore((store) => {
    store.wearable.bloodPressureHistory.push({
      date: new Date().toISOString().slice(0, 10),
      systolic,
      diastolic,
      pr: pulse,
    });
    if (store.wearable.bloodPressureHistory.length > 10) {
      store.wearable.bloodPressureHistory.shift();
    }
  });
  return { success: true };
}

export async function addMoodLog(mood: string, level: number, notes: string): Promise<{ success: boolean }> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<{ success: boolean }>("/api/mood/log", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mood, level, notes }),
    });
  }

  updateStore((store) => {
    store.moodLogs.unshift({
      date: new Date().toISOString().slice(0, 10),
      mood,
      level,
      notes,
    });
  });
  return { success: true };
}

export async function autoFetchClinicalResults(): Promise<ClinicalFetchResponse> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<ClinicalFetchResponse>("/api/clinical-results/auto-fetch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
  }

  updateStore((store) => {
    store.clinical.unshift({
      id: `clin-${Date.now()}`,
      date: new Date().toISOString().slice(0, 10),
      type: "Panel metabólico preventivo",
      laboratory: "Sincronización Android local",
      status: "Completado",
      recommendations: "Analizando el nuevo informe clínico...",
      parameters: [
        { name: "Glucosa", value: "96 mg/dL", status: "NORMAL" },
        { name: "Triglicéridos", value: "154 mg/dL", status: "ALTERADO" },
        { name: "Vitamina D", value: "27 ng/mL", status: "ALTERADO" },
        { name: "PCR", value: "0.4 mg/dL", status: "NORMAL" },
      ],
    });
  });

  const adjustmentMessage = await generateClinicalAdjustmentMessage();
  updateStore((store) => {
    if (store.clinical[0]) {
      store.clinical[0].recommendations = adjustmentMessage;
    }
  });

  return {
    success: true,
    adjustmentMessage,
  };
}

export async function addReminder(name: string, dosage: string, time: string, notes: string): Promise<ReminderMutationResponse> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<ReminderMutationResponse>("/api/reminders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, dosage, time, notes }),
    });
  }

  const store = updateStore((dashboard) => {
    dashboard.reminders.push({
      id: `r-${Date.now()}`,
      name,
      dosage,
      frequency: "Personalizado",
      time,
      active: true,
      notes,
    });
  });

  return { success: true, reminders: store.reminders };
}

export async function syncReminderToggle(id: string): Promise<ReminderMutationResponse> {
  const store = updateStore((dashboard) => {
    dashboard.reminders = dashboard.reminders.map((reminder) =>
      reminder.id === id ? { ...reminder, active: !reminder.active } : reminder,
    );
  });

  return { success: true, reminders: store.reminders };
}

export async function deleteReminder(id: string): Promise<ReminderMutationResponse> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<ReminderMutationResponse>(`/api/reminders/${id}`, {
      method: "DELETE",
    });
  }

  const store = updateStore((dashboard) => {
    dashboard.reminders = dashboard.reminders.filter((reminder) => reminder.id !== id);
  });

  return { success: true, reminders: store.reminders };
}

export async function clearHistory(): Promise<HistoryMutationResponse> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<HistoryMutationResponse>("/api/history/clear", {
      method: "POST",
    });
  }

  updateStore((dashboard) => {
    dashboard.history = [];
  });

  return { success: true };
}

export async function submitDrugConsultation(input: {
  imageBase64: string | null;
  mimeType: string | null;
  prompt: string;
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }>("/api/gemini/leaflet", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        imageBase64: input.imageBase64,
        mimeType: input.mimeType,
        prompt: input.prompt,
      }),
    });
  }

  const settings = loadRuntimeSettings();
  const finalPrompt = input.prompt || "¿Para qué sirve este fármaco?";

  try {
    let consultResult: BackendConsultResult;
    if (input.imageBase64) {
      consultResult = await postDirectBackendJson("/consult/image", {
        device_id: settings.deviceId,
        timestamp: nowSeconds(),
        language: settings.language,
        query_type: "medication",
        format: detectImageFormat(input.mimeType || undefined),
        image_base64: normalizeImageBase64(input.imageBase64),
        question: finalPrompt,
      });
    } else {
      consultResult = await postDirectBackendJson("/consult/text", {
        device_id: settings.deviceId,
        timestamp: nowSeconds(),
        language: settings.language,
        query_type: "medication",
        text: finalPrompt,
      });
    }

    const resultText = consultResult.response_text || "No se pudo extraer respuesta clínica del backend.";
    const historyItem = pushHistoryItem("Fármaco/Prospecto", finalPrompt, resultText, !!input.imageBase64, consultResult.consult_id);
    return { result: resultText, historyItem, consultId: consultResult.consult_id };
  } catch (error) {
    throw new Error(parseError(error));
  }
}

export async function submitMedicalChat(input: {
  message: string;
  chatHistory: ChatMessage[];
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }>("/api/gemini/medical-chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
  }

  const settings = loadRuntimeSettings();
  const recentContext = Array.isArray(input.chatHistory)
    ? input.chatHistory
        .slice(-4)
        .map((message) => `${message.sender === "user" ? "Paciente" : "Asistente"}: ${message.text}`)
        .join("\n")
    : "";

  try {
    const consultResult: BackendConsultResult = await postDirectBackendJson("/consult/text", {
      device_id: settings.deviceId,
      timestamp: nowSeconds(),
      language: settings.language,
      query_type: "symptoms",
      text: input.message,
      context_hint: recentContext || undefined,
    });

    const resultText = consultResult.response_text || "No obtuve respuesta del backend médico.";
    const historyItem = pushHistoryItem("Consulta Médica", input.message, resultText, false, consultResult.consult_id);
    return { result: resultText, historyItem, consultId: consultResult.consult_id };
  } catch (error) {
    throw new Error(parseError(error));
  }
}

export async function submitPsychologyChat(input: {
  message: string;
  moodValue: string;
  chatHistory: ChatMessage[];
}): Promise<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }> {
  if (!isDirectApiMode()) {
    return fetchProxyJson<{ result: string; historyItem?: ConsultationHistoryItem; consultId?: string }>("/api/gemini/psychology-chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
  }

  const settings = loadRuntimeSettings();
  const recentContext = Array.isArray(input.chatHistory)
    ? input.chatHistory
        .slice(-4)
        .map((message) => `${message.sender === "user" ? "Consultante" : "Terapeuta"}: ${message.text}`)
        .join("\n")
    : "";
  const contextHint = [`Estado de ánimo actual: ${input.moodValue || "Normal"}`, recentContext]
    .filter(Boolean)
    .join("\n");

  try {
    const consultResult: BackendConsultResult = await postDirectBackendJson("/consult/text", {
      device_id: settings.deviceId,
      timestamp: nowSeconds(),
      language: settings.language,
      query_type: "mental_health",
      text: input.message,
      context_hint: contextHint,
    });

    const resultText = consultResult.response_text || "No se ha podido procesar el soporte emocional desde backend.";
    const historyItem = pushHistoryItem("Soporte Psicoemocional", input.message, resultText, false, consultResult.consult_id);
    return { result: resultText, historyItem, consultId: consultResult.consult_id };
  } catch (error) {
    throw new Error(parseError(error));
  }
}