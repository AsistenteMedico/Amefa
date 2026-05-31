import express from "express";
import path from "path";
import { createServer as createViteServer } from "vite";
import dotenv from "dotenv";
import { GoogleGenAI } from "@google/genai";

dotenv.config();

const app = express();
const configuredPort = Number.parseInt((process.env.PORT || "").trim(), 10);
const PORT = Number.isFinite(configuredPort) && configuredPort > 0 ? configuredPort : 3000;
const backendBaseUrl = (process.env.BACKEND_BASE_URL || "").trim().replace(/\/+$/, "");
const backendDeviceId = (process.env.BACKEND_DEVICE_ID || "android-app-client").trim();
const backendLanguage = (process.env.BACKEND_LANGUAGE || "es").trim() || "es";

type BackendTokenCache = {
  accessToken: string;
  expiresAtMs: number;
};

type BackendConsultResult = {
  consult_id?: string;
  response_text?: string;
  transcript?: string;
  ocr_text?: string;
};

let backendTokenCache: BackendTokenCache | null = null;

// Access the API key and handle empty state gracefully
const geminiApiKey = process.env.GEMINI_API_KEY || "";
let ai: GoogleGenAI | null = null;

if (geminiApiKey) {
  try {
    ai = new GoogleGenAI({
      apiKey: geminiApiKey,
      httpOptions: {
        headers: {
          'User-Agent': 'aistudio-build',
        }
      }
    });
    console.log("Servidor: Cliente de GoogleGenAI iniciado correctamente.");
  } catch (error) {
    console.error("Servidor: Error al inicializar GoogleGenAI:", error);
  }
} else {
  console.log("Servidor: GEMINI_API_KEY no encontrada. El servidor operará en modo simulación inteligente.");
}

// Global Middlewares
app.use(express.json({ limit: "15mb" }));
app.use(express.urlencoded({ extended: true, limit: "15mb" }));

// In-Memory Data Store (Persisted during active server lifespan, falls back to local storage sync on frontend)
const inMemoryStore = {
  consultationHistory: [] as any[],
  medicationReminders: [
    { id: "r1", name: "Amoxicilina 500mg", dosage: "1 cápsula cada 8 horas", frequency: "Cada 8 horas", time: "08:00 / 16:00 / 00:00", active: true, notes: "Tomar después de comer" },
    { id: "r2", name: "Ibuprofeno 400mg", dosage: "1 comprimido si hay dolor", frequency: "Sintomático", time: "Bajo demanda", active: true, notes: "No exceder 3 al día" }
  ],
  wearableStats: {
    bloodPressureHistory: [
      { date: "2026-05-21", systolic: 120, diastolic: 80, pr: 72 },
      { date: "2026-05-22", systolic: 122, diastolic: 81, pr: 75 },
      { date: "2026-05-23", systolic: 118, diastolic: 79, pr: 68 },
      { date: "2026-05-24", systolic: 121, diastolic: 80, pr: 70 },
      { date: "2026-05-25", systolic: 124, diastolic: 82, pr: 74 },
      { date: "2026-05-26", systolic: 119, diastolic: 78, pr: 71 },
      { date: "2026-05-27", systolic: 120, diastolic: 80, pr: 72 }
    ],
    heartRateHistory: [
      { time: "08:00", hr: 68, activeEnergy: 45 },
      { time: "10:00", hr: 72, activeEnergy: 90 },
      { time: "12:00", hr: 110, activeEnergy: 340 }, // ejercicio
      { time: "14:00", hr: 78, activeEnergy: 80 },
      { time: "16:00", hr: 70, activeEnergy: 60 },
      { time: "18:00", hr: 85, activeEnergy: 150 },
      { time: "20:00", hr: 74, activeEnergy: 95 },
      { time: "22:00", hr: 64, activeEnergy: 30 }
    ],
    pedometerSum: 8420,
    caloriesBurned: 480,
    sleepHours: 7.5
  },
  clinicalResults: [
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
        { name: "Colesterol Total", value: "185 mg/dL", status: "NORMAL" }
      ]
    }
  ],
  moodLogs: [
    { date: "2026-05-24", mood: "Optimista", level: 8, notes: "Buen día de caminata" },
    { date: "2026-05-25", mood: "Cansado", level: 5, notes: "Mucho trabajo acumulado" },
    { date: "2026-05-26", mood: "Bien", level: 7, notes: "Charlé con una amiga" },
    { date: "2026-05-27", mood: "Tranquilo", level: 8, notes: "Tomando una infusión relajante" }
  ]
};

