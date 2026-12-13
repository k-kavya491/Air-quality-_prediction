"""
AQI Alert API — Milestone 3

POST /api/alerts/check
    Check current AQI against the user's threshold and return
    an alert if it exceeds it, with health advice and actions.

POST /api/alerts/fcm-token
    Store a Firebase Cloud Messaging token for a user.

GET  /api/alerts/fcm-token/{user_id}
    Retrieve stored FCM token for a user.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session

from db.postgres import get_db
from services import air_quality as aq_service
from services.health_advice import classify
from services.user_service import get_user
from services.thresholds import compute_threshold

router = APIRouter(prefix="/alerts", tags=["alerts"])

# In-memory FCM token store (keyed by user_id)
# In production this would be in the database
_fcm_tokens: dict[int, str] = {}


class AlertCheckRequest(BaseModel):
    lat: float
    lon: float
    user_id: Optional[int] = None


class AlertCheckResponse(BaseModel):
    aqi: float
    category: str
    threshold: int
    alert_triggered: bool
    alert_level: str          # "none" | "warning" | "danger"
    health_message: str
    sensitive_message: str
    recommended_actions: list[str]
    outdoor_activity: str
    color: str
    short_advice: str         # one-liner e.g. "Wear a mask outdoors"


class FCMTokenRequest(BaseModel):
    user_id: int
    token: str


@router.post("/check", response_model=AlertCheckResponse)
def check_aqi_alert(body: AlertCheckRequest, db: Session = Depends(get_db)):
    """
    Check current AQI at a location against the user's alert threshold.
    Returns alert details and health advice if the threshold is exceeded.
    """
    # Determine threshold
    threshold = 150  # default
    if body.user_id:
        user = get_user(db, body.user_id)
        if user and user.profile:
            p = user.profile
            threshold = compute_threshold(
                p.has_asthma, p.is_elderly, p.is_child, p.alert_threshold
            )

    # Fetch current AQI
    try:
        result = aq_service.get_current_air_quality(body.lat, body.lon)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"AQI unavailable: {exc}") from exc

    aqi_info = result.get("aqi")
    if not aqi_info or aqi_info.get("value") is None:
        raise HTTPException(status_code=404, detail="No AQI reading available at this location")

    aqi_value = float(aqi_info["value"])

    # Classify
    advice = classify(aqi_value)
    alert_triggered = aqi_value > threshold

    # Determine alert level
    if not alert_triggered:
        alert_level = "none"
    elif aqi_value <= 150:
        alert_level = "warning"
    else:
        alert_level = "danger"

    # Short one-liner advice
    short_map = {
        "Good": "Air is clean — enjoy your day.",
        "Moderate": "Air is acceptable — sensitive people should take care.",
        "Unhealthy for Sensitive Groups": "Wear a mask outdoors if you have asthma or allergies.",
        "Unhealthy": "Wear a mask outdoors. Limit time outside.",
        "Very Unhealthy": "Stay indoors. Wear N95 mask if going out.",
        "Hazardous": "Stay indoors. This is a health emergency.",
    }
    short_advice = short_map.get(advice.category, "Check local air quality before going out.")

    # Send email alert if triggered and user has email notifications enabled
    if alert_triggered and body.user_id:
        try:
            from services.email_service import send_alert_email
            user = get_user(db, body.user_id)
            if user and user.profile and user.profile.notify_email:
                send_alert_email(
                    to_email=user.email,
                    aqi=aqi_value,
                    category=advice.category,
                    city="your location",
                    short_advice=short_advice,
                    color=advice.color,
                )
        except Exception:
            pass  # Email failure must never break the alert response

    return AlertCheckResponse(
        aqi=round(aqi_value, 1),
        category=advice.category,
        threshold=threshold,
        alert_triggered=alert_triggered,
        alert_level=alert_level,
        health_message=advice.health_message,
        sensitive_message=advice.sensitive_message,
        recommended_actions=advice.recommended_actions,
        outdoor_activity=advice.outdoor_activity,
        color=advice.color,
        short_advice=short_advice,
    )


@router.post("/fcm-token")
def save_fcm_token(body: FCMTokenRequest):
    """Store a Firebase Cloud Messaging token for push notifications."""
    _fcm_tokens[body.user_id] = body.token
    return {"saved": True, "user_id": body.user_id}


@router.get("/fcm-token/{user_id}")
def get_fcm_token(user_id: int):
    """Retrieve the stored FCM token for a user."""
    token = _fcm_tokens.get(user_id)
    if not token:
        raise HTTPException(status_code=404, detail="No FCM token stored for this user")
    return {"user_id": user_id, "token": token}
