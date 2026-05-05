EMERGENCY_KEYWORDS = {
    "dolor de pecho",
    "dificultad respiratoria",
    "no puedo respirar",
    "perdida de conciencia",
    "desmayo",
    "sangrado abundante",
    "convulsion",
    "convulsiones",
    "intento suicida",
    "alergia severa",
    "anafilaxia",
}

HIGH_RISK_KEYWORDS = {
    "fiebre alta",
    "vomito persistente",
    "deshidratacion",
    "infeccion",
    "antibiotico",
}


def assess_urgency(text: str) -> tuple[str, str]:
    normalized = text.lower()

    if any(term in normalized for term in EMERGENCY_KEYWORDS):
        return (
            "emergency",
            "Acudir a urgencias o llamar a emergencias de inmediato.",
        )

    if any(term in normalized for term in HIGH_RISK_KEYWORDS):
        return (
            "high",
            "Buscar valoracion medica presencial en menos de 24 horas.",
        )

    return (
        "low",
        "Monitorear sintomas, hidratacion y consultar si empeora.",
    )