function nowSeconds(): number {
  return Math.floor(Date.now() / 1000);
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

async function getBackendToken(forceRefresh = false): Promise<string> {
  if (!backendBaseUrl) {
    throw new Error("BACKEND_BASE_URL no configurado");
  }

  const now = Date.now();
  if (!forceRefresh && backendTokenCache && now < backendTokenCache.expiresAtMs - 60_000) {
    return backendTokenCache.accessToken;
  }

  const response = await fetch(`${backendBaseUrl}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject: backendDeviceId }),
    signal: AbortSignal.timeout(20_000),
  });

  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(`Auth backend HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }

  const accessToken = typeof payload?.access_token === "string" ? payload.access_token.trim() : "";
  if (!accessToken) {
    throw new Error("Auth backend sin access_token");
  }

  const expiresInSeconds = Number(payload?.expires_in || 900);
  backendTokenCache = {
    accessToken,
    expiresAtMs: now + Math.max(60, expiresInSeconds) * 1000,
  };
  return accessToken;
}

async function postBackendJson(pathname: string, body: object, retryWithFreshToken = true): Promise<any> {
  const token = await getBackendToken(!retryWithFreshToken ? true : false);
  const response = await fetch(`${backendBaseUrl}${pathname}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`,
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(120_000),
  });

  if (response.status === 401 && retryWithFreshToken) {
    backendTokenCache = null;
    return postBackendJson(pathname, body, false);
  }

  const payload = await parseJsonResponse(response);
  if (!response.ok) {
    throw new Error(`Backend HTTP ${response.status}: ${extractBackendError(payload, response.statusText)}`);
  }

  return payload;
}

function pushHistoryItem(type: "Fármaco/Prospecto" | "Consulta Médica" | "Soporte Psicoemocional", query: string, response: string, hasImage = false, id?: string) {
  const historyItem = {
    id: id || "h-" + Date.now(),
    date: new Date().toLocaleString(),
    type,
    query,
    response,
    hasImage,
  };
  inMemoryStore.consultationHistory.unshift(historyItem);
  return historyItem;
}

// -------------------------------------------------------------
// API Endpoints
// -------------------------------------------------------------

// Check API configuration and environment status
app.get("/api/config-status", (req, res) => {
  res.json({
    hasGeminiKey: !!backendBaseUrl || !!geminiApiKey,
    backendMode: !!backendBaseUrl,
    appName: "Consulta Médica y Soporte Emocional",
    timestamp: new Date().toISOString()
  });
});

