"""
Email alert service.
Sends AQI alert emails using SMTP (Gmail by default).
Silently skips if SMTP credentials are not configured.
"""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from core.config import settings

logger = logging.getLogger(__name__)


def send_alert_email(
    to_email: str,
    aqi: float,
    category: str,
    city: str,
    short_advice: str,
    color: str = "#ef4444",
) -> bool:
    """
    Send an AQI alert email to the user.
    Returns True if sent, False if skipped (no SMTP config) or failed.
    """
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.debug("Email not configured — skipping alert email to %s", to_email)
        return False

    try:
        subject = f"AirSense Alert: AQI {aqi:.0f} ({category}) in {city}"

        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto;">
          <div style="background: #064e3b; padding: 20px; border-radius: 8px 8px 0 0;">
            <h2 style="color: #fff; margin: 0;">🌿 AirSense Air Quality Alert</h2>
          </div>
          <div style="background: #f4f7f6; padding: 20px; border: 1px solid #064e3b; border-top: none; border-radius: 0 0 8px 8px;">
            <div style="text-align: center; padding: 16px 0;">
              <div style="font-size: 48px; font-weight: 700; color: {color};">{aqi:.0f}</div>
              <div style="font-size: 18px; font-weight: 600; color: {color};">{category}</div>
              <div style="color: #666; margin-top: 4px;">{city}</div>
            </div>
            <div style="background: #fff; border-radius: 8px; padding: 14px 16px; margin: 12px 0; border-left: 4px solid {color};">
              <strong>💡 Advice:</strong> {short_advice}
            </div>
            <p style="color: #666; font-size: 12px; text-align: center; margin-top: 16px;">
              This alert was sent because the AQI exceeded your personal threshold.<br>
              Manage your alert settings at <a href="http://localhost:5173/settings">AirSense Settings</a>.
            </p>
          </div>
        </div>
        """

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.ALERT_FROM_EMAIL
        msg["To"] = to_email
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.ALERT_FROM_EMAIL, [to_email], msg.as_string())

        logger.info("Alert email sent to %s (AQI %.0f)", to_email, aqi)
        return True

    except Exception as exc:
        logger.warning("Failed to send alert email to %s: %s", to_email, exc)
        return False
