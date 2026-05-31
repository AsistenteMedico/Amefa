import React, { useState } from "react";
import { 
  Activity, Check, Heart, ShieldAlert, Plus, Trash2,
  RefreshCw, Smile, Calendar, CloudLightning, FileText, Award, Layers 
} from "lucide-react";
import { WearableStats, MedicationReminder, ClinicalResult, MoodLog } from "../types";

interface DashboardViewProps {
  wearable: WearableStats;
  reminders: MedicationReminder[];
  clinical: ClinicalResult[];
  moodLogs: MoodLog[];
  onAddBP: (systolic: number, diastolic: number, pulse: number) => void;
  onAddMood: (mood: string, level: number, notes: string) => void;
  onAutoFetchClinical: () => void;
  onToggleReminder: (id: string) => void;
  onDeleteReminder?: (id: string) => void;
  onAddReminder?: (name: string, dosage: string, time: string, notes: string) => void;
  isFetchingClinical: boolean;
  alertMessage: string | null;
  onClearAlert: () => void;
}

export default function DashboardView({
  wearable,
  reminders,
  clinical,
  moodLogs,
  onAddBP,
  onAddMood,
  onAutoFetchClinical,
  onToggleReminder,
  onDeleteReminder,
  onAddReminder,
  isFetchingClinical,
  alertMessage,
  onClearAlert,
}: DashboardViewProps) {
  // Blood Pressure Form States
  const [systolic, setSystolic] = useState("120");
  const [diastolic, setDiastolic] = useState("80");
  const [pulse, setPulse] = useState("72");
  const [showBpModal, setShowBpModal] = useState(false);

  // Quick Mood States
  const [selectedMood, setSelectedMood] = useState("Bien");
  const [moodLevel, setMoodLevel] = useState(7);
  const [moodNotes, setMoodNotes] = useState("");
  const [moodSuccess, setMoodSuccess] = useState(false);

  // New Reminder Form States
  const [remName, setRemName] = useState("");
  const [remDosage, setRemDosage] = useState("");
  const [remTime, setRemTime] = useState("08:00");
  const [remNotes, setRemNotes] = useState("");
  const [showAddRemModal, setShowAddRemModal] = useState(false);

  const handleBpSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const sysNum = parseInt(systolic);
    const diaNum = parseInt(diastolic);
    const prNum = parseInt(pulse);
    if (!isNaN(sysNum) && !isNaN(diaNum)) {
      onAddBP(sysNum, diaNum, prNum);
      setShowBpModal(false);
    }
  };

  const handleMoodSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onAddMood(selectedMood, moodLevel, moodNotes);
    setMoodNotes("");
    setMoodSuccess(true);
    setTimeout(() => setMoodSuccess(false), 3000);
  };

  const handleAddReminderSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (remName && onAddReminder) {
      onAddReminder(remName, remDosage || "1 toma", remTime, remNotes);
      setRemName("");
      setRemDosage("");
      setRemTime("08:00");
      setRemNotes("");
      setShowAddRemModal(false);
    }
  };

  const getMoodEmoji = (mood: string) => {
    switch (mood) {
      case "Optimista": return "🌟";
      case "Bien": return "😊";
      case "Tranquilo": return "🧘";
      case "Cansado": return "🥱";
      case "Estresado": return "🏃";
      case "Ansioso": return "😰";
      case "Triste": return "😢";
      default: return "😌";
    }
  };

  const getStatusBadgeClass = (status: string) => {
    switch (status) {
      case "NORMAL":
        return "bg-emerald-500/10 text-emerald-400 border-emerald-500/20";
      case "ALTERADO":
        return "bg-amber-500/10 text-amber-400 border-amber-500/20";
      case "CRÍTICO":
        return "bg-rose-500/25 text-rose-400 border-rose-500/40 font-bold animate-pulse";
      default:
        return "bg-slate-800 text-slate-300 border-slate-700";
    }
  };

  return (
    <div className="space-y-6">
      {/* AI ALERT BANNER - Clinical Sync Update Results */}
      {alertMessage && (
        <div className="p-4 bg-teal-950/40 border border-teal-500/30 rounded-2xl relative flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="p-2 bg-teal-500/10 rounded-xl text-teal-400 mt-1">
              <CloudLightning className="w-5 h-5" />
            </span>
            <div>
              <h4 className="font-bold text-teal-400 text-sm flex items-center gap-2">
                Recomendaciones Ajustadas Automáticamente
                <span className="text-[10px] bg-teal-500/20 text-teal-300 px-2.5 py-0.5 rounded-full font-bold uppercase tracking-wider">Historial Clínico Actualizado</span>
              </h4>
              <p className="text-xs text-slate-300 mt-1.5 leading-relaxed">{alertMessage}</p>
            </div>
          </div>
          <button 
            onClick={onClearAlert}
            className="text-xs font-bold uppercase text-slate-950 bg-teal-400 hover:bg-teal-300 px-4 py-2 rounded-xl transition duration-200 self-end md:self-center cursor-pointer shadow-md"
          >
            Entendido
          </button>
        </div>
      )}

      {/* Hero Welcome banner with sync */}
      <div className="relative p-6 bg-gradient-to-br from-slate-900 to-slate-950 border border-slate-800 rounded-3xl overflow-hidden shadow-xl">
        <div className="absolute top-0 right-0 w-80 h-80 bg-teal-500/5 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-1">
            <h2 className="text-2xl font-bold text-slate-100 flex items-center gap-2 font-sans tracking-tight">
              Monitor de Salud Preventiva
              <span className="text-xs bg-slate-800 text-teal-400 border border-slate-700 font-bold px-2 py-0.5 rounded-md">Smart-Sync Activo</span>
            </h2>
            <p className="text-slate-400 text-xs max-w-xl leading-relaxed">
              Descarga resultados de laboratorio automáticamente de forma cifrada. Nuestro firmware ajustará las recomendaciones de dosis y rutinas físicas en base a telemetría constante.
            </p>
          </div>
          
          <button
            onClick={onAutoFetchClinical}
            disabled={isFetchingClinical}
            className="flex items-center justify-center gap-2 px-5 py-3.5 bg-teal-500 hover:bg-teal-400 active:scale-95 text-slate-950 font-bold rounded-2xl shadow-lg transition duration-200 disabled:opacity-55 disabled:cursor-not-allowed cursor-pointer"
            id="btn-sync-clinical"
          >
            <RefreshCw className={`w-4 h-4 ${isFetchingClinical ? "animate-spin" : ""}`} />
            {isFetchingClinical ? "Sincronizando Expediente..." : "Sincronizar Datos Clínicos"}
          </button>
        </div>
      </div>

      {/* Grid containing 4 Vital Telemetry trackers */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        
        {/* Vital 1: Ritmo Cardíaco */}
        <div className="p-5 bg-slate-900/50 border border-slate-800 rounded-3xl flex items-center justify-between hover:border-slate-700/60 transition duration-200">
          <div className="space-y-1.5">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block">Ritmo Cardíaco</span>
            <div className="flex items-baseline gap-1">
              <span className="text-3xl font-bold text-slate-100 font-mono tracking-tight">
                {wearable.heartRateHistory[wearable.heartRateHistory.length - 1]?.hr || 74}
              </span>
              <span className="text-xs font-bold text-slate-400 uppercase">Lpm</span>
            </div>
            <p className="text-[10px] text-teal-400 font-medium flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-teal-400 animate-pulse"></span>
              S9 Smartwatch online
            </p>
          </div>
          <div className="p-3 bg-slate-800/80 rounded-2xl border border-slate-700">
            <Heart className="w-5 h-5 text-rose-400 animate-pulse" />
          </div>
        </div>

        {/* Vital 2: Presión Arterial */}
        <div className="p-5 bg-slate-900/50 border border-slate-800 rounded-3xl flex items-center justify-between hover:border-slate-700/60 transition duration-200">
          <div className="space-y-1.5">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block">Presión Arterial</span>
            <div className="flex items-baseline gap-1">
              <span className="text-3xl font-bold text-slate-100 font-mono tracking-tight">
                {wearable.bloodPressureHistory[wearable.bloodPressureHistory.length - 1]?.systolic || 120}/{wearable.bloodPressureHistory[wearable.bloodPressureHistory.length - 1]?.diastolic || 80}
              </span>
              <span className="text-xs font-bold text-slate-400 uppercase">mmHg</span>
            </div>
            <button 
              onClick={() => setShowBpModal(true)}
              className="text-[10px] text-teal-400 font-bold hover:text-teal-300 flex items-center gap-1 hover:underline cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Registrar tensiómetro
            </button>
          </div>
          <div className="p-3 bg-slate-800/80 rounded-2xl border border-slate-700">
            <Activity className="w-5 h-5 text-teal-400" />
          </div>
        </div>

        {/* Vital 3: Pasos Wearables */}
        <div className="p-5 bg-slate-900/50 border border-slate-800 rounded-3xl flex items-center justify-between hover:border-slate-700/60 transition duration-200">
          <div className="space-y-1.5">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block">Movimiento Diario</span>
            <div className="flex items-baseline gap-1">
              <span className="text-3xl font-bold text-slate-100 font-mono tracking-tight">
                {wearable.pedometerSum.toLocaleString()}
              </span>
              <span className="text-xs font-bold text-slate-400 uppercase">pasos</span>
            </div>
            <p className="text-[10px] text-slate-400">
              {wearable.caloriesBurned} kcal quemadas hoy
            </p>
          </div>
          <div className="p-3 bg-slate-800/80 rounded-2xl border border-slate-700">
            <Award className="w-5 h-5 text-amber-400" />
          </div>
        </div>

        {/* Vital 4: Horas de Sueño */}
        <div className="p-5 bg-slate-900/50 border border-slate-800 rounded-3xl flex items-center justify-between hover:border-slate-700/60 transition duration-200">
          <div className="space-y-1.5">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block">Sueño / Descanso</span>
            <div className="flex items-baseline gap-1">
              <span className="text-3xl font-bold text-slate-100 font-mono tracking-tight">
                {wearable.sleepHours}
              </span>
              <span className="text-xs font-bold text-slate-400 uppercase">horas</span>
            </div>
            <p className="text-[10px] text-cyan-400 font-bold">
              84% Eficiencia de sueño
            </p>
          </div>
          <div className="p-3 bg-slate-800/80 rounded-2xl border border-slate-700">
            <Layers className="w-5 h-5 text-cyan-400" />
          </div>
        </div>

      </div>

      {/* Main Stats Column and Sidebar Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        
        {/* Left 2 Cols: BP Chart & Clinical Reports logs */}
        <div className="lg:col-span-2 space-y-6">
          
          {/* Custom Dark Theme Blood Pressure Visualizer */}
          <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6">
            <div className="md:flex items-center justify-between mb-4">
              <div>
                <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wider">Historial de Constantes</h3>
                <p className="text-xs text-slate-400 mt-0.5">Evolución arterial y cardiovascular recopilada esta semana</p>
              </div>
              <span className="mt-2 md:mt-0 inline-block px-3 py-1 bg-slate-800 text-slate-300 rounded-xl text-xs font-bold border border-slate-750">
                Dispositivo Médico Conectado
              </span>
            </div>

            {/* Custom Interactive SVG Line Plot / Visual Bar Representation */}
            <div className="h-44 w-full bg-slate-950/60 rounded-2xl p-4 border border-slate-800 relative flex flex-col justify-between">
              <div className="absolute left-3 top-2 text-[9px] text-slate-500 font-bold uppercase tracking-wider">Presión Sistólica vs Diastólica (mmHg)</div>
              <div className="absolute right-3 bottom-0.5 text-[9px] text-slate-500 font-bold uppercase tracking-wider">Día del mes</div>

              <div className="w-full h-full flex items-end justify-between px-6 pt-6 pb-2">
                {wearable.bloodPressureHistory.map((pt, idx) => {
                  const minVal = 60;
                  const maxVal = 140;
                  // Map values 60-140 to 10%-100% heights
                  const sysHeight = Math.max(15, Math.min(100, ((pt.systolic - minVal) / (maxVal - minVal)) * 100));
                  const diaHeight = Math.max(5, Math.min(80, ((pt.diastolic - minVal) / (maxVal - minVal)) * 100));

                  return (
                    <div key={idx} className="flex flex-col items-center h-full justify-end relative group w-8">
                      {/* Tooltip on Hover */}
                      <div className="absolute bottom-full mb-1 opacity-0 group-hover:opacity-100 bg-slate-900 border border-slate-750 text-slate-200 text-[10px] px-2 py-1.5 rounded-xl transition duration-150 pointer-events-none z-10 whitespace-nowrap shadow-xl">
                        <span className="block font-bold">Muestra: {pt.date}</span>
                        <span className="block text-rose-400 font-mono">SYS: {pt.systolic} mmHg</span>
                        <span className="block text-teal-400 font-mono">DIA: {pt.diastolic} mmHg</span>
                      </div>

                      {/* Systolic Bar */}
                      <div 
                        className="w-1.5 bg-rose-400 rounded-t-full relative" 
                        style={{ height: `${sysHeight}%` }}
                      >
                        <span className="absolute -top-4 left-1/2 -translate-x-1/2 text-[9px] text-rose-400 font-mono font-bold">{pt.systolic}</span>
                      </div>
                      {/* Diastolic Bar */}
                      <div 
                        className="w-1.5 bg-teal-400 rounded-t-full mt-1 relative" 
                        style={{ height: `${diaHeight}%` }}
                      >
                        <span className="absolute -bottom-4 left-1/2 -translate-x-1/2 text-[9px] text-teal-400 font-mono font-bold">{pt.diastolic}</span>
                      </div>
                      
                      <span className="text-[10px] text-slate-500 font-bold mt-4 font-mono">{pt.date.slice(-2)}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Explanation indicators */}
            <div className="flex flex-wrap items-center gap-6 mt-3 text-[11px] justify-center text-slate-400">
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 bg-rose-400 rounded-full" /> Presión Sistólica (Óptima &lt; 120 mmHg)</span>
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 bg-teal-400 rounded-full" /> Presión Diastólica (Óptima &lt; 80 mmHg)</span>
            </div>
          </div>

          {/* Clinical reports synced list */}
          <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wider flex items-center gap-2">
                  <FileText className="w-4 h-4 text-teal-400" />
                  Expediente Clínico Sincronizado
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">Documentos clínicos procesados por inteligencia clínica</p>
              </div>
              <span className="text-[10px] text-teal-400 font-bold uppercase tracking-wider bg-teal-500/10 border border-teal-500/20 px-2.5 py-1 rounded-full">
                Auto-Update
              </span>
            </div>

            {clinical.length === 0 ? (
              <div className="text-center py-8 text-slate-500 text-xs italic">
                No hay resultados clínicos importados en el sistema. Presione el botón de sincronización de arriba para descargar el más reciente.
              </div>
            ) : (
              <div className="space-y-4">
                {clinical.map((report) => (
                  <div key={report.id} className="p-4 bg-slate-950/40 rounded-2xl border border-slate-800/80 space-y-3 hover:border-slate-755 transition duration-200">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 border-b border-slate-800/40 pb-2">
                      <div>
                        <span className="text-[9px] bg-slate-800 text-slate-300 font-bold px-2 py-0.5 rounded-md mr-2 uppercase font-mono border border-slate-700">{report.id}</span>
                        <strong className="text-slate-200 text-xs font-bold uppercase tracking-wide">{report.type}</strong>
                      </div>
                      <span className="text-[10px] text-slate-400 font-medium font-mono">
                        {report.date} • {report.laboratory}
                      </span>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                      {report.parameters.map((param, index) => (
                        <div key={index} className="p-2.5 bg-slate-900/30 border border-slate-800/80 rounded-xl flex flex-col justify-between">
                          <span className="text-[9px] text-slate-400 block truncate">{param.name}</span>
                          <span className="text-sm font-bold text-slate-200 font-mono tracking-tight my-1">{param.value}</span>
                          <span className={`text-[8px] border px-2 py-0.5 rounded-md self-start font-bold uppercase ${getStatusBadgeClass(param.status)}`}>
                            {param.status}
                          </span>
                        </div>
                      ))}
                    </div>

                    <div className="p-3 bg-teal-950/10 border border-teal-500/10 rounded-xl">
                      <strong className="text-teal-400 text-[10px] font-bold uppercase tracking-wider block mb-1">Ajuste personalizado por IA:</strong>
                      <p className="text-xs text-slate-300 leading-relaxed font-sans">{report.recommendations}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

        </div>

        {/* Right 1 Col: Medication reminders & Psychological Support Adaptations */}
        <div className="space-y-6">
          
          {/* Active Medication Reminders Widget */}
          <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wider">Recordatorio Diario</h3>
                <p className="text-xs text-slate-400 mt-0.5 font-medium">Cronograma de medicamentos</p>
              </div>
              <button
                onClick={() => setShowAddRemModal(true)}
                className="p-1 px-2.5 bg-teal-500 hover:bg-teal-400 text-slate-950 rounded-xl text-xs font-bold flex items-center gap-1 transition-colors cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" /> Agregar
              </button>
            </div>

            <div className="space-y-3">
              {reminders.map((rem) => (
                <div 
                  key={rem.id} 
                  className={`p-3.5 rounded-2xl border flex items-start gap-3 transition-all ${
                    rem.active 
                      ? "bg-slate-900/50 border-slate-800/80" 
                      : "bg-slate-950/20 border-slate-900/40 opacity-45 block"
                  }`}
                >
                  <button
                    onClick={() => onToggleReminder(rem.id)}
                    className={`p-1.5 rounded-lg border flex items-center justify-center mt-0.5 transition-all cursor-pointer ${
                      !rem.active 
                        ? "bg-teal-500 border-teal-500 text-slate-950" 
                        : "border-slate-700 text-slate-900 hover:border-teal-400"
                    }`}
                  >
                    <Check className="w-3.5 h-3.5" />
                  </button>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-1.5">
                      <h4 className={`font-bold text-xs text-slate-100 uppercase tracking-wide truncate ${!rem.active ? 'line-through text-slate-500' : ''}`}>{rem.name}</h4>
                      {onDeleteReminder && (
                        <button 
                          onClick={() => onDeleteReminder(rem.id)}
                          className="text-slate-500 hover:text-rose-400 p-0.5 cursor-pointer"
                          title="Eliminar recordatorio"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                    <p className="text-xs text-slate-300 mt-0.5 font-medium leading-relaxed">
                      {rem.dosage} • <span className="text-teal-400 font-bold font-mono">{rem.time}</span>
                    </p>
                    {rem.notes && (
                      <em className="text-[10px] text-slate-500 block mt-1 not-italic font-sans">
                        Nota: {rem.notes}
                      </em>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <p className="text-[10px] text-slate-500 text-center uppercase tracking-wider font-bold">
              *Presione para registrar toma completada
            </p>
          </div>

          {/* Connected Mood / Psychology trigger widget */}
          <div className="bg-slate-900/40 border border-slate-800 rounded-3xl p-6 space-y-4">
            <div>
              <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wider">Bitácora Psicoemocional</h3>
              <p className="text-xs text-slate-400 mt-0.5">Envía telemetría a tu Dra. Sofía para soporte de ánimo</p>
            </div>

            <form onSubmit={handleMoodSubmit} className="space-y-4">
              <div>
                <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block mb-1.5">¿Qué tal te sientes ahora?</label>
                <div className="grid grid-cols-2 gap-2">
                  {["Bien", "Optimista", "Tranquilo", "Cansado", "Ansioso", "Triste"].map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => setSelectedMood(m)}
                      className={`py-2 px-1 text-xs rounded-xl border transition-all duration-150 cursor-pointer flex items-center justify-center gap-1.5 ${
                        selectedMood === m 
                          ? "bg-teal-500/20 border-teal-500 text-teal-300 font-bold" 
                          : "bg-slate-950/40 border-slate-800 text-slate-400 hover:bg-slate-900 hover:text-slate-200"
                      }`}
                    >
                      <span>{getMoodEmoji(m)}</span>
                      {m}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex justify-between text-[11px] font-bold text-slate-400 mb-1">
                  <span>Nivel de bienestar interior</span>
                  <span className="text-teal-400 font-bold font-mono">{moodLevel}/10</span>
                </div>
                <input 
                  type="range"
                  min="1"
                  max="10"
                  value={moodLevel}
                  onChange={(e) => setMoodLevel(Number(e.target.value))}
                  className="w-full accent-teal-400 bg-slate-800 h-1.5 rounded-lg appearance-none cursor-pointer"
                />
              </div>

              <div>
                <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block mb-1">Pensamientos / Diario de voz</label>
                <input 
                  type="text"
                  placeholder="Ej: Meditando por la mañana, menos tensión"
                  value={moodNotes}
                  onChange={(e) => setMoodNotes(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 focus:border-slate-700/80 rounded-xl py-2 px-3 text-xs text-slate-200 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                className="w-full py-2.5 bg-slate-100 hover:bg-white text-slate-950 rounded-xl text-xs font-bold transition duration-200 flex items-center justify-center gap-1.5 cursor-pointer shadow-lg"
              >
                <Smile className="w-4 h-4" />
                Sincronizar Ánimo
              </button>

              {moodSuccess && (
                <p className="text-[11px] text-center text-teal-400 font-bold bg-teal-900/20 border border-teal-500/10 py-1 px-2 rounded-xl animate-bounce">
                  ✨ Sincronizado. Tu terapeuta Sofía ha ajustado sus respuestas.
                </p>
              )}
            </form>

            <div className="pt-3 border-t border-slate-800/60">
              <span className="text-[9px] font-bold text-slate-500 uppercase tracking-widest block mb-2">Historial Reciente de Ánimo</span>
              <div className="space-y-1.5">
                {moodLogs.slice(0, 3).map((log, index) => (
                  <div key={index} className="flex justify-between items-center text-xs text-slate-300 p-2 bg-slate-950/40 rounded-xl border border-slate-800/40">
                    <span className="flex items-center gap-1 font-semibold">
                      <span>{getMoodEmoji(log.mood)}</span>
                      <span>{log.mood}</span>
                    </span>
                    <span className="text-[10px] text-slate-500 font-mono font-bold">{log.date} — {log.level}/10</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

        </div>

      </div>

      {/* Blood Pressure Registration Modal */}
      {showBpModal && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 max-w-sm w-full space-y-4 shadow-2xl relative">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wide">Tensiómetro Wearable</h3>
              <button onClick={() => setShowBpModal(false)} className="text-slate-400 hover:text-slate-200 text-xl font-bold cursor-pointer">×</button>
            </div>

            <form onSubmit={handleBpSubmit} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Sistólica (SÍST)</label>
                  <input 
                    type="number"
                    value={systolic}
                    onChange={(e) => setSystolic(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2 text-sm text-center font-mono text-slate-100 focus:outline-none focus:border-slate-700"
                    placeholder="120"
                    required
                  />
                  <span className="text-[9px] text-slate-500 mt-1 block">Rango óptimo: &lt; 120</span>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Diastólica (DIÁST)</label>
                  <input 
                    type="number"
                    value={diastolic}
                    onChange={(e) => setDiastolic(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2 text-sm text-center font-mono text-slate-100 focus:outline-none focus:border-slate-700"
                    placeholder="80"
                    required
                  />
                  <span className="text-[9px] text-slate-500 mt-1 block">Rango óptimo: &lt; 80</span>
                </div>
              </div>

              <div>
                <label className="text-[10px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Pulsaciones (lpm)</label>
                <input 
                  type="number"
                  value={pulse}
                  onChange={(e) => setPulse(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2 text-sm text-center font-mono text-slate-100 focus:outline-none focus:border-slate-700"
                  placeholder="72"
                  required
                />
              </div>

              <div className="flex gap-2 pt-2">
                <button 
                  type="button" 
                  onClick={() => setShowBpModal(false)}
                  className="w-full py-2.5 border border-slate-800 text-slate-300 rounded-xl text-xs font-bold hover:bg-slate-800 cursor-pointer"
                >
                  Cancelar
                </button>
                <button 
                  type="submit" 
                  className="w-full py-2.5 bg-teal-500 text-slate-950 rounded-xl text-xs font-bold hover:bg-teal-400 transition-colors cursor-pointer"
                >
                  Registrar Constante
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Medication Reminder Modals */}
      {showAddRemModal && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 max-w-sm w-full space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <h3 className="font-bold text-slate-200 text-sm uppercase tracking-wide">Agregar Recordatorio</h3>
              <button onClick={() => setShowAddRemModal(false)} className="text-slate-400 hover:text-slate-200 text-xl font-bold cursor-pointer">×</button>
            </div>

            <form onSubmit={handleAddReminderSubmit} className="space-y-3">
              <div>
                <label className="text-[10.5px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Nombre Fármaco</label>
                <input 
                  type="text"
                  placeholder="Ej: Amoxicilina, Metformina"
                  value={remName}
                  onChange={(e) => setRemName(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-slate-100 focus:outline-none focus:border-slate-700"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-[10.5px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Dosificación</label>
                  <input 
                    type="text"
                    placeholder="Ej: 500mg, 1 comprimido"
                    value={remDosage}
                    onChange={(e) => setRemDosage(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-slate-100 focus:outline-none focus:border-slate-700"
                  />
                </div>
                <div>
                  <label className="text-[10.5px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Horario de toma</label>
                  <input 
                    type="text"
                    placeholder="Ej: 08:00 o Cada 12h"
                    value={remTime}
                    onChange={(e) => setRemTime(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-slate-100 focus:outline-none focus:border-slate-700"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="text-[10.5px] font-bold text-slate-400 uppercase tracking-widest block mb-1">Instrucciones Especiales</label>
                <input 
                  type="text"
                  placeholder="Ej: Tomar con abundantes líquidos"
                  value={remNotes}
                  onChange={(e) => setRemNotes(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-slate-100 focus:outline-none focus:border-slate-700"
                />
              </div>

              <div className="flex gap-2 pt-2">
                <button 
                  type="button" 
                  onClick={() => setShowAddRemModal(false)}
                  className="w-full py-2.5 border border-slate-800 text-slate-300 rounded-xl text-xs font-bold hover:bg-slate-800 cursor-pointer"
                >
                  Cancelar
                </button>
                <button 
                  type="submit" 
                  className="w-full py-2.5 bg-teal-500 text-slate-950 rounded-xl text-xs font-bold hover:bg-teal-400 transition-colors cursor-pointer"
                >
                  Programar Toma
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