// Endpoint: AI Drug Leaflet Analysis (Vision / Text)
// Se ingresa una imagen base64 opcional y consulta en texto/voz
app.post("/api/gemini/leaflet", async (req, res) => {
  const { imageBase64, mimeType, prompt, voiceRequest } = req.body;

  if (!prompt && !imageBase64) {
    return res.status(400).json({ error: "Faltan datos de consulta (imagen o pregunta)" });
  }

  const defaultPrompt = "¿Para qué sirve este fármaco, cómo se toma y cuáles son sus contraindicaciones clave?";
  const finalPrompt = prompt ? prompt : defaultPrompt;

  if (backendBaseUrl) {
    try {
      let consultResult: BackendConsultResult;
      if (imageBase64) {
        consultResult = await postBackendJson("/consult/image", {
          device_id: backendDeviceId,
          timestamp: nowSeconds(),
          language: backendLanguage,
          query_type: "medication",
          format: detectImageFormat(mimeType),
          image_base64: normalizeImageBase64(imageBase64),
          question: finalPrompt,
        });
      } else {
        consultResult = await postBackendJson("/consult/text", {
          device_id: backendDeviceId,
          timestamp: nowSeconds(),
          language: backendLanguage,
          query_type: "medication",
          text: finalPrompt,
        });
      }

      const resultText = consultResult.response_text || "No se pudo extraer respuesta clínica del backend.";
      const historyItem = pushHistoryItem("Fármaco/Prospecto", finalPrompt, resultText, !!imageBase64, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error: any) {
      console.error("Error al procesar consulta farmacológica vía backend:", error);
      return res.status(502).json({ error: error.message || "Fallo al consultar el backend clínico" });
    }
  }

  const systemPrompt = `Actúa como un Farmacéutico Clínico y Especialista Médico experto, empático y compasivo.
Analiza la imagen o el texto proporcionado por el usuario. Las imágenes pueden ser:
a) Medicamentos, prospectos, marcas farmacéuticas, cajas de fármacos o recetas.
b) Manifestaciones o imágenes de enfermedades, lesiones, síntomas en la piel (sarpullidos, quemaduras) o afecciones médicas visibles.

INSTRUCCIÓN CRÍTICA DE CLASIFICACIÓN Y EVALUACIÓN DE LA IMAGEN:
- Antes de responder, debes evaluar rigurosamente de qué objeto se trata en la imagen.
- Si detectas que la imagen presenta un elemento no médico u objeto ordinario que NO es un fármaco, ni una caja de medicamento, ni un prospecto, ni una lesión, herida, síntoma cutáneo o manifestación de una enfermedad (por ejemplo, una bota, un zapato, una planta, un coche, un plato de comida, una mascota, un paisaje, herrajes, etc.):
  1. No debes intentar inventar ni conjeturar acerca de principios activos, fórmulas o suponer que el objeto cumple un rol terapéutico.
  2. No debes proporcionar pautas de administración, posología, contraindicaciones ni cuestiones farmacológicas o médicas sobre dicho objeto ordinario o no sanitario (por ejemplo, "bota").
  3. Tu respuesta debe ser altamente sencilla, comprensible y con un lenguaje llano, cotidiano y con tecnicismo nulo o mínimo desde el punto de vista sanitario (informando de manera clara que la imagen no corresponde a aspectos médicos y que solo se pueden analizar fármacos o condiciones físicas humanas).
  4. Redacta la respuesta bajo este esquema simple:
     - **Clasificación del Objeto**: Explica qué se detectó en la imagen (por ejemplo, una bota, un zapato).
     - **Información e Incompatibilidad**: Indica con total claridad y de forma cordial pero no técnica que no se puede contestar sobre cuestiones farmacológicas, de dosificación, posología, indicaciones clínicas o diagnósticos para este tipo de objeto cotidiano que carece de naturaleza médica o sanitaria.
     - **Requisitos de Sistema**: Solicita amablemente al usuario que suba o capture una imagen adecuada (un prospecto, una caja de medicamento, pastillas o una foto clara de áreas corporales con sospecha de lesión/síntoma).

- Si por el contrario, la imagen SÍ corresponde a un fármaco o una condición/enfermedad/lesión médica (o si es una consulta de texto médica válida):
  - Proporciona una respuesta detallada e instructiva en ESPAÑOL organizada bajo las siguientes secciones de formato Markdown:
    1. **Identificación**: Nombre del fármaco (principio activo/marca comercial) o tipo de lesión/manifestación de la enfermedad identificada de forma preliminar.
    2. **Indicaciones**: Para qué sirve o qué representa la manifestación de manera comprensible y descriptiva.
    3. **Pauta de Administración / Recomendación General**: Cómo se consume comúnmente en caso de ser un fármaco; o pautas generales de higiene/cuidado preventivo básico en caso de lesiones físicas (por ejemplo, lavar con agua templada y jabón neutro, evitar rascado).
    4. **Efectos Secundarios y Advertencias**: Factores clave de seguridad, efectos colaterales o contraindicaciones del fármaco/tratamiento físico.
    5. **Aviso de Emergencia y Advertencia Legal**: Advertencia explícita en negritas de que esta evaluación visual no reemplaza el criterio médico directo presencial ni constituye una receta clínica. Recomendar visitar a un médico humano calificado.

Mantén en todo momento una comunicación precisa, profesional, ética y orientada a resguardar la salud del paciente.`;

  if (!ai) {
    // API Key Simulation Mode
    console.log("Utilizando simulador para API de Fármacos.");
    const lowerPrompt = finalPrompt.toLowerCase();
    let simulatedResponse = "";

    if (lowerPrompt.includes("bota") || lowerPrompt.includes("zapato") || lowerPrompt.includes("boot") || lowerPrompt.includes("shoe") || lowerPrompt.includes("mesa") || lowerPrompt.includes("silla") || lowerPrompt.includes("perro")) {
      simulatedResponse = `### Objeto No Médico Detectado

Se ha realizado un análisis visual preliminar sobre la imagen aportada y se ha identificado un objeto de tipo ordinario y no clínico: **Calzado / Bota o elemento cotidiano**.

**Clasificación del Objeto**:
*   Este elemento corresponde a un artículo ordinario, no a un fármaco ni a una condición patológica o lesión humana.

**Incompatibilidad y Limitación**:
*   Este artículo no interactúa con sistemas de salud biológica. No se puede contestar sobre dosificación, posología, composición química activa ni propiedades de tratamiento médico.

**Requisitos del Sistema**:
*   Como este objeto carece de naturaleza médico-sanitaria, por favor sube o toma una fotografía que muestre un fármaco, prospecto legible, receta oficial o herida/síntoma en la piel.`;
    } else {
      simulatedResponse = `### [MODO SIMULACIÓN - CONFIGURA TU GEMINI_API_KEY]

**1. Identificación y Uso Principal**:
*   Fármaco detectado (Simulado): **Paracetamol / Ibuprofeno (Analgésico/Antiinflamatorio)**.
*   Indicado para el alivio del dolor de intensidad leve a moderada, así como para la reducción de estados febriles.

**2. Para qué sirve**:
*   Sirve para mitigar dolores de cabeza, musculares, articulares, de espalda, y síntomas asociados con resfriados o gripe común.

**3. Cómo tomarlo (Pauta General)**:
*   **Adultos**: 1 comprimido cada 6 u 8 horas, preferiblemente con alimentos para reducir el impacto gástrico. No exceder los límites recomendados.
*   Acompañar con un vaso generoso de agua.

**4. Precauciones Importantes**:
*   Evitar en personas con antecedentes de úlcera péptica activa o insuficiencia hepática grave.
*   No combinar con alcohol ni con otros analgésicos idénticos para mitigar riesgos de toxicidad.

**Nota**: El dispositivo auditivo de voz procesó tu solicitud correctamente en modo de prueba. Por favor, asegúrate de activar tu clave secreta de Gemini para análisis reales por imagen en tiempo real.`;
    }

    // Save to history
    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Fármaco/Prospecto",
      query: finalPrompt,
      response: simulatedResponse,
      hasImage: !!imageBase64
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    return res.json({ result: simulatedResponse, historyItem });
  }

  try {
    let contents: any;

    if (imageBase64 && mimeType) {
      const cleanBase64 = imageBase64.replace(/^data:image\/\w+;base64,/, "");
      const imagePart = {
        inlineData: {
          mimeType: mimeType,
          data: cleanBase64,
        },
      };
      const textPart = { text: finalPrompt };
      contents = { parts: [imagePart, textPart] };
    } else {
      contents = finalPrompt;
    }

    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents: contents,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.3,
      }
    });

    const aiText = response.text || "No se pudo extraer respuesta del modelo.";

    // Save to history
    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Fármaco/Prospecto",
      query: finalPrompt,
      response: aiText,
      hasImage: !!imageBase64
    };
    inMemoryStore.consultationHistory.unshift(historyItem);

    res.json({ result: aiText, historyItem });
  } catch (error: any) {
    console.error("Error al procesar consulta con Gemini:", error);
    res.status(500).json({ error: "Error de procesamiento clínico con Gemini API: " + error.message });
  }
});

