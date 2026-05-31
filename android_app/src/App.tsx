import React, { useState, useEffect, useRef } from "react";
import { 
  Heart, Activity, Award, Layers, Plus, RefreshCw, Smile, Calendar, 
  CloudLightning, FileText, Send, Upload, Mic, MicOff, Video, Phone, 
  PhoneOff, Trash2, ShieldAlert, Sparkles, User, Settings, Clock, 
  ChevronRight, Volume2, Info, Moon, UserRoundCheck, Camera
} from "lucide-react";
import DashboardView from "./components/DashboardView";
import { 
  WearableStats, MedicationReminder, ClinicalResult, MoodLog, 
  ConsultationHistoryItem, ChatMessage 
} from "./types";
import {
  addBloodPressure,
  addMoodLog,
  type AsyncConsultJobStatus,
  addReminder,
  autoFetchClinicalResults,
  clearHistory,
  deleteReminder,
  getConfigStatus,
  getDashboardData,
  isDirectApiMode,
  loadRuntimeSettings,
  saveRuntimeSettings,
  submitDrugConsultation,
  submitDrugConsultationAsyncWithProgress,
  submitMedicalChat,
  submitMedicalChatAsyncWithProgress,
  submitPsychologyChat,
  submitPsychologyChatAsyncWithProgress,
  syncReminderToggle,
  type RuntimeMode,
} from "./services/appApi";

