var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// server.ts
var import_express = __toESM(require("express"), 1);
var import_path = __toESM(require("path"), 1);
var import_vite = require("vite");
var import_dotenv = __toESM(require("dotenv"), 1);
var import_genai = require("@google/genai");
import_dotenv.default.config();
var app = (0, import_express.default)();
var PORT = 3e3;
var backendBaseUrl = (process.env.BACKEND_BASE_URL || "").trim().replace(/\/+$/, "");
var backendDeviceId = (process.env.BACKEND_DEVICE_ID || "android-app-client").trim();
var backendLanguage = (process.env.BACKEND_LANGUAGE || "es").trim() || "es";
var backendTokenCache = null;
var geminiApiKey = process.env.GEMINI_API_KEY || "";
var ai = null;
if (geminiApiKey) {
  try {
    ai = new import_genai.GoogleGenAI({
      apiKey: geminiApiKey,
      httpOptions: {
        headers: {
          "User-Agent": "aistudio-build"
        }
      }
    });
    console.log("Servidor: Cliente de GoogleGenAI iniciado correctamente.");
  } catch (error) {
    console.error("Servidor: Error al inicializar GoogleGenAI:", error);
  }
} else {
  console.log("Servidor: GEMINI_API_KEY no encontrada. El servidor operar\xE1 en modo simulaci\xF3n inteligente.");
}
app.use(import_express.default.json({ limit: "15mb" }));
app.use(import_express.default.urlencoded({ extended: true, limit: "15mb" }));
var inMemoryStore = {
  consultationHistory: [],
  medicationReminders: [
    { id: "r1", name: "Amoxicilina 500mg", dosage: "1 c\xE1psula cada 8 horas", frequency: "Cada 8 horas", time: "08:00 / 16:00 / 00:00", active: true, notes: "Tomar despu\xE9s de comer" },
    { id: "r2", name: "Ibuprofeno 400mg", dosage: "1 comprimido si hay dolor", frequency: "Sintom\xE1tico", time: "Bajo demanda", active: true, notes: "No exceder 3 al d\xEDa" }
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
      { time: "12:00", hr: 110, activeEnergy: 340 },
      // ejercicio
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
      type: "Hemograma & Bioqu\xEDmica",
      laboratory: "Laboratorios Central-Salud",
      status: "Completado",
      recommendations: "Todo dentro del rango normal. Mantener hidrataci\xF3n adecuada.",
      parameters: [
        { name: "Gl\xF3bulos Rojos", value: "4.8 M/\xB5L", status: "NORMAL" },
        { name: "Hemoglobina", value: "14.2 g/dL", status: "NORMAL" },
        { name: "Glucosa en ayunas", value: "92 mg/dL", status: "NORMAL" },
        { name: "Colesterol Total", value: "185 mg/dL", status: "NORMAL" }
      ]
    }
  ],
  moodLogs: [
    { date: "2026-05-24", mood: "Optimista", level: 8, notes: "Buen d\xEDa de caminata" },
    { date: "2026-05-25", mood: "Cansado", level: 5, notes: "Mucho trabajo acumulado" },
    { date: "2026-05-26", mood: "Bien", level: 7, notes: "Charl\xE9 con una amiga" },
    { date: "2026-05-27", mood: "Tranquilo", level: 8, notes: "Tomando una infusi\xF3n relajante" }
  ]
};
function nowSeconds() {
  return Math.floor(Date.now() / 1e3);
}
function normalizeImageBase64(imageBase64) {
  return imageBase64.replace(/^data:image\/\w+;base64,/, "");
}
function detectImageFormat(mimeType) {
  return (mimeType || "").toLowerCase().includes("png") ? "png" : "jpeg";
}
function extractBackendError(payload, fallback) {
  if (typeof payload?.detail === "string" && payload.detail.trim()) {
    return payload.detail.trim();
  }
  if (Array.isArray(payload?.detail)) {
    const messages = payload.detail.map((item) => typeof item?.msg === "string" ? item.msg.trim() : "").filter(Boolean);
    if (messages.length > 0) {
      return messages.join(" | ");
    }
  }
  if (typeof payload?.error === "string" && payload.error.trim()) {
    return payload.error.trim();
  }
  return fallback;
}
async function parseJsonResponse(response) {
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
async function getBackendToken(forceRefresh = false) {
  if (!backendBaseUrl) {
    throw new Error("BACKEND_BASE_URL no configurado");
  }
  const now = Date.now();
  if (!forceRefresh && backendTokenCache && now < backendTokenCache.expiresAtMs - 6e4) {
    return backendTokenCache.accessToken;
  }
  const response = await fetch(`${backendBaseUrl}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ subject: backendDeviceId }),
    signal: AbortSignal.timeout(2e4)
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
    expiresAtMs: now + Math.max(60, expiresInSeconds) * 1e3
  };
  return accessToken;
}
async function postBackendJson(pathname, body, retryWithFreshToken = true) {
  const token = await getBackendToken(!retryWithFreshToken ? true : false);
  const response = await fetch(`${backendBaseUrl}${pathname}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(12e4)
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
function pushHistoryItem(type, query, response, hasImage = false, id) {
  const historyItem = {
    id: id || "h-" + Date.now(),
    date: (/* @__PURE__ */ new Date()).toLocaleString(),
    type,
    query,
    response,
    hasImage
  };
  inMemoryStore.consultationHistory.unshift(historyItem);
  return historyItem;
}
app.get("/api/config-status", (req, res) => {
  res.json({
    hasGeminiKey: !!backendBaseUrl || !!geminiApiKey,
    backendMode: !!backendBaseUrl,
    appName: "Consulta M\xE9dica y Soporte Emocional",
    timestamp: (/* @__PURE__ */ new Date()).toISOString()
  });
});
app.post("/api/gemini/leaflet", async (req, res) => {
  const { imageBase64, mimeType, prompt, voiceRequest } = req.body;
  if (!prompt && !imageBase64) {
    return res.status(400).json({ error: "Faltan datos de consulta (imagen o pregunta)" });
  }
  const defaultPrompt = "\xBFPara qu\xE9 sirve este f\xE1rmaco, c\xF3mo se toma y cu\xE1les son sus contraindicaciones clave?";
  const finalPrompt = prompt ? prompt : defaultPrompt;
  if (backendBaseUrl) {
    try {
      let consultResult;
      if (imageBase64) {
        consultResult = await postBackendJson("/consult/image", {
          device_id: backendDeviceId,
          timestamp: nowSeconds(),
          language: backendLanguage,
          query_type: "medication",
          format: detectImageFormat(mimeType),
          image_base64: normalizeImageBase64(imageBase64),
          question: finalPrompt
        });
      } else {
        consultResult = await postBackendJson("/consult/text", {
          device_id: backendDeviceId,
          timestamp: nowSeconds(),
          language: backendLanguage,
          query_type: "medication",
          text: finalPrompt
        });
      }
      const resultText = consultResult.response_text || "No se pudo extraer respuesta cl\xEDnica del backend.";
      const historyItem = pushHistoryItem("F\xE1rmaco/Prospecto", finalPrompt, resultText, !!imageBase64, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error) {
      console.error("Error al procesar consulta farmacol\xF3gica v\xEDa backend:", error);
      return res.status(502).json({ error: error.message || "Fallo al consultar el backend cl\xEDnico" });
    }
  }
  const systemPrompt = `Act\xFAa como un Farmac\xE9utico Cl\xEDnico y Especialista M\xE9dico experto, emp\xE1tico y compasivo.
Analiza la imagen o el texto proporcionado por el usuario. Las im\xE1genes pueden ser:
a) Medicamentos, prospectos, marcas farmac\xE9uticas, cajas de f\xE1rmacos o recetas.
b) Manifestaciones o im\xE1genes de enfermedades, lesiones, s\xEDntomas en la piel (sarpullidos, quemaduras) o afecciones m\xE9dicas visibles.

INSTRUCCI\xD3N CR\xCDTICA DE CLASIFICACI\xD3N Y EVALUACI\xD3N DE LA IMAGEN:
- Antes de responder, debes evaluar rigurosamente de qu\xE9 objeto se trata en la imagen.
- Si detectas que la imagen presenta un elemento no m\xE9dico u objeto ordinario que NO es un f\xE1rmaco, ni una caja de medicamento, ni un prospecto, ni una lesi\xF3n, herida, s\xEDntoma cut\xE1neo o manifestaci\xF3n de una enfermedad (por ejemplo, una bota, un zapato, una planta, un coche, un plato de comida, una mascota, un paisaje, herrajes, etc.):
  1. No debes intentar inventar ni conjeturar acerca de principios activos, f\xF3rmulas o suponer que el objeto cumple un rol terap\xE9utico.
  2. No debes proporcionar pautas de administraci\xF3n, posolog\xEDa, contraindicaciones ni cuestiones farmacol\xF3gicas o m\xE9dicas sobre dicho objeto ordinario o no sanitario (por ejemplo, "bota").
  3. Tu respuesta debe ser altamente sencilla, comprensible y con un lenguaje llano, cotidiano y con tecnicismo nulo o m\xEDnimo desde el punto de vista sanitario (informando de manera clara que la imagen no corresponde a aspectos m\xE9dicos y que solo se pueden analizar f\xE1rmacos o condiciones f\xEDsicas humanas).
  4. Redacta la respuesta bajo este esquema simple:
     - **Clasificaci\xF3n del Objeto**: Explica qu\xE9 se detect\xF3 en la imagen (por ejemplo, una bota, un zapato).
     - **Informaci\xF3n e Incompatibilidad**: Indica con total claridad y de forma cordial pero no t\xE9cnica que no se puede contestar sobre cuestiones farmacol\xF3gicas, de dosificaci\xF3n, posolog\xEDa, indicaciones cl\xEDnicas o diagn\xF3sticos para este tipo de objeto cotidiano que carece de naturaleza m\xE9dica o sanitaria.
     - **Requisitos de Sistema**: Solicita amablemente al usuario que suba o capture una imagen adecuada (un prospecto, una caja de medicamento, pastillas o una foto clara de \xE1reas corporales con sospecha de lesi\xF3n/s\xEDntoma).

- Si por el contrario, la imagen S\xCD corresponde a un f\xE1rmaco o una condici\xF3n/enfermedad/lesi\xF3n m\xE9dica (o si es una consulta de texto m\xE9dica v\xE1lida):
  - Proporciona una respuesta detallada e instructiva en ESPA\xD1OL organizada bajo las siguientes secciones de formato Markdown:
    1. **Identificaci\xF3n**: Nombre del f\xE1rmaco (principio activo/marca comercial) o tipo de lesi\xF3n/manifestaci\xF3n de la enfermedad identificada de forma preliminar.
    2. **Indicaciones**: Para qu\xE9 sirve o qu\xE9 representa la manifestaci\xF3n de manera comprensible y descriptiva.
    3. **Pauta de Administraci\xF3n / Recomendaci\xF3n General**: C\xF3mo se consume com\xFAnmente en caso de ser un f\xE1rmaco; o pautas generales de higiene/cuidado preventivo b\xE1sico en caso de lesiones f\xEDsicas (por ejemplo, lavar con agua templada y jab\xF3n neutro, evitar rascado).
    4. **Efectos Secundarios y Advertencias**: Factores clave de seguridad, efectos colaterales o contraindicaciones del f\xE1rmaco/tratamiento f\xEDsico.
    5. **Aviso de Emergencia y Advertencia Legal**: Advertencia expl\xEDcita en negritas de que esta evaluaci\xF3n visual no reemplaza el criterio m\xE9dico directo presencial ni constituye una receta cl\xEDnica. Recomendar visitar a un m\xE9dico humano calificado.

Mant\xE9n en todo momento una comunicaci\xF3n precisa, profesional, \xE9tica y orientada a resguardar la salud del paciente.`;
  if (!ai) {
    console.log("Utilizando simulador para API de F\xE1rmacos.");
    const lowerPrompt = finalPrompt.toLowerCase();
    let simulatedResponse = "";
    if (lowerPrompt.includes("bota") || lowerPrompt.includes("zapato") || lowerPrompt.includes("boot") || lowerPrompt.includes("shoe") || lowerPrompt.includes("mesa") || lowerPrompt.includes("silla") || lowerPrompt.includes("perro")) {
      simulatedResponse = `### Objeto No M\xE9dico Detectado

Se ha realizado un an\xE1lisis visual preliminar sobre la imagen aportada y se ha identificado un objeto de tipo ordinario y no cl\xEDnico: **Calzado / Bota o elemento cotidiano**.

**Clasificaci\xF3n del Objeto**:
*   Este elemento corresponde a un art\xEDculo ordinario, no a un f\xE1rmaco ni a una condici\xF3n patol\xF3gica o lesi\xF3n humana.

**Incompatibilidad y Limitaci\xF3n**:
*   Este art\xEDculo no interact\xFAa con sistemas de salud biol\xF3gica. No se puede contestar sobre dosificaci\xF3n, posolog\xEDa, composici\xF3n qu\xEDmica activa ni propiedades de tratamiento m\xE9dico.

**Requisitos del Sistema**:
*   Como este objeto carece de naturaleza m\xE9dico-sanitaria, por favor sube o toma una fotograf\xEDa que muestre un f\xE1rmaco, prospecto legible, receta oficial o herida/s\xEDntoma en la piel.`;
    } else {
      simulatedResponse = `### [MODO SIMULACI\xD3N - CONFIGURA TU GEMINI_API_KEY]

**1. Identificaci\xF3n y Uso Principal**:
*   F\xE1rmaco detectado (Simulado): **Paracetamol / Ibuprofeno (Analg\xE9sico/Antiinflamatorio)**.
*   Indicado para el alivio del dolor de intensidad leve a moderada, as\xED como para la reducci\xF3n de estados febriles.

**2. Para qu\xE9 sirve**:
*   Sirve para mitigar dolores de cabeza, musculares, articulares, de espalda, y s\xEDntomas asociados con resfriados o gripe com\xFAn.

**3. C\xF3mo tomarlo (Pauta General)**:
*   **Adultos**: 1 comprimido cada 6 u 8 horas, preferiblemente con alimentos para reducir el impacto g\xE1strico. No exceder los l\xEDmites recomendados.
*   Acompa\xF1ar con un vaso generoso de agua.

**4. Precauciones Importantes**:
*   Evitar en personas con antecedentes de \xFAlcera p\xE9ptica activa o insuficiencia hep\xE1tica grave.
*   No combinar con alcohol ni con otros analg\xE9sicos id\xE9nticos para mitigar riesgos de toxicidad.

**Nota**: El dispositivo auditivo de voz proces\xF3 tu solicitud correctamente en modo de prueba. Por favor, aseg\xFArate de activar tu clave secreta de Gemini para an\xE1lisis reales por imagen en tiempo real.`;
    }
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
      type: "F\xE1rmaco/Prospecto",
      query: finalPrompt,
      response: simulatedResponse,
      hasImage: !!imageBase64
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    return res.json({ result: simulatedResponse, historyItem });
  }
  try {
    let contents;
    if (imageBase64 && mimeType) {
      const cleanBase64 = imageBase64.replace(/^data:image\/\w+;base64,/, "");
      const imagePart = {
        inlineData: {
          mimeType,
          data: cleanBase64
        }
      };
      const textPart = { text: finalPrompt };
      contents = { parts: [imagePart, textPart] };
    } else {
      contents = finalPrompt;
    }
    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.3
      }
    });
    const aiText = response.text || "No se pudo extraer respuesta del modelo.";
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
      type: "F\xE1rmaco/Prospecto",
      query: finalPrompt,
      response: aiText,
      hasImage: !!imageBase64
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    res.json({ result: aiText, historyItem });
  } catch (error) {
    console.error("Error al procesar consulta con Gemini:", error);
    res.status(500).json({ error: "Error de procesamiento cl\xEDnico con Gemini API: " + error.message });
  }
});
app.post("/api/gemini/medical-chat", async (req, res) => {
  const { message, chatHistory } = req.body;
  if (!message) {
    return res.status(400).json({ error: "Mensaje vac\xEDo" });
  }
  if (backendBaseUrl) {
    try {
      const recentContext = Array.isArray(chatHistory) ? chatHistory.slice(-4).map((m) => `${m.sender === "user" ? "Paciente" : "Asistente"}: ${m.text}`).join("\n") : "";
      const consultResult = await postBackendJson("/consult/text", {
        device_id: backendDeviceId,
        timestamp: nowSeconds(),
        language: backendLanguage,
        query_type: "symptoms",
        text: message,
        context_hint: recentContext || void 0
      });
      const resultText = consultResult.response_text || "No obtuve respuesta del backend m\xE9dico.";
      const historyItem = pushHistoryItem("Consulta M\xE9dica", message, resultText, false, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error) {
      console.error("Error en chat m\xE9dico v\xEDa backend:", error);
      return res.status(502).json({ error: error.message || "Fallo en el backend m\xE9dico" });
    }
  }
  const systemPrompt = `Eres el 'Dr. MediChat', un asistente m\xE9dico virtual inteligente. Tu rol es resolver dudas sobre enfermedades, s\xEDntomas, prevenci\xF3n y estilos de vida saludables en un tono emp\xE1tico, riguroso y did\xE1ctico en ESPA\xD1OL.
PAUTAS CR\xCDTICAS:
- Analiza minuciosamente los s\xEDntomas descritos y ofrece posibles explicaciones sin sugerir un diagn\xF3stico definitivo.
- Organiza tu respuesta en secciones legibles con t\xEDtulos claros en Markdown.
- Aconseja de forma visible acudir siempre a un profesional m\xE9dico calificado si hay s\xEDntomas de alarma.
- Si el usuario reporta dolor de pecho s\xFAbito, dificultad grave para respirar o p\xE9rdida de consciencia, instruye de inmediato y en letras negritas llamar al n\xFAmero de emergencias local (ej: 112 en Europa, 911 en Am\xE9rica).`;
  if (!ai) {
    let simulatedResponse = `### [MODO SIMULACI\xD3N - CLAVE GEMINI NO CONFIGURADA]

Agradezco tu consulta sobre sus s\xEDntomas. Basado en lo que describe:

1.  **Posibles causas comunes**:
    *   Podr\xEDa tratarse de una sobrecarga estacional, fatiga f\xEDsica, o un cuadro viral benigno (como resfriado com\xFAn), dependiendo de si acompa\xF1a fiebre o congesti\xF3n.
2.  **Medidas de Cuidado General**:
    *   Mant\xE9n reposo reparador.
    *   Incrementa la ingesta de l\xEDquidos (agua, caldos e infusiones).
    *   Evita la automedicaci\xF3n de antibi\xF3ticos por cuenta propia.
3.  **Cu\xE1ndo Consultar en Persona**:
    *   Si la fiebre supera los 38.5 \xBAC por m\xE1s de 72 horas.
    *   Si desarrolla dolor punzante prolongado.

*Recuerde que este es un canal simulado de prueba hasta que configure su clave de API.*`;
    if (message.toLowerCase().includes("pecho") || message.toLowerCase().includes("respirar") || message.toLowerCase().includes("infarto")) {
      simulatedResponse = `\u{1F6A8} **AVISO DE EMERGENCIA DETECTADO (SIMULACI\xD3N)** \u{1F6A8}

Usted describe s\xEDntomas que podr\xEDan asociarse a un compromiso cardiorrespiratorio severo. **Por favor, llame de inmediato al n\xFAmero de emergencias local (911 o 112)** o dir\xEDjase al hospital m\xE1s cercano sin demora. No intente conducir por s\xED mismo.`;
    }
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
      type: "Consulta M\xE9dica",
      query: message,
      response: simulatedResponse
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    return res.json({ result: simulatedResponse, historyItem });
  }
  try {
    let promptWithContext = "";
    if (chatHistory && Array.isArray(chatHistory)) {
      const recentContext = chatHistory.slice(-4).map((m) => `${m.sender === "user" ? "Paciente" : "Asistente"}: ${m.text}`).join("\n");
      promptWithContext = `${recentContext}
Paciente: ${message}
Asistente:`;
    } else {
      promptWithContext = message;
    }
    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents: promptWithContext,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.5
      }
    });
    const aiText = response.text || "No obtuve respuesta del asistente m\xE9dico.";
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
      type: "Consulta M\xE9dica",
      query: message,
      response: aiText
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    res.json({ result: aiText, historyItem });
  } catch (error) {
    console.error("Error en chat m\xE9dico:", error);
    res.status(500).json({ error: "Fallo en el servicio m\xE9dico de IA: " + error.message });
  }
});
app.post("/api/gemini/psychology-chat", async (req, res) => {
  const { message, moodValue, chatHistory } = req.body;
  if (!message) {
    return res.status(400).json({ error: "Mensaje de terapia vac\xEDo" });
  }
  if (backendBaseUrl) {
    try {
      const recentContext = Array.isArray(chatHistory) ? chatHistory.slice(-4).map((m) => `${m.sender === "user" ? "Consultante" : "Terapeuta"}: ${m.text}`).join("\n") : "";
      const contextHint = [
        `Estado de \xE1nimo actual: ${moodValue || "Normal"}`,
        recentContext
      ].filter(Boolean).join("\n");
      const consultResult = await postBackendJson("/consult/text", {
        device_id: backendDeviceId,
        timestamp: nowSeconds(),
        language: backendLanguage,
        query_type: "mental_health",
        text: message,
        context_hint: contextHint
      });
      const resultText = consultResult.response_text || "No se ha podido procesar el soporte emocional desde backend.";
      const historyItem = pushHistoryItem("Soporte Psicoemocional", message, resultText, false, consultResult.consult_id);
      return res.json({ result: resultText, historyItem, consultId: consultResult.consult_id });
    } catch (error) {
      console.error("Error en chat psicol\xF3gico v\xEDa backend:", error);
      return res.status(502).json({ error: error.message || "Fallo en el backend psicol\xF3gico" });
    }
  }
  const systemPrompt = `Act\xFAa como 'Dra. Sof\xEDa', una psicoterapeuta integrativa especializada en soporte emocional preventivo.
Tus respuestas en ESPA\xD1OL deben ser c\xE1lidas, no prejuiciosas, validando constantemente las emociones expresadas.
PAUTAS:
- Proporciona contenci\xF3n emocional y ejercicios pr\xE1cticos de respiraci\xF3n, mindfulness, o reestructuraci\xF3n cognitiva si se nota estr\xE9s o ansiedad.
- Si se indica un estado de \xE1nimo bajo (Valor: ${moodValue || "No especificado"}), adecua tu tono y brinda un espacio seguro de desahogo.
- ADVERTENCIA CR\xCDTICA: T\xFA eres un bot de soporte psicol\xF3gico, no reemplazas una terapia cl\xEDnica o un psiquiatra de guardia. Si detectas ideaci\xF3n destructiva o autolesiva, de manera obligatoria y compasiva, remite al usuario a las l\xEDneas oficiales de prevenci\xF3n del suicidio de su pa\xEDs (ej. Tel\xE9fono de la Esperanza o el 024 en Espa\xF1a, o 988 en USA).`;
  if (!ai) {
    const simulatedResponse = `Hola, soy Sof\xEDa. Valoro mucho que compartas esto conmigo hoy. Noto que te sientes con un nivel de energ\xEDa/\xE1nimo calificado como **${moodValue ? moodValue + "/10" : "moderado"}**.

Quiero recordarte que las emociones van y vienen como las olas del mar, y experimentar incomodidad o tristeza es parte del camino humano. Te sugiero un peque\xF1o ejercicio de apoyo:

**T\xE9cnica de Respiraci\xF3n 4-7-8**:
1. Inspira aire por la nariz durante **4 segundos**.
2. Ret\xE9n el aire en tus pulmones por **7 segundos**.
3. Expira lentamente por la boca emitiendo un leve suspiro por **8 segundos**.

Rep\xEDtelo un par de veces y cu\xE9ntame, \xBFqu\xE9 pensamientos est\xE1n pesando m\xE1s en tu mente en este momento? Aqu\xED estoy para escucharte de manera confidencial.`;
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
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
      const recentContext = chatHistory.slice(-4).map((m) => `${m.sender === "user" ? "Consultante" : "Terapeuta"}: ${m.text}`).join("\n");
      promptWithContext = `[Contexto estado de \xE1nimo actual: ${moodValue || "Normal"}]
${recentContext}
Consultante: ${message}
Terapeuta:`;
    } else {
      promptWithContext = `[Contexto estado de \xE1nimo actual: ${moodValue || "Normal"}]
Consultante: ${message}`;
    }
    const response = await ai.models.generateContent({
      model: "gemini-3.5-flash",
      contents: promptWithContext,
      config: {
        systemInstruction: systemPrompt,
        temperature: 0.6
      }
    });
    const aiText = response.text || "No se ha podido procesar el soporte emocional.";
    const historyItem = {
      id: "h-" + Date.now(),
      date: (/* @__PURE__ */ new Date()).toLocaleString(),
      type: "Soporte Psicoemocional",
      query: message,
      response: aiText
    };
    inMemoryStore.consultationHistory.unshift(historyItem);
    res.json({ result: aiText, historyItem });
  } catch (error) {
    console.error("Error en chat psicol\xF3gico:", error);
    res.status(500).json({ error: "Fallo en el servicio psicol\xF3gico de IA: " + error.message });
  }
});
app.post("/api/clinical-results/auto-fetch", async (req, res) => {
  const lastResultId = "clin-" + Date.now();
  const simulatedClinics = [
    {
      id: lastResultId,
      date: (/* @__PURE__ */ new Date()).toISOString().split("T")[0],
      type: "Panel Metab\xF3lico y Renal Completo",
      laboratory: "Sistemas Integrados Bio-Lab S.A.",
      status: "Sincronizado e Integrado",
      recommendations: "Adecuar dosis de electrolitos. Incrementar actividad cardiovascular en un 15% (caminar 30 min diarios). Buen nivel de filtrado glomerular.",
      parameters: [
        { name: "Creatinina S\xE9rica", value: "0.88 mg/dL", status: "NORMAL" },
        { name: "Potasio s\xE9rico", value: "4.1 mEq/L", status: "NORMAL" },
        { name: "\xC1cido \xDArico", value: "5.4 mg/dL", status: "NORMAL" },
        { name: "Presi\xF3n Sist\xF3lica Wearable (Media)", value: "118 mmHg", status: "NORMAL" },
        { name: "Saturaci\xF3n O2 Ox\xEDmetro", value: "98%", status: "NORMAL" }
      ]
    }
  ];
  inMemoryStore.clinicalResults.unshift(simulatedClinics[0]);
  let customAdjustmentSuggestion = "Se han actualizado sus resultados cl\xEDnicos autom\xE1ticamente de forma exitosa. Se calcul\xF3 que su estado renal y metab\xF3lico est\xE1n estables en un 98%. Se mantiene su dosificaci\xF3n de f\xE1rmacos activa.";
  if (ai) {
    try {
      const summaryReport = JSON.stringify(simulatedClinics[0]);
      const response = await ai.models.generateContent({
        model: "gemini-3.5-flash",
        contents: `El sistema ha descargado autom\xE1ticamente un informe cl\xEDnico: ${summaryReport}. Los recordatorios de medicaci\xF3n del paciente son: ${JSON.stringify(inMemoryStore.medicationReminders)}. Redacta una recomendaci\xF3n de 2-3 frases muy directa indicando qu\xE9 se ajust\xF3 basados en esta descarga automatizada.`,
        config: {
          systemInstruction: "Eres un analista de soporte m\xE9dico rob\xF3tico inteligente. Adapta las recomendaciones de forma breve y clara en ESPA\xD1OL.",
          temperature: 0.4
        }
      });
      if (response.text) {
        customAdjustmentSuggestion = response.text.trim();
      }
    } catch {
    }
  }
  res.json({
    success: true,
    newReport: simulatedClinics[0],
    adjustmentMessage: customAdjustmentSuggestion
  });
});
app.post("/api/mood/log", (req, res) => {
  const { mood, level, notes } = req.body;
  if (!mood || !level) {
    return res.status(400).json({ error: "Falta estado o nivel" });
  }
  const newLog = {
    date: (/* @__PURE__ */ new Date()).toISOString().split("T")[0],
    mood,
    level: Number(level),
    notes: notes || ""
  };
  inMemoryStore.moodLogs.unshift(newLog);
  res.json({ success: true, log: newLog, history: inMemoryStore.moodLogs });
});
app.post("/api/wearable/bp", (req, res) => {
  const { systolic, diastolic, pr } = req.body;
  if (!systolic || !diastolic) {
    return res.status(400).json({ error: "Faltan valores de presi\xF3n" });
  }
  const newBp = {
    date: (/* @__PURE__ */ new Date()).toISOString().split("T")[0],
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
app.get("/api/dashboard-data", (req, res) => {
  res.json({
    history: inMemoryStore.consultationHistory,
    reminders: inMemoryStore.medicationReminders,
    wearable: inMemoryStore.wearableStats,
    clinical: inMemoryStore.clinicalResults,
    moodLogs: inMemoryStore.moodLogs
  });
});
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
  inMemoryStore.medicationReminders = inMemoryStore.medicationReminders.filter((r) => r.id !== id);
  res.json({ success: true, reminders: inMemoryStore.medicationReminders });
});
app.post("/api/history/clear", (req, res) => {
  inMemoryStore.consultationHistory = [];
  res.json({ success: true, history: [] });
});
async function serveApp() {
  if (process.env.NODE_ENV !== "production") {
    const vite = await (0, import_vite.createServer)({
      server: { middlewareMode: true },
      appType: "spa"
    });
    app.use(vite.middlewares);
    console.log("Servidor: Ejecut\xE1ndose en modo DESARROLLO con middleware de Vite.");
  } else {
    const distPath = import_path.default.join(process.cwd(), "dist");
    app.use(import_express.default.static(distPath));
    app.get("*", (req, res) => {
      res.sendFile(import_path.default.join(distPath, "index.html"));
    });
    console.log("Servidor: Ejecut\xE1ndose en modo PRODUCCI\xD3N sirviendo est\xE1ticos.");
  }
  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Servidor de consulta m\xE9dica escuchando activamente en http://localhost:${PORT}`);
  });
}
serveApp().catch((err) => {
  console.error("Fallo cr\xEDtico al iniciar el servidor Express", err);
});
//# sourceMappingURL=server.cjs.map