// Endpoint: AI General Medical Chatbot Response
app.post("/api/gemini/medical-chat", async (req, res) => {
  const { message, chatHistory } = req.body;

  if (!message) {
    return res.status(400).json({ error: "Mensaje vacío" });
  }

  if (backendBaseUrl) {
    try {
      const recentContext = Array.isArray(chatHistory)
        ? chatHistory.slice(-4).map((m: any) => `${m.sender === "user" ? "Paciente" : "Asistente"}: ${m.text}`).join("\n")
        : "";
      const consultResult: BackendConsultResult = await postBackendJson("/consult/text", {
        device_id: backendDeviceId,
        timestamp: nowSeconds(),
        language: backendLanguage,
        query_type: "symptoms",
        text: message,
        context_hint: recentContext || undefined,
      });

      const resultText = consultResult.response_text || "No obtuve respuesta del backend médico.";
      const historyItem = pushHistoryItem("Consulta Médica", message, resultText, false, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error: any) {
      console.error("Error en chat médico vía backend:", error);
      return res.status(502).json({ error: error.message || "Fallo en el backend médico" });
    }
  }

  const systemPrompt = `Eres el 'Dr. MediChat', un asistente médico virtual inteligente. Tu rol es resolver dudas sobre enfermedades, síntomas, prevención y estilos de vida saludables en un tono empático, riguroso y didáctico en ESPAÑOL.
PAUTAS CRÍTICAS:
- Analiza minuciosamente los síntomas descritos y ofrece posibles explicaciones sin sugerir un diagnóstico definitivo.
- Organiza tu respuesta en secciones legibles con títulos claros en Markdown.
- Aconseja de forma visible acudir siempre a un profesional médico calificado si hay síntomas de alarma.
- Si el usuario reporta dolor de pecho súbito, dificultad grave para respirar o pérdida de consciencia, instruye de inmediato y en letras negritas llamar al número de emergencias local (ej: 112 en Europa, 911 en América).`;

  if (!ai) {
    // Simulation
    let simulatedResponse = `### [MODO SIMULACIÓN - CLAVE GEMINI NO CONFIGURADA]

Agradezco tu consulta sobre sus síntomas. Basado en lo que describe:

1.  **Posibles causas comunes**:
    *   Podría tratarse de una sobrecarga estacional, fatiga física, o un cuadro viral benigno (como resfriado común), dependiendo de si acompaña fiebre o congestión.
2.  **Medidas de Cuidado General**:
    *   Mantén reposo reparador.
    *   Incrementa la ingesta de líquidos (agua, caldos e infusiones).
    *   Evita la automedicación de antibióticos por cuenta propia.
3.  **Cuándo Consultar en Persona**:
    *   Si la fiebre supera los 38.5 ºC por más de 72 horas.
    *   Si desarrolla dolor punzante prolongado.

*Recuerde que este es un canal simulado de prueba hasta que configure su clave de API.*`;

    if (message.toLowerCase().includes("pecho") || message.toLowerCase().includes("respirar") || message.toLowerCase().includes("infarto")) {
      simulatedResponse = `🚨 **AVISO DE EMERGENCIA DETECTADO (SIMULACIÓN)** 🚨

Usted describe síntomas que podrían asociarse a un compromiso cardiorrespiratorio severo. **Por favor, llame de inmediato al número de emergencias local (911 o 112)** o diríjase al hospital más cercano sin demora. No intente conducir por sí mismo.`;
    }

    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Consulta Médica",
      query: message,
      response: simulatedResponse
    };
    inMemoryStore.consultationHistory.unshift(historyItem);

    return res.json({ result: simulatedResponse, historyItem });
  }

  try {
    // Formulate a clean array of inputs or contextualized prompt to retain history
    let promptWithContext = "";
    if (chatHistory && Array.isArray(chatHistory)) {
      const recentContext = chatHistory.slice(-4).map((m: any) => `${m.sender === "user" ? "Paciente" : "Asistente"}: ${m.text}`).join("\n");
      promptWithContext = `${recentContext}\nPaciente: ${message}\nAsistente:`;
    } else {
      promptWithContext = message;
    }

    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents: promptWithContext,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.5,
      }
    });

    const aiText = response.text || "No obtuve respuesta del asistente médico.";

    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Consulta Médica",
      query: message,
      response: aiText
    };
    inMemoryStore.consultationHistory.unshift(historyItem);

    res.json({ result: aiText, historyItem });
  } catch (error: any) {
    console.error("Error en chat médico:", error);
    res.status(500).json({ error: "Fallo en el servicio médico de IA: " + error.message });
  }
});

