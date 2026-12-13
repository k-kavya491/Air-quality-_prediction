"""
AQI Alert API — Milestone 3

POST /api/alerts/check            → check AQI, store alert, optionally send email
GET  /api/alerts/inbox/{user_id}  → get unread alerts for user
POST /api/alerts/mark-read        → mark alerts as read
POST /api/alerts/fcm-token        → store FCM token
GET  /api/alerts/fcm-token/{id}   → get FCM token
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from db.postgres import get_db
from services import air_quality as aq_service
from services.health_advice import classify
from services.user_service import get_user
from services.thresholds import compute_threshold

router = APIRouter(prefix="/alerts", tags=["alerts"])

# ── In-memory stores ───────────────────────────────────────────────────────
_fcm_tokens: dict[int, str] = {}

# Alert inbox: user_id → list of alert dicts
_alert_inbox: dict[int, list[dict]] = {}

MAX_INBOX = 20  # keep last 20 alerts per user


def _store_alert(user_id: int, alert: dict) -> None:
    """Store alert in user inbox, capped at MAX_INBOX."""
    if user_id not in _alert_inbox:
        _alert_inbox[user_id] = []
    _alert_inbox[user_id].insert(0, alert)
    _alert_inbox[user_id] = _alert_inbox[user_id][:MAX_INBOX]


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

    # Always store alert in inbox when triggered
    if alert_triggered and body.user_id:
        _store_alert(body.user_id, {
            "id": f"{body.user_id}_{int(datetime.now(timezone.utc).timestamp())}",
            "aqi": round(aqi_value, 1),
            "category": advice.category,
            "color": advice.color,
            "short_advice": short_advice,
            "health_message": advice.health_message,
            "alert_level": alert_level,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "read": False,
        })

    # Try email if configured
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
            pass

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
    _fcm_tokens[body.user_id] = body.token
    return {"saved": True, "user_id": body.user_id}


@router.get("/fcm-token/{user_id}")
def get_fcm_token(user_id: int):
    token = _fcm_tokens.get(user_id)
    if not token:
        raise HTTPException(status_code=404, detail="No FCM token stored for this user")
    return {"user_id": user_id, "token": token}


# ── Alert inbox endpoints ─────────────────────────────────────────────────

@router.get("/inbox/{user_id}")
def get_alert_inbox(user_id: int, unread_only: bool = False):
    """Get stored alerts for a user. Polls every 30s from frontend."""
    alerts = _alert_inbox.get(user_id, [])
    if unread_only:
        alerts = [a for a in alerts if not a.get("read")]
    return {
        "user_id": user_id,
        "total": len(alerts),
        "unread": sum(1 for a in alerts if not a.get("read")),
        "alerts": alerts,
    }


class MarkReadRequest(BaseModel):
    user_id: int
    alert_ids: list[str]


@router.post("/mark-read")
def mark_alerts_read(body: MarkReadRequest):
    """Mark specific alerts as read."""
    alerts = _alert_inbox.get(body.user_id, [])
    for alert in alerts:
        if alert["id"] in body.alert_ids:
            alert["read"] = True
    return {"marked": len(body.alert_ids)}


@router.delete("/inbox/{user_id}")
def clear_inbox(user_id: int):
    """Clear all alerts for a user."""
    _alert_inbox[user_id] = []
    return {"cleared": True}
