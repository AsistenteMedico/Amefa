export interface ConsultationHistoryItem {
  id: string;
  date: string;
  type: "Fármaco/Prospecto" | "Consulta Médica" | "Soporte Psicoemocional";
  query: string;
  response: string;
  hasImage?: boolean;
}

export interface MedicationReminder {
  id: string;
  name: string;
  dosage: string;
  frequency: string;
  time: string;
  active: boolean;
  notes?: string;
}

export interface BloodPressureReading {
  date: string;
  systolic: number;
  diastolic: number;
  pr: number;
}

export interface HeartRateTimePoint {
  time: string;
  hr: number;
  activeEnergy: number;
}

export interface WearableStats {
  bloodPressureHistory: BloodPressureReading[];
  heartRateHistory: HeartRateTimePoint[];
  pedometerSum: number;
  caloriesBurned: number;
  sleepHours: number;
}

export interface ClinicalResultParameter {
  name: string;
  value: string;
  status: "NORMAL" | "ALTERADO" | "CRÍTICO";
}

export interface ClinicalResult {
  id: string;
  date: string;
  type: string;
  laboratory: string;
  status: string;
  recommendations: string;
  parameters: ClinicalResultParameter[];
}

export interface MoodLog {
  date: string;
  mood: string;
  level: number;
  notes?: string;
}

export interface ChatMessage {
  id: string;
  sender: "user" | "ai";
  text: string;
  timestamp: Date;
}