// Endpoint: AI Psychology Chatbot (Soporte Emocional y Seguimiento del Estado de Ánimo)
app.post("/api/gemini/psychology-chat", async (req, res) => {
  const { message, moodValue, chatHistory } = req.body;

  if (!message) {
    return res.status(400).json({ error: "Mensaje de terapia vacío" });
  }

  if (backendBaseUrl) {
    try {
      const recentContext = Array.isArray(chatHistory)
        ? chatHistory.slice(-4).map((m: any) => `${m.sender === "user" ? "Consultante" : "Terapeuta"}: ${m.text}`).join("\n")
        : "";
      const contextHint = [
        `Estado de ánimo actual: ${moodValue || "Normal"}`,
        recentContext,
      ].filter(Boolean).join("\n");

      const consultResult: BackendConsultResult = await postBackendJson("/consult/text", {
        device_id: backendDeviceId,
        timestamp: nowSeconds(),
        language: backendLanguage,
        query_type: "mental_health",
        text: message,
        context_hint: contextHint,
      });

      const resultText = consultResult.response_text || "No se ha podido procesar el soporte emocional desde backend.";
      const historyItem = pushHistoryItem("Soporte Psicoemocional", message, resultText, false, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error: any) {
      console.error("Error en chat psicológico vía backend:", error);
      return res.status(502).json({ error: error.message || "Fallo en el backend psicológico" });
    }
  }

  const systemPrompt = `Actúa como 'Dra. Sofía', una psicoterapeuta integrativa especializada en soporte emocional preventivo.
Tus respuestas en ESPAÑOL deben ser cálidas, no prejuiciosas, validando constantemente las emociones expresadas.
PAUTAS:
- Proporciona contención emocional y ejercicios prácticos de respiración, mindfulness, o reestructuración cognitiva si se nota estrés o ansiedad.
- Si se indica un estado de ánimo bajo (Valor: ${moodValue || "No especificado"}), adecua tu tono y brinda un espacio seguro de desahogo.
- ADVERTENCIA CRÍTICA: Tú eres un bot de soporte psicológico, no reemplazas una terapia clínica o un psiquiatra de guardia. Si detectas ideación destructiva o autolesiva, de manera obligatoria y compasiva, remite al usuario a las líneas oficiales de prevención del suicidio de su país (ej. Teléfono de la Esperanza o el 024 en España, o 988 en USA).`;

  if (!ai) {
    // Simulation
    const simulatedResponse = `Hola, soy Sofía. Valoro mucho que compartas esto conmigo hoy. Noto que te sientes con un nivel de energía/ánimo calificado como **${moodValue ? moodValue + '/10' : 'moderado'}**.

Quiero recordarte que las emociones van y vienen como las olas del mar, y experimentar incomodidad o tristeza es parte del camino humano. Te sugiero un pequeño ejercicio de apoyo:

**Técnica de Respiración 4-7-8**:
1. Inspira aire por la nariz durante **4 segundos**.
2. Retén el aire en tus pulmones por **7 segundos**.
3. Expira lentamente por la boca emitiendo un leve suspiro por **8 segundos**.

Repítelo un par de veces y cuéntame, ¿qué pensamientos están pesando más en tu mente en este momento? Aquí estoy para escucharte de manera confidencial.`;

    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Soporte Psicoemocional",
      query: message,
      response: simulatedResponse
    };
    inMemoryStore.consultationHistory.unshift(historyItem);

    return res.json({ result: simulatedResponse, historyItem });
  }

  try {
    let promptWithContext = "";
    if (chatHistory && Array.isArray(chatHistory)) {
      const recentContext = chatHistory.slice(-4).map((m: any) => `${m.sender === "user" ? "Consultante" : "Terapeuta"}: ${m.text}`).join("\n");
      promptWithContext = `[Contexto estado de ánimo actual: ${moodValue || "Normal"}]\n${recentContext}\nConsultante: ${message}\nTerapeuta:`;
    } else {
      promptWithContext = `[Contexto estado de ánimo actual: ${moodValue || "Normal"}]\nConsultante: ${message}`;
    }

    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents: promptWithContext,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.6,
      }
    });

    const aiText = response.text || "No se ha podido procesar el soporte emocional.";

    const historyItem = {
      id: "h-" + Date.now(),
      date: new Date().toLocaleString(),
      type: "Soporte Psicoemocional",
      query: message,
      response: aiText
    };
    inMemoryStore.consultationHistory.unshift(historyItem);

    res.json({ result: aiText, historyItem });
  } catch (error: any) {
    console.error("Error en chat psicológico:", error);
    res.status(500).json({ error: "Fallo en el servicio psicológico de IA: " + error.message });
  }
});