export default function App() {
  const formatProgressText = (baseText: string, status?: AsyncConsultJobStatus) => {
    if (!status) {
      return `${baseText}...`;
    }
    return `${baseText}... ${status.progress}% (${status.stage})`;
  };

  const createProgressMessageId = (prefix: string) => `${prefix}-progress-${Date.now()}`;

  const appendChatProgressMessage = (
    setChat: React.Dispatch<React.SetStateAction<ChatMessage[]>>,
    messageId: string,
    baseText: string,
  ) => {
    setChat((prev) => [
      ...prev,
      {
        id: messageId,
        sender: "ai",
        text: formatProgressText(baseText),
        timestamp: new Date(),
      },
    ]);
  };

  const updateChatProgressMessage = (
    setChat: React.Dispatch<React.SetStateAction<ChatMessage[]>>,
    messageId: string,
    baseText: string,
    status: AsyncConsultJobStatus,
  ) => {
    setChat((prev) =>
      prev.map((msg) =>
        msg.id === messageId
          ? {
              ...msg,
              text: formatProgressText(baseText, status),
            }
          : msg,
      ),
    );
  };

  const removeChatProgressMessage = (
    setChat: React.Dispatch<React.SetStateAction<ChatMessage[]>>,
    messageId: string,
  ) => {
    setChat((prev) => prev.filter((msg) => msg.id !== messageId));
  };

  // App Configurations & Metadata
  const [hasGeminiKey, setHasGeminiKey] = useState(false);
  const [apiChecking, setApiChecking] = useState(true);
  const [runtimeMode, setRuntimeMode] = useState<RuntimeMode>("proxy");
  const [backendUrlInput, setBackendUrlInput] = useState("");
  const [deviceIdInput, setDeviceIdInput] = useState("android-app-client");
  const [languageInput, setLanguageInput] = useState("es");
  const [settingsNotice, setSettingsNotice] = useState<string | null>(null);

  // Layout Tab Navigation
  const [activeTab, setActiveTab] = useState<"inicio" | "historial" | "ajustes">("inicio");
  
  // Left Sidebar: Consultation Assistant Tab Selection
  // "farmaco" -> Analyze medicine boxes or leaflets by base64 image + voice or text questions.
  // "clinico" -> Standard clinical chat.
  // "psicologia" -> Chat with psychology expert Sofia.
  const [assistantTab, setAssistantTab] = useState<"farmaco" | "clinico" | "psicologia">("farmaco");

  // Core Clinical State Arrays (Fetched from server on load)
  const [wearable, setWearable] = useState<WearableStats>({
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
      { time: "12:00", hr: 110, activeEnergy: 340 },
      { time: "18:00", hr: 85, activeEnergy: 150 },
      { time: "22:00", hr: 64, activeEnergy: 30 }
    ],
    pedometerSum: 8420,
    caloriesBurned: 480,
    sleepHours: 7.5
  });

  const [reminders, setReminders] = useState<MedicationReminder[]>([
    { id: "r1", name: "Amoxicilina 500mg", dosage: "1 cápsula cada 8 horas", frequency: "Cada 8 horas", time: "08:00 / 16:00 / 00:00", active: true, notes: "Tomar después de comer" },
    { id: "r2", name: "Ibuprofeno 400mg", dosage: "1 comprimido si hay dolor", frequency: "Sintomático", time: "Bajo demanda", active: true, notes: "No exceder 3 al día" }
  ]);

  const [clinical, setClinical] = useState<ClinicalResult[]>([]);
  const [moodLogs, setMoodLogs] = useState<MoodLog[]>([]);
  const [consultationHistory, setConsultationHistory] = useState<ConsultationHistoryItem[]>([]);

  // State flags
  const [isFetchingClinical, setIsFetchingClinical] = useState(false);
  const [clinicalAlert, setClinicalAlert] = useState<string | null>(null);

  // Fármacos Analysis Form States
  const [uploadedImageBase64, setUploadedImageBase64] = useState<string | null>(null);
  const [uploadedImageMimeType, setUploadedImageMimeType] = useState<string | null>(null);
  const [drugPrompt, setDrugPrompt] = useState("");
  const [drugAnalysisResult, setDrugAnalysisResult] = useState<string | null>(null);
  const [isAnalyzingDrug, setIsAnalyzingDrug] = useState(false);
  const [isRecordingVoice, setIsRecordingVoice] = useState(false);
  const [voiceTimer, setVoiceTimer] = useState(0);
  const voiceTimerRef = useRef<NodeJS.Timeout | null>(null);

  // Camera Capture States
  const [isCameraOpen, setIsCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [cameraStream, setCameraStream] = useState<MediaStream | null>(null);

  // Unified Speech-to-Text & Text-to-Speech config states
  const [activeSpeechTab, setActiveSpeechTab] = useState<"farmaco" | "clinico" | "psicologia" | null>(null);
  const [speechError, setSpeechError] = useState<string | null>(null);
  const recognitionInstanceRef = useRef<any>(null);
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);
  const [autoReadEnabled, setAutoReadEnabled] = useState(true);

  // Disease Medical Chat States
  const [medicalMessage, setMedicalMessage] = useState("");
  const [medicalChat, setMedicalChat] = useState<ChatMessage[]>([
    { id: "m-init", sender: "ai", text: "¡Hola! Soy el Dr. MediChat. Explícame si experimentas alguna molestia o si tienes dudas sobre alguna patología y te ofreceré orientación integral preventiva.", timestamp: new Date() }
  ]);
  const [isMedicalChatLoading, setIsMedicalChatLoading] = useState(false);

  // Psychology Support States
  const [psyMessage, setPsyMessage] = useState("");
  const [psyChat, setPsyChat] = useState<ChatMessage[]>([
    { id: "p-init", sender: "ai", text: "Hola, soy Sofía. Aquí tienes un espacio de contención libre de juicios. ¿Cómo te sientes emocionalmente hoy? Tu estado de ánimo registrado nos ayuda a guiar el soporte preventivo.", timestamp: new Date() }
  ]);
  const [isPsyChatLoading, setIsPsyChatLoading] = useState(false);

  // Real-time Electronic Video Consultation States
  const [showVideoCall, setShowVideoCall] = useState(false);
  const [videoCallStatus, setVideoCallStatus] = useState<"conectar" | "llamando" | "conectado" | "finalizado">("conectar");
  const [doctorMuted, setDoctorMuted] = useState(false);
  const [doctorCameraOn, setDoctorCameraOn] = useState(true);
  const [callTimer, setCallTimer] = useState(0);
  const callTimerRef = useRef<NodeJS.Timeout | null>(null);
  const myVideoRef = useRef<HTMLVideoElement | null>(null);
  const ecgCanvasRef = useRef<HTMLCanvasElement | null>(null);

  // Time stamp state
  const [currentTime, setCurrentTime] = useState("");

  const getErrorMessage = (error: unknown) => {
    return error instanceof Error ? error.message : "Error desconocido";
  };

  const refreshRuntimeStatus = async () => {
    try {
      const status = await getConfigStatus();
      setHasGeminiKey(status.hasGeminiKey);
      setRuntimeMode(status.runtimeMode);
    } finally {
      setApiChecking(false);
    }
  };

  // Core Data Synchronizer Fetcher (Express server communication / direct native mode)
  const fetchDashboardData = async () => {
    try {
      const data = await getDashboardData();
      if (data.wearable) setWearable(data.wearable);
      if (data.reminders) setReminders(data.reminders);
      if (data.clinical) setClinical(data.clinical);
      if (data.history) setConsultationHistory(data.history);
      if (data.moodLogs) setMoodLogs(data.moodLogs);
    } catch (err) {
      console.error("Error al recuperar datos:", err);
    }
  };

  // Fetch initial state data
  useEffect(() => {
    // Clock
    const updateTime = () => {
      const now = new Date();
      setCurrentTime(now.toLocaleString("es-ES", { timeZone: "UTC" }) + " UTC");
    };
    updateTime();
    const interval = setInterval(updateTime, 1000);

    const runtimeSettings = loadRuntimeSettings();
    setBackendUrlInput(runtimeSettings.backendBaseUrl);
    setDeviceIdInput(runtimeSettings.deviceId);
    setLanguageInput(runtimeSettings.language);

    refreshRuntimeStatus();
    fetchDashboardData();

    return () => clearInterval(interval);
  }, []);

  // Video Consultation clinical timer counter
  useEffect(() => {
    if (videoCallStatus === "conectado") {
      callTimerRef.current = setInterval(() => {
        setCallTimer(prev => prev + 1);
      }, 1000);
    } else {
      if (callTimerRef.current) clearInterval(callTimerRef.current);
      setCallTimer(0);
    }
    return () => {
      if (callTimerRef.current) clearInterval(callTimerRef.current);
    };
  }, [videoCallStatus]);

  // Handle local user video capture stream if permission was requested and given
  useEffect(() => {
    if (showVideoCall && videoCallStatus === "conectado") {
      navigator.mediaDevices.getUserMedia({ video: true, audio: true })
        .then(stream => {
          if (myVideoRef.current) {
            myVideoRef.current.srcObject = stream;
          }
        })
        .catch(err => {
          console.warn("Permisos de cámara denegados o ausentes: Operando con simulación holográfica", err);
        });
    } else {
      if (myVideoRef.current && myVideoRef.current.srcObject) {
        const stream = myVideoRef.current.srcObject as MediaStream;
        stream.getTracks().forEach(track => track.stop());
      }
    }
  }, [showVideoCall, videoCallStatus]);

  // ECG simulation drawing loops on Canvas
  useEffect(() => {
    let animationFrameId: number;
    if (showVideoCall && videoCallStatus === "conectado" && ecgCanvasRef.current) {
      const canvas = ecgCanvasRef.current;
      const ctx = canvas.getContext("2d");
      let x = 0;
      const points: number[] = [];
      const draw = () => {
        if (!ctx) return;
        ctx.fillStyle = "rgba(15, 23, 42, 0.15)";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        ctx.strokeStyle = "#10b981"; // Emerald line
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        
        // standard heartbeat cycle wave
        let y = canvas.height / 2;
        const cycle = x % 60;
        if (cycle > 15 && cycle < 18) {
          y -= 30; // Q wave peak
        } else if (cycle >= 18 && cycle < 20) {
          y += 35; // S wave peak
        } else if (cycle >= 20 && cycle < 25) {
          y = canvas.height / 2; // Flat baseline
        }
        
        points.push(y);
        if (points.length > canvas.width) {
          points.shift();
        }

        ctx.moveTo(0, points[0]);
        for (let i = 1; i < points.length; i++) {
          ctx.lineTo(i, points[i]);
        }
        ctx.stroke();

        x += 2;
        animationFrameId = requestAnimationFrame(draw);
      };
      draw();
    }
    return () => {
      if (animationFrameId) cancelAnimationFrame(animationFrameId);
    };
  }, [showVideoCall, videoCallStatus]);

  // Action: Add Blood Pressure Reading manual
  const handleAddBP = async (systolic: number, diastolic: number, pulse: number) => {
    try {
      const data = await addBloodPressure(systolic, diastolic, pulse);
      if (data.success) {
        fetchDashboardData();
      }
    } catch (err) {
      console.error("Error:", err);
    }
  };

  // Action: Add Mood Reading manual
  const handleAddMood = async (mood: string, level: number, notes: string) => {
    try {
      const data = await addMoodLog(mood, level, notes);
      if (data.success) {
        fetchDashboardData();
      }
    } catch (err) {
      console.error("Error:", err);
    }
  };

  // Action: Sincronización Automática de Expediente Clínico de Laboratorio
  const handleAutoFetchClinical = async () => {
    setIsFetchingClinical(true);
    try {
      const data = await autoFetchClinicalResults();
      setIsFetchingClinical(false);
      if (data.success) {
        fetchDashboardData();
        setClinicalAlert(data.adjustmentMessage || "Nuevo informe clínico detectado.");
      }
    } catch (err) {
      setIsFetchingClinical(false);
      console.error("Error en sincronización clínica:", err);
    }
  };

  // Action: Toggle Reminder target state (Active/Inactive toggle)
  const handleToggleReminder = (id: string) => {
    // Locally calculate toggle response to remain responsive immediately
    setReminders(prev => prev.map(r => r.id === id ? { ...r, active: !r.active } : r));

    if (isDirectApiMode()) {
      syncReminderToggle(id).catch(err => console.error("Error al sincronizar recordatorio:", err));
    }
  };

  // Action: Add a custom personalized medication reminder
  const handleAddReminder = async (name: string, dosage: string, time: string, notes: string) => {
    try {
      const data = await addReminder(name, dosage, time, notes);
      if (data.success) {
        fetchDashboardData();
      }
    } catch (err) {
      console.error("Error al añadir toma médica:", err);
    }
  };

  // Action: Delete a medication reminder
  const handleDeleteReminder = async (id: string) => {
    try {
      const data = await deleteReminder(id);
      if (data.success) {
        fetchDashboardData();
      }
    } catch (err) {
      console.error("Error:", err);
    }
  };

  // Action: Clear whole consultation past logs
  const handleClearHistory = async () => {
    try {
      const data = await clearHistory();
      if (data.success) {
        setConsultationHistory([]);
      }
    } catch (err) {
      console.error("Error:", err);
    }
  };

  const handleSaveRuntimeSettings = async () => {
    const saved = saveRuntimeSettings({
      backendBaseUrl: backendUrlInput,
      deviceId: deviceIdInput,
      language: languageInput,
    });

    setBackendUrlInput(saved.backendBaseUrl);
    setDeviceIdInput(saved.deviceId);
    setLanguageInput(saved.language);
    setSettingsNotice(
      isDirectApiMode()
        ? "Configuración guardada. El cliente nativo usará esta URL del backend en las siguientes consultas."
        : "Configuración guardada. Quedará disponible para el empaquetado Android nativo.",
    );
    setApiChecking(true);
    await refreshRuntimeStatus();
    fetchDashboardData();
  };

  // File Upload base64 utilities
  const handleImageFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        setUploadedImageBase64(reader.result as string);
        setUploadedImageMimeType(file.type);
      };
      reader.readAsDataURL(file);
    }
  };

  // Camera Capture utilities
  const startCamera = async () => {
    setCameraError(null);
    setIsCameraOpen(true);
    try {
      if (cameraStream) {
        cameraStream.getTracks().forEach(track => track.stop());
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" } // Prioritize rear-facing camera on mobile
      });
      setCameraStream(stream);
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current.play().catch(err => console.warn("Video play failed:", err));
      }
    } catch (err: any) {
      console.error("Camera access error:", err);
      setCameraError("No se pudo acceder a la cámara. Revisa los permisos e inténtalo de nuevo.");
      setIsCameraOpen(false);
    }
  };

  const stopCamera = () => {
    if (cameraStream) {
      cameraStream.getTracks().forEach(track => track.stop());
      setCameraStream(null);
    }
    setIsCameraOpen(false);
  };

  const capturePhoto = () => {
    if (videoRef.current) {
      const video = videoRef.current;
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/jpeg");
        setUploadedImageBase64(dataUrl);
        setUploadedImageMimeType("image/jpeg");
        stopCamera();
      }
    }
  };

  // Shut down camera when leaving the pharmacy consultation panel
  useEffect(() => {
    if (assistantTab !== "farmaco" && isCameraOpen) {
      stopCamera();
    }
  }, [assistantTab]);

  useEffect(() => {
    return () => {
      if (cameraStream) {
        cameraStream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  // Real-voice Speech-to-Text dynamic controller with incremental simulation fallback
  const simulateSpeechInput = (target: "farmaco" | "clinico" | "psicologia") => {
    setActiveSpeechTab(target);
    setIsRecordingVoice(true);
    setVoiceTimer(1);
    if (voiceTimerRef.current) clearInterval(voiceTimerRef.current);
    voiceTimerRef.current = setInterval(() => {
      setVoiceTimer(prev => prev + 1);
    }, 1000);

    const audioSims = {
      farmaco: [
        "¿Cuáles son los efectos secundarios de la amoxicilina con comida?",
        "¿Se puede tomar ibuprofeno de seiscientos miligramos al día?",
        "¿Para qué sirve este medicamento y cómo se debe suministrar?"
      ],
      clinico: [
        "Doctor, siento un dolor de cabeza muy fuerte desde ayer por la tarde.",
        "Tengo dolor constante de garganta y un poco de congestión pulmonar.",
        "Hola, me duele el estómago después de comer cosas fritas o pesadas."
      ],
      psicologia: [
        "Hola Sofía, hoy me he sentido abrumado y con mucha angustia de repente.",
        "Siento que estoy estresado por cuestiones familiares y laborales.",
        "Hola, tengo insomnio crónico y despierto muy preocupada de madrugada."
      ]
    };

    const phrases = audioSims[target];
    const phrase = phrases[Math.floor(Math.random() * phrases.length)];

    // Simulate speech transcription delayed rendering
    setTimeout(() => {
      if (voiceTimerRef.current) clearInterval(voiceTimerRef.current);
      setIsRecordingVoice(false);
      setActiveSpeechTab(null);

      if (target === "farmaco") setDrugPrompt(phrase);
      if (target === "clinico") setMedicalMessage(phrase);
      if (target === "psicologia") setPsyMessage(phrase);
    }, 3000);
  };

  const startSpeechToText = (target: "farmaco" | "clinico" | "psicologia") => {
    // If speaking, stop synthesizer before turning on mic
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
      setSpeakingMsgId(null);
    }

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setSpeechError("El navegador no soporta Speech Recognition nativo. Iniciando simulación...");
      simulateSpeechInput(target);
      return;
    }

    try {
      if (recognitionInstanceRef.current) {
        recognitionInstanceRef.current.abort();
      }

      const rec = new SpeechRecognition();
      rec.continuous = false;
      rec.interimResults = false;
      rec.lang = "es-ES";

      rec.onstart = () => {
        setActiveSpeechTab(target);
        setSpeechError(null);
        setIsRecordingVoice(true);
        setVoiceTimer(0);
        if (voiceTimerRef.current) clearInterval(voiceTimerRef.current);
        voiceTimerRef.current = setInterval(() => {
          setVoiceTimer(prev => prev + 1);
        }, 1000);
      };

      rec.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        if (target === "farmaco") {
          setDrugPrompt(prev => prev ? prev + " " + transcript : transcript);
        } else if (target === "clinico") {
          setMedicalMessage(prev => prev ? prev + " " + transcript : transcript);
        } else if (target === "psicologia") {
          setPsyMessage(prev => prev ? prev + " " + transcript : transcript);
        }
      };

      rec.onerror = (e: any) => {
        console.warn("Speech recognition error:", e.error);
        setSpeechError("No se pudo acceder al micrófono. Iniciando simulación...");
        simulateSpeechInput(target);
      };

      rec.onend = () => {
        setActiveSpeechTab(null);
        setIsRecordingVoice(false);
        if (voiceTimerRef.current) clearInterval(voiceTimerRef.current);
      };

      recognitionInstanceRef.current = rec;
      rec.start();
    } catch (err) {
      console.warn("Speech API start failed:", err);
      simulateSpeechInput(target);
    }
  };

  const stopSpeechToText = () => {
    if (recognitionInstanceRef.current) {
      recognitionInstanceRef.current.stop();
    }
    setActiveSpeechTab(null);
    setIsRecordingVoice(false);
    if (voiceTimerRef.current) clearInterval(voiceTimerRef.current);
  };

  const handleToggleVoiceRecordUnified = (target: "farmaco" | "clinico" | "psicologia") => {
    if (activeSpeechTab === target) {
      stopSpeechToText();
    } else {
      startSpeechToText(target);
    }
  };

  // Backwards compatibility binding for old Mic button in farmaco tab
  const handleToggleVoiceRecord = () => {
    handleToggleVoiceRecordUnified("farmaco");
  };

  // Text-To-Speech reader function for doctor bot replies
  const speakText = (text: string, msgId: string) => {
    if (!window.speechSynthesis) return;

    if (speakingMsgId === msgId) {
      window.speechSynthesis.cancel();
      setSpeakingMsgId(null);
      return;
    }

    window.speechSynthesis.cancel();
    setSpeakingMsgId(msgId);

    const plainText = text
      .replace(/[*#`_\-~]/g, "")
      .replace(/🚨/g, "Alerta médica.")
      .replace(/😊|😌|🧘|🥱|🏃|😰|😢|🌟/g, "")
      .trim();

    const utterance = new SpeechSynthesisUtterance(plainText);
    utterance.lang = "es-ES";

    // Set voice to spanish if available
    const voices = window.speechSynthesis.getVoices();
    const spanishVoice = voices.find(v => v.lang.startsWith("es"));
    if (spanishVoice) {
      utterance.voice = spanishVoice;
    }

    utterance.rate = 1.0;
    utterance.pitch = 1.0;

    utterance.onend = () => {
      setSpeakingMsgId(null);
    };

    utterance.onerror = () => {
      setSpeakingMsgId(null);
    };

    window.speechSynthesis.speak(utterance);
  };

  // Action: Request Leaflet parsing (AI Drug Prospectus Query)
  const handleDrugSearchSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!drugPrompt && !uploadedImageBase64) return;

    setIsAnalyzingDrug(true);
    setDrugAnalysisResult(null);

    try {
      const data = isDirectApiMode()
        ? await submitDrugConsultationAsyncWithProgress({
            imageBase64: uploadedImageBase64,
            mimeType: uploadedImageMimeType,
            prompt: drugPrompt || "¿Para qué sirve este fármaco?",
            onProgress: (status) => {
              setDrugAnalysisResult(formatProgressText("Procesando análisis farmacológico", status));
            },
          })
        : await submitDrugConsultation({
            imageBase64: uploadedImageBase64,
            mimeType: uploadedImageMimeType,
            prompt: drugPrompt || "¿Para qué sirve este fármaco?",
          });
      setIsAnalyzingDrug(false);
      setDrugAnalysisResult(data.result);
      fetchDashboardData();
      if (autoReadEnabled) {
        speakText(data.result, "drug-res");
      }
    } catch (err) {
      setIsAnalyzingDrug(false);
      setDrugAnalysisResult(`🚨 Error al contactar con el farmacéutico de IA: ${getErrorMessage(err)}`);
    }
  };

  // Action: Symptom Medical disease chatbot conversation message send
  const handleSendMedicalMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!medicalMessage.trim()) return;

    const userMsg: ChatMessage = {
      id: "m-user-" + Date.now(),
      sender: "user",
      text: medicalMessage,
      timestamp: new Date()
    };

    setMedicalChat(prev => [...prev, userMsg]);
    setIsMedicalChatLoading(true);
    const textToSend = medicalMessage;
    setMedicalMessage("");
    const progressMsgId = createProgressMessageId("m");
    appendChatProgressMessage(setMedicalChat, progressMsgId, "Procesando consulta clínica");

    try {
      const data = isDirectApiMode()
        ? await submitMedicalChatAsyncWithProgress({
            message: textToSend,
            chatHistory: medicalChat,
            onProgress: (status) => {
              updateChatProgressMessage(setMedicalChat, progressMsgId, "Procesando consulta clínica", status);
            },
          })
        : await submitMedicalChat({
            message: textToSend,
            chatHistory: medicalChat,
          });
      setIsMedicalChatLoading(false);
      removeChatProgressMessage(setMedicalChat, progressMsgId);
      const newMsgId = "ai-" + Date.now();
      setMedicalChat(prev => [...prev, { id: newMsgId, sender: "ai", text: data.result, timestamp: new Date() }]);
      fetchDashboardData();
      if (autoReadEnabled) {
        speakText(data.result, newMsgId);
      }
    } catch (err) {
      setIsMedicalChatLoading(false);
      removeChatProgressMessage(setMedicalChat, progressMsgId);
      setMedicalChat(prev => [...prev, { id: "error-" + Date.now(), sender: "ai", text: `Error de conexión clínica: ${getErrorMessage(err)}`, timestamp: new Date() }]);
    }
  };

  // Action: Psychological chat loop with Dra Sofia
  const handleSendPsyMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!psyMessage.trim()) return;

    const userMsg: ChatMessage = {
      id: "p-user-" + Date.now(),
      sender: "user",
      text: psyMessage,
      timestamp: new Date()
    };

    setPsyChat(prev => [...prev, userMsg]);
    setIsPsyChatLoading(true);
    const textToSend = psyMessage;
    setPsyMessage("");
    const progressMsgId = createProgressMessageId("p");
    appendChatProgressMessage(setPsyChat, progressMsgId, "Procesando soporte emocional");

    // Read the current scale of emotional logs to give Sofia full clinical adaptation
    const lastLevel = moodLogs.length > 0 ? moodLogs[0].level : 7;
    const lastMood = moodLogs.length > 0 ? moodLogs[0].mood : "Bien";

    try {
      const data = isDirectApiMode()
        ? await submitPsychologyChatAsyncWithProgress({
            message: textToSend,
            moodValue: `${lastMood} (nivel: ${lastLevel}/10)`,
            chatHistory: psyChat,
            onProgress: (status) => {
              updateChatProgressMessage(setPsyChat, progressMsgId, "Procesando soporte emocional", status);
            },
          })
        : await submitPsychologyChat({
            message: textToSend,
            moodValue: `${lastMood} (nivel: ${lastLevel}/10)`,
            chatHistory: psyChat,
          });
      setIsPsyChatLoading(false);
          removeChatProgressMessage(setPsyChat, progressMsgId);
      const newMsgId = "p-ai-" + Date.now();
      setPsyChat(prev => [...prev, { id: newMsgId, sender: "ai", text: data.result, timestamp: new Date() }]);
      fetchDashboardData();
      if (autoReadEnabled) {
        speakText(data.result, newMsgId);
      }
    } catch (err) {
      setIsPsyChatLoading(false);
      removeChatProgressMessage(setPsyChat, progressMsgId);
      setPsyChat(prev => [...prev, { id: "p-err-" + Date.now(), sender: "ai", text: `Error: ${getErrorMessage(err)}`, timestamp: new Date() }]);
    }
  };

  // Action: Trigger real-time video call popup simulation
  const triggerDoctorVideoCall = () => {
    setShowVideoCall(true);
    setVideoCallStatus("llamando");
    // Simulate tone
    setTimeout(() => {
      setVideoCallStatus("conectado");
    }, 2800);
  };

  const hangUpDoctorCall = () => {
    setVideoCallStatus("finalizado");
    setTimeout(() => {
      setShowVideoCall(false);
    }, 1500);
  };

  // helper to print formatted dates
  const formatSecs = (total: number) => {
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 font-sans flex flex-col justify-between overflow-x-hidden antialiased">
      
      {/* Top Header - HealthSyncAI Brand */}
      <header className="flex flex-col sm:flex-row items-center justify-between px-6 py-4 bg-slate-900/40 backdrop-blur-xl border-b border-slate-800/80 gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-teal-500 rounded-2xl flex items-center justify-center shadow-lg shadow-teal-500/10">
            <Heart className="w-5 h-5 text-slate-950" fill="currentColor" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2">
              HealthSync<span className="text-teal-400">AI</span>
              <span className="text-[9px] uppercase font-mono bg-slate-800 text-slate-300 px-2 py-0.5 rounded-md border border-slate-755">PRO</span>
            </h1>
            <p className="text-[10px] text-slate-400 font-medium">Cuidado preventivo y Soporte Psicológico Integral</p>
          </div>
        </div>

        {/* Sync telemetry status display */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-950/60 px-3.5 py-1.5 rounded-full border border-slate-800 text-[11px] text-slate-300">
            <span className="flex h-2.5 w-2.5 relative">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-teal-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-teal-400"></span>
            </span>
            <span className="font-medium">Apple Watch S9 Conectado • <strong className="text-rose-400 font-mono">72 Lpm</strong></span>
          </div>

          <div className="text-[10px] text-slate-500 font-mono flex items-center gap-1.5 bg-slate-900/50 px-3 py-1.5 rounded-lg border border-slate-80 gap-1">
            <Clock className="w-3.5 h-3.5 text-teal-400" />
            <span>{currentTime}</span>
          </div>

          <div className="w-9 h-9 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center overflow-hidden">
            <img 
              src="https://ui-avatars.com/api/?name=Paciente+A&background=0D9488&color=fff" 
              alt="User" 
              className="w-full h-full object-cover"
            />
          </div>
        </div>
      </header>

      {/* Main Framework Container */}
      <main className="flex-1 max-w-[1600px] w-full mx-auto p-4 lg:p-6 grid grid-cols-1 xl:grid-cols-4 gap-6 items-start">
        
        {/* Column 1: Chatbot & Consultation Assistant (Width 1/4) */}
        <section className="xl:col-span-1 bg-slate-900/30 border border-slate-800/80 rounded-3xl p-5 flex flex-col gap-4 self-stretch min-h-[640px]">
          
          {/* Assistant Sub Tabs */}
          <div className="flex flex-col gap-3 border-b border-slate-800/60 pb-3">
            <div className="grid grid-cols-3 w-full bg-slate-950 p-1 rounded-2xl border border-slate-800">
              <button
                onClick={() => setAssistantTab("farmaco")}
                className={`py-2 text-[10px] uppercase tracking-wider font-bold rounded-xl transition duration-150 cursor-pointer ${
                  assistantTab === "farmaco" 
                    ? "bg-teal-500 text-slate-950 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Medicamentos
              </button>
              <button
                onClick={() => setAssistantTab("clinico")}
                className={`py-2 text-[10px] uppercase tracking-wider font-bold rounded-xl transition duration-150 cursor-pointer ${
                  assistantTab === "clinico" 
                    ? "bg-teal-500 text-slate-950 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Clínico Bot
              </button>
              <button
                onClick={() => setAssistantTab("psicologia")}
                className={`py-2 text-[10px] uppercase tracking-wider font-bold rounded-xl transition duration-150 cursor-pointer ${
                  assistantTab === "psicologia" 
                    ? "bg-teal-500 text-slate-950 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Psicología
              </button>
            </div>

            {/* Global Voice Reader (TTS) Interactive Toggle Options */}
            <div className="bg-slate-950/40 border border-slate-850 rounded-2xl p-3 flex items-center justify-between text-[11px] gap-2">
              <div className="flex items-center gap-1.5 text-slate-300">
                <Volume2 className={`w-3.5 h-3.5 ${speakingMsgId ? "text-teal-400 animate-bounce" : "text-teal-550"}`} />
                <span className="font-semibold text-[10px] uppercase tracking-wider">Lector Bot automático (TTS)</span>
              </div>
              <label className="relative inline-flex items-center cursor-pointer select-none">
                <input 
                  type="checkbox" 
                  checked={autoReadEnabled}
                  onChange={(e) => {
                    setAutoReadEnabled(e.target.checked);
                    if (!e.target.checked && window.speechSynthesis) {
                      window.speechSynthesis.cancel();
                      setSpeakingMsgId(null);
                    }
                  }}
                  className="sr-only peer"
                  id="tts-autoplay-checkbox"
                />
                <div className="w-8 h-4.5 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-slate-550 after:border-slate-450 after:border after:rounded-full after:h-3.5 after:w-3.5 after:transition-all peer-checked:bg-teal-505 peer-checked:after:bg-slate-950"></div>
              </label>
            </div>

            {speechError && (
              <div className="text-[10px] text-amber-400 bg-amber-950/20 border border-amber-500/20 px-2.5 py-1.5 rounded-xl font-medium leading-tight">
                ⚠️ {speechError}
              </div>
            )}
          </div>

          {/* ACTIVE ASSISTANT CONTENT PANELS */}
          <div className="flex-1 flex flex-col justify-between overflow-y-auto">
            
            {/* PANEL A: Medicine & Leaflet Prospectus analyzer */}
            {assistantTab === "farmaco" && (
              <div className="space-y-4 flex-1 flex flex-col justify-between">
                <div className="space-y-3.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] bg-teal-500/10 text-teal-300 font-bold px-2.5 py-1 rounded-md uppercase tracking-wide">
                      Análisis de Envase / Prospecto
                    </span>
                    <span className="text-[10px] text-slate-500 font-bold uppercase">Escaneo Activo</span>
                  </div>
                  
                  <p className="text-xs text-slate-400 leading-relaxed font-sans">
                    Sube una foto del fármaco, prospecto o empaque y formula tu duda como de audio o texto, ej: <strong>¿para qué sirve este fármaco?</strong>. Recibirás pautas médicas oficiales analizadas por Gemini 3.5.
                  </p>

                  <form onSubmit={handleDrugSearchSubmit} className="space-y-4">
                    {/* Camera Error alerting if any */}
                    {cameraError && (
                      <div className="p-2.5 bg-rose-950/20 border border-rose-500/20 rounded-xl text-[10px] text-rose-400 font-medium leading-relaxed">
                        ⚠️ {cameraError}
                      </div>
                    )}

                    {isCameraOpen ? (
                      /* Camera Active Capture Stream Preview */
                      <div className="p-3 bg-slate-950 border border-slate-800 rounded-2xl flex flex-col items-center justify-center text-center gap-3">
                        <div className="relative w-full aspect-video rounded-xl overflow-hidden bg-slate-900 border border-slate-850">
                          <video
                            ref={videoRef}
                            autoPlay
                            playsInline
                            className="w-full h-full object-cover"
                            id="camera-preview-video"
                          />
                          <div className="absolute top-2 left-2 bg-slate-950/80 backdrop-blur text-[9px] uppercase tracking-wider text-rose-400 px-2 py-0.5 rounded font-mono font-bold animate-pulse flex items-center gap-1">
                            <span className="w-1.5 h-1.5 bg-rose-500 rounded-full"></span>
                            Cámara en vivo
                          </div>
                        </div>
                        
                        <div className="flex gap-2 w-full">
                          <button
                            type="button"
                            onClick={capturePhoto}
                            className="flex-1 py-2 bg-teal-500 hover:bg-teal-400 text-slate-950 rounded-xl text-xs font-bold transition uppercase tracking-wide cursor-pointer flex items-center justify-center gap-1.5"
                            id="capture-photo-button"
                          >
                            <Camera className="w-4 h-4" />
                            Capturar Foto
                          </button>
                          <button
                            type="button"
                            onClick={stopCamera}
                            className="px-3 py-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 text-slate-400 hover:text-white rounded-xl text-[10.5px] font-bold transition uppercase cursor-pointer"
                            id="cancel-camera-button"
                          >
                            Cancelar
                          </button>
                        </div>
                      </div>
                    ) : (
                      /* Drag and Drop Box zone / Live capture toggle options */
                      <div className="space-y-3">
                        <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl relative transition duration-200 hover:border-slate-700/80 flex flex-col items-center justify-center text-center cursor-pointer group">
                          <input 
                            type="file" 
                            accept="image/*"
                            onChange={handleImageFileChange}
                            className="absolute inset-0 opacity-0 cursor-pointer"
                            id="drug-image-file"
                          />
                          {uploadedImageBase64 ? (
                            <div className="space-y-2 w-full text-center z-10">
                              <img 
                                src={uploadedImageBase64} 
                                alt="Fármaco Cargado" 
                                className="h-28 mx-auto rounded-xl object-contain border border-slate-800"
                              />
                              <p className="text-[10px] text-teal-400 font-bold uppercase tracking-wider">¡Imagen cargada con éxito!</p>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setUploadedImageBase64(null);
                                  setUploadedImageMimeType(null);
                                }}
                                className="text-[9px] text-rose-400 hover:underline uppercase font-bold"
                                id="remove-image-button"
                              >
                                Eliminar Imagen
                              </button>
                            </div>
                          ) : (
                            <div className="space-y-2 py-4">
                              <div className="w-10 h-10 bg-slate-900 rounded-xl flex items-center justify-center mx-auto text-slate-500 group-hover:text-teal-400 border border-slate-800">
                                <Upload className="w-5 h-5" />
                              </div>
                              <p className="text-xs font-semibold text-slate-300">Arrastra o selecciona la caja de medicina</p>
                              <p className="text-[10px] text-slate-500">O presiona abajo para tomar foto en vivo</p>
                            </div>
                          )}
                        </div>

                        {!uploadedImageBase64 && (
                          <button
                            type="button"
                            onClick={startCamera}
                            className="w-full flex items-center justify-center gap-2 py-2.5 bg-teal-500/10 hover:bg-teal-500/20 text-teal-400 border border-teal-500/30 hover:border-teal-500/50 rounded-xl text-xs font-bold transition uppercase tracking-wide cursor-pointer"
                            id="start-camera-button"
                          >
                            <Camera className="w-4 h-4" />
                            Usar Cámara en Vivo
                          </button>
                        )}
                      </div>
                    )}

                    {/* Speech / Text request details */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block">Formula tu consulta</label>
                        <span className="text-[9px] text-teal-400/80 font-mono">Edita el texto antes de enviar</span>
                      </div>
                      
                      <div className="relative">
                        <textarea
                          placeholder="Escribe tu consulta o usa el micrófono para hablar... Ej: ¿Para qué sirve este medicamento y cuáles son sus efectos secundarios?"
                          value={drugPrompt}
                          onChange={(e) => setDrugPrompt(e.target.value)}
                          rows={3}
                          className="w-full bg-slate-950 border border-slate-805 rounded-2xl p-4 pr-12 text-xs focus:outline-none focus:border-slate-700 focus:ring-1 focus:ring-slate-700 font-sans text-slate-200 leading-relaxed resize-none"
                        />
                        
                        {/* Audio record button trigger */}
                        <div className="absolute right-3.5 bottom-3.5 flex items-center gap-2">
                          {isRecordingVoice && activeSpeechTab === "farmaco" && (
                            <span className="h-2 w-2 rounded-full bg-rose-500 animate-ping"></span>
                          )}
                          <button
                            type="button"
                            onClick={() => handleToggleVoiceRecordUnified("farmaco")}
                            className={`p-2 rounded-xl border transition-all ${
                              isRecordingVoice && activeSpeechTab === "farmaco"
                                ? "bg-rose-500 text-white border-rose-400 animate-pulse" 
                                : "bg-slate-900 border-slate-800 text-teal-400 hover:bg-slate-800"
                            }`}
                            title={isRecordingVoice && activeSpeechTab === "farmaco" ? "Grabando voz de paciente" : "Grabar pregunta médica por voz"}
                          >
                            {isRecordingVoice && activeSpeechTab === "farmaco" ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                          </button>
                        </div>
                      </div>

                      {isRecordingVoice && activeSpeechTab === "farmaco" && (
                        <div className="p-2.5 bg-rose-950/20 border border-rose-500/20 rounded-xl flex items-center justify-between">
                          <span className="text-[10px] text-rose-400 font-bold uppercase tracking-wider animate-pulse flex items-center gap-1.5">
                            <span className="h-1.5 w-1.5 bg-rose-400 rounded-full"></span>
                            Procesando voz... Puedes corregir por texto ahora
                          </span>
                          <span className="font-mono text-xs text-rose-300 font-bold">{formatSecs(voiceTimer)}s</span>
                        </div>
                      )}
                    </div>

                    <button
                      type="submit"
                      disabled={isAnalyzingDrug || (!drugPrompt && !uploadedImageBase64)}
                      className="w-full py-3 bg-teal-500 hover:bg-teal-400 text-slate-950 font-bold rounded-2xl text-xs transition active:scale-95 disabled:opacity-40 select-none cursor-pointer flex items-center justify-center gap-2"
                    >
                      {isAnalyzingDrug ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                      {isAnalyzingDrug ? "Analizando prospecto..." : "Enviar Consulta Fármaco"}
                    </button>
                  </form>
                </div>

                {/* Analysis answers container box */}
                <div className="mt-4 flex-1">
                  {drugAnalysisResult && (
                    <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl space-y-2 max-h-56 overflow-y-auto">
                      <div className="flex items-center justify-between border-b border-slate-800 pb-1.5 flex-wrap gap-2">
                        <strong className="text-[10.5px] font-bold text-teal-400 uppercase tracking-wide">Fórmula y Prospecto Analizado</strong>
                        <button
                          type="button"
                          onClick={() => speakText(drugAnalysisResult, "drug-res")}
                          className={`px-2 py-0.5 rounded-md text-[9px] font-bold uppercase transition flex items-center gap-1 ${
                            speakingMsgId === "drug-res"
                              ? "bg-rose-500/15 border border-rose-500/30 text-rose-400 animate-pulse"
                              : "bg-teal-500/10 border border-teal-555 text-teal-400 hover:bg-teal-550/20"
                          }`}
                        >
                          <Volume2 className="w-3 h-3" />
                          {speakingMsgId === "drug-res" ? "Detener" : "Escuchar Lector"}
                        </button>
                      </div>
                      <div className="text-xs text-slate-300 space-y-2 leading-relaxed whitespace-pre-line prose-invert">
                        {drugAnalysisResult}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* PANEL B: General Clinical Disease Chatbot */}
            {assistantTab === "clinico" && (
              <div className="flex-1 flex flex-col justify-between h-[520px]">
                <div className="space-y-4">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-[10px] bg-slate-800 border border-slate-700 text-slate-350 font-bold px-2.5 py-1 rounded-md uppercase tracking-wide">
                      Dr. MediChat Asistente
                    </span>
                    <span className="text-[9px] text-emerald-450 font-bold uppercase animate-pulse">Online</span>
                  </div>

                  {/* Message logging window */}
                  <div className="h-96 overflow-y-auto space-y-3.5 pr-2 text-xs">
                    {medicalChat.map((msg) => {
                      const isAi = msg.sender === "ai";
                      const isDanger = msg.text.includes("🚨") || msg.text.toLowerCase().includes("emergencia");
                      return (
                        <div 
                          key={msg.id} 
                          className={`p-3 rounded-2xl max-w-[95%] leading-relaxed ${
                            isAi 
                              ? isDanger 
                                ? "bg-rose-950/40 border border-rose-500/40 text-slate-200"
                                : "bg-slate-950/80 border border-slate-850 text-slate-300" 
                              : "bg-teal-500/10 border border-teal-500/20 text-slate-100 ml-auto"
                          }`}
                        >
                          <div className="flex items-center justify-between text-[8px] text-slate-505 font-bold mb-1 uppercase">
                            <span>{isAi ? "Dr. MediChat" : "Paciente (Tú)"}</span>
                            <div className="flex items-center gap-1.5">
                              {isAi && (
                                <button
                                  type="button"
                                  onClick={() => speakText(msg.text, msg.id)}
                                  className={`rounded-md px-1 py-0.5 text-[8px] tracking-wide font-bold uppercase transition flex items-center gap-1 ${
                                    speakingMsgId === msg.id
                                      ? "bg-rose-500/10 text-rose-400 animate-pulse border border-rose-500/25"
                                      : "bg-teal-500/10 text-teal-400 hover:bg-teal-500/20 border border-teal-500/25"
                                  }`}
                                  title={speakingMsgId === msg.id ? "Detener voz" : "Escuchar respuesta"}
                                >
                                  <Volume2 className="w-2.5 h-2.5" />
                                  {speakingMsgId === msg.id ? "Detener" : "Escuchar"}
                                </button>
                              )}
                              <span>{new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                            </div>
                          </div>
                          <p className="whitespace-pre-line">{msg.text}</p>
                        </div>
                      );
                    })}
                    {isMedicalChatLoading && (
                      <div className="p-3 bg-slate-900 border border-slate-850 rounded-2xl flex items-center gap-2">
                        <span className="h-2 w-2 bg-teal-400 rounded-full animate-bounce"></span>
                        <span className="h-2 w-2 bg-teal-400 rounded-full animate-bounce delay-100"></span>
                        <span className="h-2 w-2 bg-teal-400 rounded-full animate-bounce delay-200"></span>
                        <span className="text-[10px] text-slate-500 uppercase font-bold">Analizando sintomatología...</span>
                      </div>
                    )}
                  </div>
                </div>

                <form onSubmit={handleSendMedicalMessage} className="mt-4 pt-2 border-t border-slate-805 flex flex-col gap-2">
                  {isRecordingVoice && activeSpeechTab === "clinico" && (
                    <div className="p-2 bg-rose-950/20 border border-rose-500/20 rounded-xl flex items-center justify-between text-[9px] text-rose-350">
                      <span className="animate-pulse flex items-center gap-1">
                        <span className="h-1.5 w-1.5 bg-rose-450 rounded-full"></span>
                        Grabando... Tu voz se transcribirá abajo y podrás editarla libremente
                      </span>
                      <span className="font-mono font-bold">{formatSecs(voiceTimer)}s</span>
                    </div>
                  )}
                  <div className="flex gap-2 relative items-center">
                    <input
                      type="text"
                      placeholder="Escribe tu duda o habla con el micrófono..."
                      value={medicalMessage}
                      onChange={(e) => setMedicalMessage(e.target.value)}
                      className="flex-1 bg-slate-950 border border-slate-800 rounded-xl pl-3 pr-10 py-2.5 text-xs text-slate-200 focus:outline-none focus:border-slate-705 focus:ring-1 focus:ring-slate-705"
                    />
                    <button
                      type="button"
                      onClick={() => handleToggleVoiceRecordUnified("clinico")}
                      className={`absolute right-12 p-1.5 rounded-lg transition-all ${
                        isRecordingVoice && activeSpeechTab === "clinico"
                          ? "bg-rose-500 text-white animate-pulse"
                          : "text-teal-400 hover:bg-slate-905"
                      }`}
                      title={isRecordingVoice && activeSpeechTab === "clinico" ? "Detener grabación" : "Grabar por voz"}
                    >
                      {isRecordingVoice && activeSpeechTab === "clinico" ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                    </button>
                    <button
                      type="submit"
                      className="p-2.5 bg-teal-500 hover:bg-teal-400 text-slate-950 rounded-xl transition cursor-pointer"
                    >
                      <Send className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </form>
              </div>
            )}

            {/* PANEL C: Psychological Emotional Support Chatbot */}
            {assistantTab === "psicologia" && (
              <div className="flex-1 flex flex-col justify-between h-[520px]">
                <div className="space-y-4">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                    <span className="text-[10px] bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 font-bold px-2.5 py-1 rounded-md uppercase tracking-wider">
                      Dra. Sofía • Psicoterapeuta
                    </span>
                    <span className="text-[9px] text-indigo-400 font-bold uppercase font-mono tracking-widest bg-slate-800 px-2 py-0.5 rounded">Terapia de Voz</span>
                  </div>

                  {/* Warning label info */}
                  <div className="p-2 bg-indigo-950/25 border border-indigo-500/15 rounded-xl text-[10px] text-indigo-300 flex items-start gap-1.5">
                    <Info className="w-3.5 h-3.5 text-indigo-400 shrink-0 mt-0.5" />
                    <p className="leading-normal font-sans">
                      Sofía utiliza tus registros diarios de estado de ánimo ({moodLogs[0]?.mood || "No reportado"}/10) para personalizar el soporte emocional inmediato.
                    </p>
                  </div>

                  {/* Message logs */}
                  <div className="h-80 overflow-y-auto space-y-3 pr-1 text-xs">
                    {psyChat.map((msg) => {
                      const isAi = msg.sender === "ai";
                      return (
                        <div 
                          key={msg.id} 
                          className={`p-3 rounded-2xl max-w-[95%] leading-relaxed ${
                            isAi 
                              ? "bg-slate-950/80 border border-indigo-950/40 text-slate-350" 
                              : "bg-indigo-500/10 border border-indigo-500/20 text-slate-100 ml-auto"
                          }`}
                        >
                          <div className="flex items-center justify-between text-[8px] text-indigo-450 font-bold mb-1 uppercase tracking-wider">
                            <span>{isAi ? "Sofía" : "Tú"}</span>
                            <div className="flex items-center gap-1.5">
                              {isAi && (
                                <button
                                  type="button"
                                  onClick={() => speakText(msg.text, msg.id)}
                                  className={`rounded-md px-1 py-0.5 text-[8px] tracking-wide font-bold uppercase transition flex items-center gap-1 ${
                                    speakingMsgId === msg.id
                                      ? "bg-rose-500/10 text-rose-400 animate-pulse border border-rose-500/20"
                                      : "bg-indigo-500/10 text-indigo-300 hover:bg-indigo-505/20 border border-indigo-500/20"
                                  }`}
                                  title={speakingMsgId === msg.id ? "Detener audio" : "Escuchar respuesta"}
                                >
                                  <Volume2 className="w-2.5 h-2.5" />
                                  {speakingMsgId === msg.id ? "Detener" : "Escuchar"}
                                </button>
                              )}
                              <span>{new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                            </div>
                          </div>
                          <p className="whitespace-pre-line">{msg.text}</p>
                        </div>
                      );
                    })}
                    {isPsyChatLoading && (
                      <div className="p-3 bg-slate-900 border border-indigo-950/20 rounded-2xl flex items-center gap-2">
                        <span className="h-1.5 w-1.5 bg-indigo-400 rounded-full animate-bounce"></span>
                        <span className="h-1.5 w-1.5 bg-indigo-400 rounded-full animate-bounce delay-100"></span>
                        <span className="h-1.5 w-1.5 bg-indigo-400 rounded-full animate-bounce delay-200"></span>
                        <span className="text-[10px] text-indigo-400 uppercase font-bold">Escuchando con empatía...</span>
                      </div>
                    )}
                  </div>
                </div>

                <form onSubmit={handleSendPsyMessage} className="mt-4 pt-2 border-t border-slate-805 flex flex-col gap-2">
                  {isRecordingVoice && activeSpeechTab === "psicologia" && (
                    <div className="p-2 bg-rose-950/20 border border-rose-500/20 rounded-xl flex items-center justify-between text-[9px] text-rose-350">
                      <span className="animate-pulse flex items-center gap-1">
                        <span className="h-1.5 w-1.5 bg-rose-455 rounded-full"></span>
                        Terapia de voz activa... Puedes corregir las palabras por texto en el cuadro
                      </span>
                      <span className="font-mono font-bold">{formatSecs(voiceTimer)}s</span>
                    </div>
                  )}
                  <div className="flex gap-2 relative items-center">
                    <input
                      type="text"
                      placeholder="Háblale a Sofía o escribe tus sentimientos..."
                      value={psyMessage}
                      onChange={(e) => setPsyMessage(e.target.value)}
                      className="flex-1 bg-slate-950 border border-slate-800 rounded-xl pl-3 pr-10 py-2.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-700/80 focus:ring-1 focus:ring-indigo-700/80"
                    />
                    <button
                      type="button"
                      onClick={() => handleToggleVoiceRecordUnified("psicologia")}
                      className={`absolute right-12 p-1.5 rounded-lg transition-all ${
                        isRecordingVoice && activeSpeechTab === "psicologia"
                          ? "bg-rose-500 text-white animate-pulse"
                          : "text-indigo-455 hover:bg-slate-905"
                      }`}
                      title={isRecordingVoice && activeSpeechTab === "psicologia" ? "Detener grabación" : "Grabar sentimientos por voz"}
                    >
                      {isRecordingVoice && activeSpeechTab === "psicologia" ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                    </button>
                    <button
                      type="submit"
                      className="p-2.5 bg-indigo-500 text-white rounded-xl hover:bg-indigo-450 transition cursor-pointer"
                    >
                      <Send className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </form>
              </div>
            )}

          </div>

        </section>

        {/* Column 2 & 3: Central Dashboard & Live metrics components (Width 2/4) */}
        <section className="xl:col-span-2 space-y-6">
          
          {/* Main Module Tab switches */}
          <div className="flex items-center justify-between bg-slate-900/40 border border-slate-800 rounded-2xl p-2">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setActiveTab("inicio")}
                className={`px-4 py-2 rounded-xl text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
                  activeTab === "inicio" 
                    ? "bg-slate-850 text-teal-400 border border-slate-800 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Panel de Monitoreo
              </button>
              <button
                onClick={() => setActiveTab("historial")}
                className={`px-4 py-2 rounded-xl text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
                  activeTab === "historial" 
                    ? "bg-slate-850 text-teal-400 border border-slate-800 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Historial de Consultas ({consultationHistory.length})
              </button>
              <button
                onClick={() => setActiveTab("ajustes")}
                className={`px-4 py-2 rounded-xl text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
                  activeTab === "ajustes" 
                    ? "bg-slate-850 text-teal-400 border border-slate-800 shadow-md" 
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Ajustes Médicos
              </button>
            </div>

            <div className="text-[10px] text-slate-400 font-bold bg-teal-500/10 text-teal-400 px-3 py-1 rounded-full border border-teal-500/20">
              Cifrado de Extremo a Extremo
            </div>
          </div>

          {/* RENDERING DYNAMIC MODULAR TABS */}
          {activeTab === "inicio" && (
            <DashboardView
              wearable={wearable}
              reminders={reminders}
              clinical={clinical}
              moodLogs={moodLogs}
              onAddBP={handleAddBP}
              onAddMood={handleAddMood}
              onAutoFetchClinical={handleAutoFetchClinical}
              onToggleReminder={handleToggleReminder}
              onDeleteReminder={handleDeleteReminder}
              onAddReminder={handleAddReminder}
              isFetchingClinical={isFetchingClinical}
              alertMessage={clinicalAlert}
              onClearAlert={() => setClinicalAlert(null)}
            />
          )}

          {activeTab === "historial" && (
            <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6 space-y-6">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <div>
                  <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wider">Historial de Consultas Realizadas</h3>
                  <p className="text-xs text-slate-400 mt-1">Registros interactivos salvaguardados en el servidor en tiempo real</p>
                </div>
                
                <button
                  onClick={handleClearHistory}
                  className="px-3 py-1.5 bg-rose-500/10 hover:bg-rose-500/25 border border-rose-500/20 text-rose-400 text-xs font-bold rounded-xl transition cursor-pointer"
                >
                  Limpiar Todo
                </button>
              </div>

              {consultationHistory.length === 0 ? (
                <div className="text-center py-12 text-slate-500 text-xs italic">
                  No se han registrado consultas ni análisis médicos en este ciclo de sesión activa.
                </div>
              ) : (
                <div className="space-y-4 max-h-[500px] overflow-y-auto pr-2">
                  {consultationHistory.map((item) => (
                    <div key={item.id} className="p-4 bg-slate-950/60 border border-slate-800 rounded-2xl space-y-2">
                      <div className="flex items-center justify-between border-b border-slate-850 pb-2 flex-wrap gap-2 text-[10px]">
                        <span className="font-bold text-teal-400 uppercase font-mono tracking-wider">{item.type}</span>
                        <div className="flex items-center gap-2">
                          {item.hasImage && <span className="bg-amber-500/10 border border-amber-500/20 text-amber-400 px-2 py-0.5 rounded font-bold uppercase">Con Imagen</span>}
                          <span className="text-slate-500 font-mono font-bold">{item.date}</span>
                        </div>
                      </div>

                      <div className="space-y-1.5 text-xs">
                        <strong className="text-slate-300 block italic">Enviado: "{item.query}"</strong>
                        <div className="p-3 bg-slate-900/50 border border-slate-850 rounded-xl leading-relaxed text-slate-300 prose-invert whitespace-pre-wrap font-mono text-[11px]">
                          {item.response}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === "ajustes" && (
            <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6 space-y-6">
              <div>
                <h3 className="font-bold text-slate-200 text-md uppercase tracking-wide">Configuración e Integraciones de Salud</h3>
                <p className="text-xs text-slate-400 mt-1">Conecta tus dispositivos biosensibles de forma robusta e inteligente</p>
              </div>

              <div className="space-y-4">
                {/* Simulated key status check card info */}
                <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl flex items-center justify-between gap-4">
                  <div className="space-y-1">
                    <strong className="text-xs font-semibold text-slate-200 block">Estatus de integración clínica</strong>
                    <p className="text-xs text-slate-500">
                      {runtimeMode === "direct"
                        ? "El empaquetado Android consulta directamente el backend clínico configurado en Ajustes."
                        : "El cliente web usa el servidor Express de android_app como proxy hacia el backend clínico."}
                    </p>
                  </div>
                  <span className={`px-3 py-1.5 rounded-xl text-xs font-bold border ${
                    hasGeminiKey 
                      ? "bg-teal-500/10 text-teal-400 border-teal-500/20 animate-pulse" 
                      : "bg-amber-500/10 text-amber-300 border-amber-500/20"
                  }`}>
                    {apiChecking
                      ? "Comprobando..."
                      : hasGeminiKey
                        ? runtimeMode === "direct"
                          ? "Backend configurado"
                          : "Proxy activo"
                        : "Configuración pendiente"}
                  </span>
                </div>

                <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl space-y-4">
                  <div className="space-y-1">
                    <strong className="text-xs font-semibold text-slate-200 block">Configuración para empaquetado Android</strong>
                    <p className="text-xs text-slate-500">
                      Define aquí la URL del backend que usará el APK/WebView. En modo web proxy estos datos se guardan para el empaquetado nativo posterior.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 gap-3">
                    <label className="space-y-1">
                      <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">URL del backend</span>
                      <input
                        type="url"
                        value={backendUrlInput}
                        onChange={(e) => setBackendUrlInput(e.target.value)}
                        placeholder="http://192.168.1.50:8000"
                        className="w-full rounded-2xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-teal-500"
                      />
                    </label>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <label className="space-y-1">
                        <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Device ID</span>
                        <input
                          type="text"
                          value={deviceIdInput}
                          onChange={(e) => setDeviceIdInput(e.target.value)}
                          className="w-full rounded-2xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-teal-500"
                        />
                      </label>

                      <label className="space-y-1">
                        <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Idioma</span>
                        <input
                          type="text"
                          value={languageInput}
                          onChange={(e) => setLanguageInput(e.target.value)}
                          className="w-full rounded-2xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-teal-500"
                        />
                      </label>
                    </div>
                  </div>

                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                    <div className="text-[11px] text-slate-500">
                      Modo actual: <span className="font-semibold text-slate-300">{runtimeMode === "direct" ? "Android nativo directo a backend" : "Web con proxy Express"}</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleSaveRuntimeSettings}
                      className="rounded-2xl bg-teal-500 px-4 py-3 text-xs font-bold uppercase tracking-wide text-slate-950 transition hover:bg-teal-400"
                    >
                      Guardar configuración
                    </button>
                  </div>

                  {settingsNotice && (
                    <div className="rounded-2xl border border-teal-500/20 bg-teal-500/10 px-4 py-3 text-xs text-teal-200">
                      {settingsNotice}
                    </div>
                  )}
                </div>

                {/* Dispositivos Wearable simulated connect block */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl space-y-2">
                    <strong className="text-xs text-slate-200 block">Apple Watch / Fitbit Integration</strong>
                    <p className="text-[11px] text-slate-500">Adquiere datos de telemetría de pasos y sueño constantemente durante el transcurso diario.</p>
                    <span className="inline-block text-[10px] text-emerald-450 font-bold bg-emerald-500/10 border border-emerald-500/20 px-2.5 py-1 rounded-lg">ACTIVO Y SINCRONIZADO</span>
                  </div>

                  <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl space-y-2">
                    <strong className="text-xs text-slate-200 block">Espectrofotómetro Oxímetro</strong>
                    <p className="text-[11px] text-slate-500">Supervisión constante de nivel SpO2 en sangre para alertar en caso de ahogamientos.</p>
                    <span className="inline-block text-[10px] text-teal-450 font-bold bg-teal-500/10 border border-teal-500/20 px-2.5 py-1 rounded-lg">ACTIVO Y SINCRONIZADO</span>
                  </div>
                </div>

                <div className="p-4 bg-slate-950 border border-slate-800 rounded-2xl space-y-2">
                  <h4 className="text-xs font-bold text-slate-300">Responsabilidad Clínica y Aviso Legal</h4>
                  <p className="text-[10px] text-slate-400 leading-normal">
                    Los datos de salud mostrados en esta plataforma sirven meramente a título preventivo y como apoyo informativo, asimilando datos de telemetría e informes automáticos. No representan un diagnóstico clínico concluyente ni sustituyen bajo ningún concepto la opinión facultativa calificada en consulta presencial.
                  </p>
                </div>
              </div>
            </div>
          )}

        </section>

        {/* Column 4: Remote Pro Care & Video Consultations (Width 1/4) */}
        <section className="xl:col-span-1 space-y-6 self-stretch">
          
          {/* Card: Pro Video Call Doctor Trigger */}
          <div className="bg-gradient-to-br from-emerald-950/40 to-slate-950 border border-emerald-500/20 rounded-3xl p-5 space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-full border-2 border-emerald-500 p-0.5 shadow-lg shadow-emerald-500/5 overflow-hidden">
                <img 
                  src="https://ui-avatars.com/api/?name=Elena+Vance&background=10B981&color=fff" 
                  className="rounded-full w-full h-full object-cover" 
                  alt="Doctor" 
                />
              </div>
              <div>
                <div className="text-xs text-slate-400 uppercase tracking-widest font-bold">Profesional Autorizado</div>
                <div className="text-sm font-bold text-slate-200">Dra. Elena Vance</div>
                <div className="text-[10px] text-emerald-400 font-bold uppercase flex items-center gap-1 mt-0.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                  Cardióloga • En línea
                </div>
              </div>
            </div>

            <p className="text-xs text-slate-300 leading-normal">
              Conéctate por videoconferencia clínica de extremo a extremo en tiempo real para evaluar telemetría o ajustar dosificación con médicos profesionales colegiados.
            </p>

            <button
              onClick={triggerDoctorVideoCall}
              className="w-full py-3.5 bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold rounded-2xl text-xs flex items-center justify-center gap-2 transition duration-200 select-none shadow-lg cursor-pointer"
            >
              <Video className="w-4 h-4" />
              Suscitar Video Consulta
            </button>
          </div>

          {/* Quick Health Status Gauge indicators */}
          <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-5 space-y-4">
            <h4 className="text-sm font-bold text-slate-200 uppercase tracking-wider">Monitoreo Constante Wearable</h4>
            
            <div className="space-y-3">
              
              {/* O2 check */}
              <div className="p-3 bg-slate-950/60 rounded-2xl border border-slate-850 flex items-center justify-between">
                <div>
                  <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block">Oxígeno Sangre SpO2</span>
                  <span className="text-xl font-bold font-mono text-cyan-400">98%</span>
                </div>
                <span className="text-[9px] bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 rounded-md px-2 py-0.5 font-bold uppercase">Excelente</span>
              </div>

              {/* Stress metric */}
              <div className="p-3 bg-slate-950/60 rounded-2xl border border-slate-850 flex items-center justify-between">
                <div>
                  <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block">Nivel de Estrés Estimado</span>
                  <span className="text-xl font-bold font-mono text-indigo-400">Bajo</span>
                </div>
                <span className="text-[9px] bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 rounded-md px-2 py-0.5 font-bold uppercase">Estable</span>
              </div>

              {/* Temp pulse */}
              <div className="p-3 bg-slate-950/60 rounded-2xl border border-slate-850 flex items-center justify-between">
                <div>
                  <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block">Temperatura Basal</span>
                  <span className="text-xl font-bold font-mono text-amber-400">36.6 ºC</span>
                </div>
                <span className="text-[9px] bg-amber-500/10 text-amber-400 border border-amber-500/20 rounded-md px-2 py-0.5 font-bold uppercase">Normal</span>
              </div>

            </div>
          </div>

          {/* Connected help notes */}
          <div className="p-4 bg-slate-900/20 border border-slate-80 border-slate-800 rounded-3xl text-center">
            <ShieldAlert className="w-5 h-5 text-teal-400 mx-auto mb-2" />
            <span className="text-[10px] font-bold text-slate-350 uppercase tracking-wider block mb-1">Cifrado Militar HL7</span>
            <p className="text-[9.5px] text-slate-500 leading-normal">
              Cumplimos estrictamente con normativas internacionales de protección de datos de pacientes HIPAA y GDPR. Sus datos moleculares y personales están blindados.
            </p>
          </div>

        </section>

      </main>

      {/* Floating Interactive Video Consultation Box Modal */}
      {showVideoCall && (
        <div className="fixed inset-0 bg-slate-950/90 backdrop-blur-md flex items-center justify-center p-4 z-50">
          <div className="bg-slate-900 border-2 border-slate-800 rounded-3xl overflow-hidden max-w-2xl w-full shadow-2xl relative flex flex-col justify-between min-h-[500px]">
            
            {/* Top Bar Area */}
            <div className="p-4 bg-slate-950/80 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-rose-500 animate-pulse"></span>
                <span className="text-xs font-bold text-slate-300 uppercase tracking-wider">Video Consulta Cifrada De Extremo a Extremo</span>
              </div>
              <span className="text-xs bg-slate-800 text-slate-300 px-3 py-1 rounded-xl font-mono font-bold">
                {formatSecs(callTimer)}
              </span>
            </div>

            {/* Simulated Live Call Window Layout */}
            <div className="flex-1 bg-slate-950 relative flex items-center justify-center overflow-hidden min-h-[300px]">
              
              {videoCallStatus === "llamando" ? (
                <div className="text-center space-y-4">
                  <div className="w-16 h-16 bg-slate-900 border border-slate-800 rounded-full flex items-center justify-center mx-auto text-emerald-400 animate-pulse">
                    <Phone className="w-6 h-6 animate-bounce" />
                  </div>
                  <div>
                    <strong className="text-slate-100 block text-md">Llamando a Dra. Elena Vance...</strong>
                    <span className="text-xs text-slate-400 block mt-1">Conectando canales de audio, video y telemetría...</span>
                  </div>
                </div>
              ) : videoCallStatus === "conectado" ? (
                <div className="w-full h-full relative grid grid-cols-1 md:grid-cols-2">
                  
                  {/* Doctor Screen Frame */}
                  <div className="relative bg-slate-900 overflow-hidden flex flex-col justify-end p-4 border-r border-slate-800">
                    {/* Simulated stream video loop background */}
                    <div className="absolute inset-0 bg-slate-900 flex flex-col items-center justify-center p-4 text-center">
                      <div className="w-20 h-20 bg-slate-800 rounded-2xl border border-slate-700 flex items-center justify-center text-emerald-400 mb-2 relative">
                        <UserRoundCheck className="w-10 h-10 animate-pulse" />
                      </div>
                      <span className="text-xs text-teal-400 font-bold uppercase tracking-widest animate-pulse">Servidor WebRTC Conectado</span>
                      <p className="text-[10px] text-slate-400 mt-1 max-w-[200px]">Señal de vídeo cifrada entrante fluida</p>
                    </div>

                    <div className="relative z-10 bg-slate-950/80 p-3 rounded-xl border border-slate-800/60 mt-auto">
                      <span className="text-[9px] uppercase tracking-widest font-bold text-emerald-400 block">Canal Directo Activo</span>
                      <strong className="text-xs text-slate-100 block">Dra. Elena Vance (Cardióloga)</strong>
                    </div>
                  </div>

                  {/* Patient Local Stream Frame */}
                  <div className="relative bg-slate-900 flex flex-col justify-between p-4">
                    
                    <div className="absolute inset-0 bg-slate-950 flex flex-col items-center justify-center p-4 text-center">
                      {/* Standard camera capture or elegant fallback visualizer */}
                      <video 
                        ref={myVideoRef} 
                        autoPlay 
                        playsInline 
                        muted 
                        className="absolute inset-0 w-full h-full object-cover scale-x-[-1]"
                      />
                      
                      {/* Beautiful simulated loop fallback */}
                      <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/80 p-2 text-slate-500">
                        <Video className="w-8 h-8 text-teal-400 animate-pulse mb-1" />
                        <span className="text-[9px] text-slate-400 uppercase tracking-widest font-bold font-mono">Vista del Paciente (Tú)</span>
                      </div>
                    </div>

                    {/* Overlay: ECG Live Smartwatch Stream */}
                    <div className="relative z-10 mt-auto bg-slate-950/90 p-3 rounded-2xl border border-slate-800">
                      <div className="flex items-center justify-between text-[9px] font-bold text-slate-400 mb-1.5 uppercase">
                        <span className="flex items-center gap-1">
                          <span className="h-1.5 w-1.5 rounded-full bg-teal-400 animate-pulse"></span>
                          Estadística Vital del SmartWatch
                        </span>
                        <span className="text-teal-400 font-mono">72 Lpm</span>
                      </div>
                      
                      {/* Waveform Canvas */}
                      <canvas 
                        ref={ecgCanvasRef} 
                        width={280} 
                        height={70} 
                        className="w-full bg-slate-950 border border-slate-850 rounded-lg"
                      />
                    </div>
                  </div>

                </div>
              ) : (
                <div className="text-center space-y-2">
                  <div className="w-12 h-12 bg-rose-500/10 rounded-full flex items-center justify-center mx-auto text-rose-500">
                    <PhoneOff className="w-5 h-5" />
                  </div>
                  <strong className="text-slate-200 block">Consulta Finalizada Correctamente</strong>
                  <span className="text-xs text-slate-500">El reporte clínico digital ha sido archivado...</span>
                </div>
              )}

            </div>

            {/* Bottom Controls Bar */}
            <div className="p-4 bg-slate-950 border-t border-slate-800 flex items-center justify-between flex-wrap gap-4">
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setDoctorMuted(!doctorMuted)}
                  className={`p-2.5 rounded-xl border font-bold text-xs flex items-center gap-1.5 cursor-pointer transition ${
                    doctorMuted 
                      ? "bg-rose-500/10 text-rose-400 border-rose-500/20" 
                      : "bg-slate-900 border-slate-800 text-slate-350 hover:bg-slate-800"
                  }`}
                >
                  <Volume2 className="w-4 h-4" />
                  {doctorMuted ? "Silenciado" : "Silenciar Audio"}
                </button>
                <button
                  type="button"
                  onClick={() => setDoctorCameraOn(!doctorCameraOn)}
                  className={`p-2.5 rounded-xl border font-bold text-xs flex items-center gap-1.5 cursor-pointer transition ${
                    !doctorCameraOn 
                      ? "bg-rose-500/10 text-rose-400 border-rose-500/20" 
                      : "bg-slate-900 border-slate-800 text-slate-350 hover:bg-slate-800"
                  }`}
                >
                  <Video className="w-4 h-4" />
                  {doctorCameraOn ? "Apagar Cámara" : "Encender Cámara"}
                </button>
              </div>

              <button
                type="button"
                onClick={hangUpDoctorCall}
                className="py-2.5 px-6 bg-rose-500 hover:bg-rose-400 text-white font-bold rounded-xl text-xs flex items-center gap-2 cursor-pointer shadow-lg active:scale-95 transition"
              >
                <PhoneOff className="w-4 h-4" />
                Finalizar Consulta
              </button>
            </div>

          </div>
        </div>
      )}

      {/* Elegant Bottom Action Bar - Reference Home and states menu styling */}
      <footer className="px-6 py-4 bg-slate-900/60 backdrop-blur-xl border-t border-slate-800/80 flex justify-center gap-12 text-slate-400 z-10">
        <button 
          onClick={() => { setActiveTab("inicio"); window.scrollTo({ top: 0, behavior: "smooth" }); }}
          className={`flex flex-col items-center gap-1 transition ${activeTab === "inicio" ? "text-teal-400" : "text-slate-500 hover:text-slate-300"}`}
        >
          <Activity className="w-5 h-5" />
          <span className="text-[9px] font-bold uppercase tracking-wider">Inicio</span>
        </button>
        <button 
          onClick={() => { setActiveTab("historial"); window.scrollTo({ top: 0, behavior: "smooth" }); }}
          className={`flex flex-col items-center gap-1 transition ${activeTab === "historial" ? "text-teal-400" : "text-slate-500 hover:text-slate-300"}`}
        >
          <FileText className="w-5 h-5" />
          <span className="text-[9px] font-bold uppercase tracking-wider">Historial</span>
        </button>
        <button 
          onClick={() => { setActiveTab("ajustes"); window.scrollTo({ top: 0, behavior: "smooth" }); }}
          className={`flex flex-col items-center gap-1 transition ${activeTab === "ajustes" ? "text-teal-400" : "text-slate-500 hover:text-slate-300"}`}
        >
          <Settings className="w-5 h-5" />
          <span className="text-[9px] font-bold uppercase tracking-wider">Ajustes</span>
        </button>
      </footer>

    </div>
  );
}
