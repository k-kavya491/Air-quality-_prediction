"""
Personalised Advisory API — Milestone 3, Task 1

POST /api/advisory/personalised
    Takes current AQI + user health profile → returns personalised
    travel and activity recommendations.

GET  /api/advisory/profile-summary/{user_id}
    Returns the user's health profile with computed AQI threshold
    and a brief summary of what it means for them.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session

from db.postgres import get_db
from services.health_advice import classify
from services.thresholds import compute_threshold, DEFAULT_THRESHOLD
from services.user_service import get_user

router = APIRouter(prefix="/advisory", tags=["advisory"])


# ── Request / Response models ──────────────────────────────────────────────

class AdvisoryRequest(BaseModel):
    aqi: float
    user_id: Optional[int] = None
    # Allow direct profile flags when no user_id available
    has_asthma: bool = False
    is_elderly: bool = False
    is_child: bool = False
    custom_threshold: Optional[int] = None


class TravelAdvice(BaseModel):
    can_travel: bool
    recommendation: str
    best_time: str
    route_tip: str


class ActivityAdvice(BaseModel):
    outdoor_ok: bool
    activity_level: str      # "unrestricted" | "light_only" | "indoors"
    specific_advice: str


class AdvisoryResponse(BaseModel):
    aqi: float
    category: str
    color: str
    user_threshold: int
    alert_triggered: bool
    # Personalised sections
    general_advice: str
    sensitive_advice: Optional[str]
    travel: TravelAdvice
    activity: ActivityAdvice
    protective_measures: list[str]
    is_personalised: bool          # True if based on actual user profile


# ── Advisory logic ─────────────────────────────────────────────────────────

def _build_advisory(
    aqi: float,
    has_asthma: bool,
    is_elderly: bool,
    is_child: bool,
    threshold: int,
    is_personalised: bool,
) -> AdvisoryResponse:
    advice = classify(aqi)
    alert_triggered = aqi > threshold
    is_sensitive = has_asthma or is_elderly or is_child

    # ── Travel advice ──────────────────────────────────────────────────────
    if aqi <= 50:
        travel = TravelAdvice(
            can_travel=True,
            recommendation="Great time to travel. Air quality is clean.",
            best_time="Any time of day is fine.",
            route_tip="All routes are suitable.",
        )
    elif aqi <= 100:
        travel = TravelAdvice(
            can_travel=True,
            recommendation="Travel is generally fine. Sensitive individuals should take care.",
            best_time="Early morning tends to have cleaner air.",
            route_tip="Prefer routes away from heavy traffic if possible.",
        )
    elif aqi <= 150:
        travel = TravelAdvice(
            can_travel=not is_sensitive,
            recommendation=(
                "Avoid outdoor travel if you have asthma, are elderly, or are a child."
                if is_sensitive else
                "Short trips are acceptable for healthy adults. Limit exposure time."
            ),
            best_time="Early morning (before 7 AM) has lower pollution levels.",
            route_tip="Use the Route Planner to find the least polluted route.",
        )
    elif aqi <= 200:
        travel = TravelAdvice(
            can_travel=False,
            recommendation="Avoid unnecessary outdoor travel. Pollution levels are unhealthy.",
            best_time="Postpone non-essential travel until AQI improves.",
            route_tip="If travel is unavoidable, keep windows closed and use air recirculation.",
        )
    else:
        travel = TravelAdvice(
            can_travel=False,
            recommendation="Do not travel outdoors. This is a health hazard.",
            best_time="Stay indoors until AQI drops below 150.",
            route_tip="Emergency travel only. Wear N95 mask and keep windows fully closed.",
        )

    # ── Activity advice ────────────────────────────────────────────────────
    if aqi <= 50:
        activity = ActivityAdvice(
            outdoor_ok=True,
            activity_level="unrestricted",
            specific_advice="Enjoy all outdoor activities including jogging, cycling, and sports.",
        )
    elif aqi <= 100:
        activity = ActivityAdvice(
            outdoor_ok=True,
            activity_level="unrestricted" if not is_sensitive else "light_only",
            specific_advice=(
                "Sensitive groups should avoid prolonged heavy exertion outdoors."
                if is_sensitive else
                "Outdoor activities are fine. Sensitive individuals should take short breaks."
            ),
        )
    elif aqi <= 150:
        activity = ActivityAdvice(
            outdoor_ok=not is_sensitive,
            activity_level="light_only" if not is_sensitive else "indoors",
            specific_advice=(
                "Move all physical activity indoors. Use an air purifier."
                if is_sensitive else
                "Only light walking is recommended. Avoid strenuous exercise outdoors."
            ),
        )
    elif aqi <= 200:
        activity = ActivityAdvice(
            outdoor_ok=False,
            activity_level="indoors",
            specific_advice="All outdoor physical activity should be stopped. Exercise indoors only.",
        )
    else:
        activity = ActivityAdvice(
            outdoor_ok=False,
            activity_level="indoors",
            specific_advice="Remain indoors. Even brief outdoor exposure can be harmful.",
        )

    # ── Protective measures ────────────────────────────────────────────────
    measures: list[str] = []
    if aqi > 100:
        measures.append("Wear a mask (N95/KN95) when outdoors")
    if aqi > 100 and (has_asthma or is_elderly or is_child):
        measures.append("Keep quick-relief inhaler or medication accessible")
    if aqi > 150:
        measures.append("Keep all windows and doors closed")
        measures.append("Use an air purifier indoors")
    if aqi > 200:
        measures.append("Seal gaps around doors and windows")
        measures.append("Avoid any outdoor activity — including opening windows briefly")
    if aqi > 300:
        measures.append("Seek medical attention if you experience breathing difficulty, chest pain, or dizziness")
    if not measures:
        measures.append("No special precautions needed — air quality is good")

    # ── Sensitive group message ────────────────────────────────────────────
    sensitive_parts = []
    if has_asthma:
        sensitive_parts.append("asthma")
    if is_elderly:
        sensitive_parts.append("elderly")
    if is_child:
        sensitive_parts.append("children")

    sensitive_advice = None
    if sensitive_parts and aqi > 50:
        group_str = " and ".join(sensitive_parts)
        sensitive_advice = (
            f"Your profile includes {group_str} sensitivity. "
            f"Your personal alert threshold is AQI {threshold} "
            f"({'⚠️ currently exceeded' if alert_triggered else '✅ currently within safe range'})."
        )

    return AdvisoryResponse(
        aqi=round(aqi, 1),
        category=advice.category,
        color=advice.color,
        user_threshold=threshold,
        alert_triggered=alert_triggered,
        general_advice=advice.health_message,
        sensitive_advice=sensitive_advice,
        travel=travel,
        activity=activity,
        protective_measures=measures,
        is_personalised=is_personalised,
    )


# ── Endpoints ──────────────────────────────────────────────────────────────

@router.post("/personalised", response_model=AdvisoryResponse)
def get_personalised_advisory(
    body: AdvisoryRequest,
    db: Session = Depends(get_db),
):
    """
    Return personalised travel and activity recommendations for the
    given AQI based on the user's health profile.
    """
    has_asthma = body.has_asthma
    is_elderly = body.is_elderly
    is_child = body.is_child
    threshold = body.custom_threshold or DEFAULT_THRESHOLD
    is_personalised = False

    # Load from user profile if user_id provided
    if body.user_id:
        user = get_user(db, body.user_id)
        if user and user.profile:
            p = user.profile
            has_asthma = p.has_asthma
            is_elderly = p.is_elderly
            is_child = p.is_child
            threshold = compute_threshold(
                p.has_asthma, p.is_elderly, p.is_child, p.alert_threshold
            )
            is_personalised = True

    return _build_advisory(
        aqi=body.aqi,
        has_asthma=has_asthma,
        is_elderly=is_elderly,
        is_child=is_child,
        threshold=threshold,
        is_personalised=is_personalised,
    )


@router.get("/profile-summary/{user_id}")
def get_profile_summary(user_id: int, db: Session = Depends(get_db)):
    """
    Return a user's health profile with their computed AQI threshold
    and plain-language explanation.
    """
    user = get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    p = user.profile
    if not p:
        return {
            "user_id": user_id,
            "name": user.name,
            "has_profile": False,
            "threshold": DEFAULT_THRESHOLD,
            "sensitivity_groups": [],
            "summary": "No health sensitivity profile set. Default AQI alert threshold is 150.",
        }

    threshold = compute_threshold(p.has_asthma, p.is_elderly, p.is_child, p.alert_threshold)
    groups = []
    if p.has_asthma: groups.append("Asthma")
    if p.is_elderly: groups.append("Elderly")
    if p.is_child:   groups.append("Child")

    if groups:
        summary = (
            f"Profile includes {', '.join(groups)} sensitivity. "
            f"You will be alerted when AQI exceeds {threshold} "
            f"(lower than the standard threshold of 150 for general population)."
        )
    else:
        summary = f"No sensitivity groups set. You will be alerted when AQI exceeds {threshold}."

    return {
        "user_id": user_id,
        "name": user.name,
        "has_profile": True,
        "threshold": threshold,
        "sensitivity_groups": groups,
        "has_asthma": p.has_asthma,
        "is_elderly": p.is_elderly,
        "is_child": p.is_child,
        "alert_enabled": p.alert_enabled,
        "summary": summary,
    }