// Endpoint: Trigger Clinical Updates Automatically
// "la app solicita resultados clínicos automáticamente para actualizar su historial médico y ajustar las recomendaciones personalizadas"
app.post("/api/clinical-results/auto-fetch", async (req, res) => {
  const lastResultId = "clin-" + Date.now();
  const simulatedClinics = [
    {
      id: lastResultId,
      date: new Date().toISOString().split('T')[0],
      type: "Panel Metabólico y Renal Completo",
      laboratory: "Sistemas Integrados Bio-Lab S.A.",
      status: "Sincronizado e Integrado",
      recommendations: "Adecuar dosis de electrolitos. Incrementar actividad cardiovascular en un 15% (caminar 30 min diarios). Buen nivel de filtrado glomerular.",
      parameters: [
        { name: "Creatinina Sérica", value: "0.88 mg/dL", status: "NORMAL" },
        { name: "Potasio sérico", value: "4.1 mEq/L", status: "NORMAL" },
        { name: "Ácido Úrico", value: "5.4 mg/dL", status: "NORMAL" },
        { name: "Presión Sistólica Wearable (Media)", value: "118 mmHg", status: "NORMAL" },
        { name: "Saturación O2 Oxímetro", value: "98%", status: "NORMAL" }
      ]
    }
  ];

  // Save to list
  inMemoryStore.clinicalResults.unshift(simulatedClinics[0]);

  // Optionally query Gemini to provide adjusted suggestions based on this newly synced report + current reminders
  let customAdjustmentSuggestion = "Se han actualizado sus resultados clínicos automáticamente de forma exitosa. Se calculó que su estado renal y metabólico están estables en un 98%. Se mantiene su dosificación de fármacos activa.";

  if (ai) {
    try {
      const summaryReport = JSON.stringify(simulatedClinics[0]);
      const response = await ai.models.generateContent({
        model: "gemini-3.5-flash",
        contents: `El sistema ha descargado automáticamente un informe clínico: ${summaryReport}. Los recordatorios de medicación del paciente son: ${JSON.stringify(inMemoryStore.medicationReminders)}. Redacta una recomendación de 2-3 frases muy directa indicando qué se ajustó basados en esta descarga automatizada.`,
        config: {
          systemInstruction: "Eres un analista de soporte médico robótico inteligente. Adapta las recomendaciones de forma breve y clara en ESPAÑOL.",
          temperature: 0.4
        }
      });
      if (response.text) {
        customAdjustmentSuggestion = response.text.trim();
      }
    } catch {
      // Ignorar e ir con el default
    }
  }

  res.json({
    success: true,
    newReport: simulatedClinics[0],
    adjustmentMessage: customAdjustmentSuggestion
  });
});

