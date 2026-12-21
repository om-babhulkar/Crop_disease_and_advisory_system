import os
import threading
import time
from datetime import date
from flask import Blueprint, render_template, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from ..models import WeatherAlert
from ..services import weather_service as ws, notify_service as ns

bp = Blueprint("weather", __name__, url_prefix="/weather")


@bp.route("/card")
@login_required
def card():
    p = current_user.profile
    wx, err = None, None
    if not p or p.latitude is None:
        err = "Save your profile with village and district (or coordinates) to see live weather."
    else:
        try:
            wx = ws.fetch(p.latitude, p.longitude)
        except Exception:
            err = "Weather service is not reachable right now."
    alerts = WeatherAlert.query.filter(WeatherAlert.user_id == current_user.id,
                                       WeatherAlert.alert_date >= date.today()) \
        .order_by(WeatherAlert.created_at.desc()).limit(5).all()
    return render_template("weather/card.html", wx=wx, err=err, alerts=alerts, p=p, describe=ws.describe)


@bp.route("/check", methods=["POST"])
@login_required
def check():
    n = ns.run_alert_check(current_app._get_current_object(), current_user.id)
    flash(f"Weather check done. {n} new alert(s)." if n else "Weather check done. No new alerts.", "info")
    return redirect(url_for("dashboard.index"))


@bp.route("/test", methods=["POST"])
@login_required
def test():
    p, cfg = current_user.profile, current_app.config
    chans = ns.notify(cfg, p, "Test alert", "This is a test notification from Plant Risk Advisory.", "Medium") if p else []
    if chans:
        flash("Test notification sent via: " + ", ".join(chans), "success")
    else:
        flash("Test failed. Subscribe to your ntfy topic first (see below) and check internet access.", "danger")
    return redirect(url_for("farmer.profile"))


def _loop(app):
    time.sleep(60)
    while True:
        try:
            ns.run_alert_check(app)
        except Exception:
            app.logger.exception("Alert check failed")
        time.sleep(max(app.config["ALERT_CHECK_HOURS"], 0.1) * 3600)


def init_weather(app):
    app.register_blueprint(bp)
    if app.testing or not app.config.get("WEATHER_ALERTS_ENABLED"):
        return
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return  # avoid a second thread from the reloader
    threading.Thread(target=_loop, args=(app,), daemon=True, name="weather-alerts").start()
