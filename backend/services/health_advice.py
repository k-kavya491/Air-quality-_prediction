"""
Health impact classification and guidance for AQI values.

Uses the US EPA AQI standard (6 categories) with health guidance
tailored for sensitive groups. Returns structured advice for each
forecast horizon.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional


@dataclass
class HealthAdvice:
    aqi: float
    category: str
    color: str                 # hex colour for UI
    health_message: str        # general public
    sensitive_message: str     # sensitive groups (asthma, elderly, children)
    recommended_actions: list[str]
    outdoor_activity: str      # "unrestricted" | "moderate" | "limit" | "avoid"
    is_unhealthy_for_all: bool


_BREAKPOINTS = [
    # (max_aqi, category, color, health_message, sensitive_message, actions, outdoor, unhealthy_all)
    (50,  "Good",
     "#22c55e",
     "Air quality is satisfactory. No health concern.",
     "Unusually sensitive individuals should consider limiting prolonged outdoor exertion.",
     ["Enjoy outdoor activities freely."],
     "unrestricted", False),

    (100, "Moderate",
     "#eab308",
     "Air quality is acceptable. Some pollutants may be a concern for a small number of unusually sensitive people.",
     "Active children and adults, and people with respiratory disease, should limit prolonged outdoor exertion.",
     ["Sensitive groups should reduce prolonged outdoor exertion.",
      "Watch for symptoms such as coughing or shortness of breath."],
     "moderate", False),

    (150, "Unhealthy for Sensitive Groups",
     "#f97316",
     "Members of sensitive groups may experience health effects. The general public is less likely to be affected.",
     "Avoid prolonged or heavy outdoor exertion. Move activities indoors or reschedule.",
     ["Sensitive groups should avoid prolonged outdoor exertion.",
      "Keep quick-relief medicine handy.",
      "Consider wearing an N95 mask outdoors."],
     "limit", False),

    (200, "Unhealthy",
     "#ef4444",
     "Everyone may begin to experience health effects. Members of sensitive groups may experience more serious effects.",
     "Avoid all outdoor physical activity. Remain indoors with windows closed.",
     ["Avoid outdoor physical activity.",
      "Keep indoor air clean — use air purifiers.",
      "Wear a mask if you must go outdoors.",
      "Sensitive groups: consult a doctor if symptoms worsen."],
     "avoid", True),

    (300, "Very Unhealthy",
     "#a855f7",
     "Health warnings of emergency conditions. The entire population is more likely to be affected.",
     "Everyone should avoid all outdoor exertion.",
     ["Stay indoors with windows and doors closed.",
      "Run air purifiers on highest setting.",
      "Avoid driving — vehicle ventilation pulls in outdoor air.",
      "Seek medical attention if experiencing chest pain, coughing, or difficulty breathing."],
     "avoid", True),

    (500, "Hazardous",
     "#7f1d1d",
     "Health alert: everyone may experience more serious health effects.",
     "Everyone should avoid any outdoor activity.",
     ["Stay indoors. This is a health emergency.",
      "Seal gaps around windows and doors.",
      "Use N95 respirator if outdoor exposure is unavoidable.",
      "Emergency services may be required for severe symptoms."],
     "avoid", True),
]


def classify(aqi: float) -> HealthAdvice:
    """Return health advice for a single AQI value."""
    aqi = max(0.0, float(aqi))
    for (max_aqi, category, color, health_msg, sensitive_msg,
         actions, outdoor, unhealthy_all) in _BREAKPOINTS:
        if aqi <= max_aqi:
            return HealthAdvice(
                aqi=round(aqi, 1),
                category=category,
                color=color,
                health_message=health_msg,
                sensitive_message=sensitive_msg,
                recommended_actions=actions,
                outdoor_activity=outdoor,
                is_unhealthy_for_all=unhealthy_all,
            )
    # Above 500 — treat as Hazardous
    bp = _BREAKPOINTS[-1]
    return HealthAdvice(
        aqi=round(aqi, 1),
        category=bp[1], color=bp[2],
        health_message=bp[3], sensitive_message=bp[4],
        recommended_actions=bp[5],
        outdoor_activity=bp[6],
        is_unhealthy_for_all=bp[7],
    )


def classify_forecast(forecasts: list[dict]) -> list[dict]:
    """
    Add health_advice to each forecast horizon dict.
    Input: list of {horizon_hours, lstm, gru, persistence, ...}
    Output: same list with health_advice added.
    """
    result = []
    for f in forecasts:
        # Use GRU if available (lower MAE on test set), fallback to LSTM
        aqi_val = f.get("gru") or f.get("lstm") or f.get("persistence") or 0.0
        advice = classify(aqi_val)
        result.append({
            **f,
            "health_advice": {
                "category": advice.category,
                "color": advice.color,
                "health_message": advice.health_message,
                "sensitive_message": advice.sensitive_message,
                "recommended_actions": advice.recommended_actions,
                "outdoor_activity": advice.outdoor_activity,
                "is_unhealthy_for_all": advice.is_unhealthy_for_all,
            },
        })
    return result