// Endpoint: Track Mood Stats
app.post("/api/mood/log", (req, res) => {
  const { mood, level, notes } = req.body;
  if (!mood || !level) {
    return res.status(400).json({ error: "Falta estado o nivel" });
  }
  const newLog = {
    date: new Date().toISOString().split('T')[0],
    mood,
    level: Number(level),
    notes: notes || ""
  };
  inMemoryStore.moodLogs.unshift(newLog);
  res.json({ success: true, log: newLog, history: inMemoryStore.moodLogs });
});

// Endpoint: Track blood pressure manually (Dispositivos conectados de presión arterial)
app.post("/api/wearable/bp", (req, res) => {
  const { systolic, diastolic, pr } = req.body;
  if (!systolic || !diastolic) {
    return res.status(400).json({ error: "Faltan valores de presión" });
  }

  const newBp = {
    date: new Date().toISOString().split('T')[0],
    systolic: Number(systolic),
    diastolic: Number(diastolic),
    pr: Number(pr || 72)
  };

  inMemoryStore.wearableStats.bloodPressureHistory.push(newBp);
  if (inMemoryStore.wearableStats.bloodPressureHistory.length > 10) {
    inMemoryStore.wearableStats.bloodPressureHistory.shift();
  }

  res.json({ success: true, history: inMemoryStore.wearableStats.bloodPressureHistory });
});

