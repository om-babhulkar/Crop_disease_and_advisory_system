import re
import requests
from datetime import date
from ..extensions import db
from ..models import FarmerProfile, WeatherAlert
from . import weather_service as ws

PRIORITY = {"Critical": "5", "High": "4", "Medium": "3"}


def send_push(cfg, topic, title, message, severity="Medium"):
    r = requests.post(f"{cfg['NTFY_SERVER'].rstrip('/')}/{topic}", data=message.encode("utf-8"),
                      headers={"Title": title, "Priority": PRIORITY.get(severity, "3"), "Tags": "warning"}, timeout=10)
    r.raise_for_status()


def normalise_number(num):
    digits = re.sub(r"[^\d+]", "", num or "")
    if digits.startswith("+"):
        return digits
    return "+91" + digits[-10:] if len(digits) >= 10 else None


def sms_configured(cfg):
    return bool(cfg["TWILIO_SID"] and cfg["TWILIO_TOKEN"] and cfg["TWILIO_FROM"])


def send_sms(cfg, number, text):
    to = normalise_number(number)
    if not (to and sms_configured(cfg)):
        return False
    r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{cfg['TWILIO_SID']}/Messages.json",
                      data={"From": cfg["TWILIO_FROM"], "To": to, "Body": text[:300]},
                      auth=(cfg["TWILIO_SID"], cfg["TWILIO_TOKEN"]), timeout=15)
    r.raise_for_status()
    return True


def notify(cfg, profile, title, message, severity):
    """Send through every configured channel; return the list of channels that worked."""
    done = []
    if profile.push_topic:
        try:
            send_push(cfg, profile.push_topic, title, message, severity); done.append("push")
        except Exception:
            pass
    if profile.mobile_number:
        try:
            if send_sms(cfg, profile.mobile_number, f"{title}: {message}"):
                done.append("sms")
        except Exception:
            pass
    return done


def run_alert_check(app, user_id=None):
    """Check forecasts for farmers (all, or one) and send NEW or escalated alerts. Returns number sent/created."""
    count = 0
    with app.app_context():
        cfg = app.config
        q = FarmerProfile.query.filter(FarmerProfile.alerts_enabled.is_(True),
                                       FarmerProfile.latitude.isnot(None), FarmerProfile.longitude.isnot(None))
        if user_id:
            q = q.filter_by(user_id=user_id)
        for p in q.all():
            try:
                alerts = ws.evaluate(ws.fetch(p.latitude, p.longitude), cfg)
            except Exception:
                app.logger.warning("Weather fetch failed for user %s", p.user_id)
                continue
            for atype, sev, day, msg in alerts:
                d = date.fromisoformat(day)
                old = WeatherAlert.query.filter_by(user_id=p.user_id, alert_type=atype, alert_date=d).first()
                if old and ws.RANK[sev] <= ws.RANK[old.severity]:
                    continue
                where = ", ".join(x for x in (p.village, p.district) if x)
                chans = notify(cfg, p, f"Crop weather alert - {sev}", f"{msg} ({where})", sev)
                if old:
                    old.severity, old.message, old.channels = sev, msg, ",".join(chans)
                else:
                    db.session.add(WeatherAlert(user_id=p.user_id, alert_type=atype, severity=sev, alert_date=d,
                                                message=msg, channels=",".join(chans)))
                db.session.commit()
                count += 1
    return count