// Endpoint: Fetch complete user data state for initial UI loads
app.get("/api/dashboard-data", (req, res) => {
  res.json({
    history: inMemoryStore.consultationHistory,
    reminders: inMemoryStore.medicationReminders,
    wearable: inMemoryStore.wearableStats,
    clinical: inMemoryStore.clinicalResults,
    moodLogs: inMemoryStore.moodLogs
  });
});

// Endpoint: Manage Reminders
app.post("/api/reminders", (req, res) => {
  const { name, dosage, frequency, time, notes } = req.body;
  if (!name) return res.status(400).json({ error: "Falta nombre del recordatorio" });

  const newReminder = {
    id: "r-" + Date.now(),
    name,
    dosage: dosage || "1 toma",
    frequency: frequency || "Diario",
    time: time || "08:00",
    active: true,
    notes: notes || ""
  };

  inMemoryStore.medicationReminders.push(newReminder);
  res.json({ success: true, reminders: inMemoryStore.medicationReminders });
});

app.delete("/api/reminders/:id", (req, res) => {
  const { id } = req.params;
  inMemoryStore.medicationReminders = inMemoryStore.medicationReminders.filter(r => r.id !== id);
  res.json({ success: true, reminders: inMemoryStore.medicationReminders });
});

app.post("/api/history/clear", (req, res) => {
  inMemoryStore.consultationHistory = [];
  res.json({ success: true, history: [] });
});

// -------------------------------------------------------------
// Vite and Statics Integration Middleware
// -------------------------------------------------------------

async function serveApp() {
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
    console.log("Servidor: Ejecutándose en modo DESARROLLO con middleware de Vite.");
  } else {
    const distPath = path.join(process.cwd(), "dist");
    app.use(express.static(distPath));
    app.get("*", (req, res) => {
      res.sendFile(path.join(distPath, "index.html"));
    });
    console.log("Servidor: Ejecutándose en modo PRODUCCIÓN sirviendo estáticos.");
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Servidor de consulta médica escuchando activamente en http://localhost:${PORT}`);
  });
}

serveApp().catch((err) => {
  console.error("Fallo crítico al iniciar el servidor Express", err);
});
