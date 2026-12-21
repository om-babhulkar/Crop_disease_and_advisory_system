import secrets
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from ..extensions import db
from ..forms import ProfileForm
from ..models import FarmerProfile, AgriculturalInformation
from ..services import weather_service

bp = Blueprint("farmer", __name__)
PROFILE_FIELDS = ("full_name", "state", "district", "taluka", "village", "farm_location", "preferred_language")
EXTRA = ("mobile_number", "latitude", "longitude", "alerts_enabled")


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    p, a = current_user.profile, current_user.agri
    if request.method == "GET":
        data = {"email": current_user.email, "alerts_enabled": True}
        if p:
            data.update({f: getattr(p, f) for f in PROFILE_FIELDS + EXTRA})
        if a:
            data.update({f: getattr(a, f) for f in AgriculturalInformation.FIELDS})
        form = ProfileForm(data=data)
    else:
        form = ProfileForm()
        if form.validate_on_submit():
            p = p or FarmerProfile(user_id=current_user.id)
            before = (p.village, p.taluka, p.district)
            for f in PROFILE_FIELDS:
                setattr(p, f, (getattr(form, f).data or "").strip())
            p.mobile_number = (form.mobile_number.data or "").replace(" ", "") or None
            p.alerts_enabled = bool(form.alerts_enabled.data)
            lat, lon = form.latitude.data, form.longitude.data
            if lat is not None and lon is not None:
                p.latitude, p.longitude, p.location_note = lat, lon, "Coordinates entered by farmer"
            elif p.latitude is None or before != (p.village, p.taluka, p.district):
                try:
                    g = weather_service.geocode(p.village, p.taluka, p.district, p.state)
                except Exception:
                    g = None
                    flash("Could not look up your location (no internet?). Weather will be enabled on a later save.", "warning")
                if g:
                    p.latitude, p.longitude, p.location_note = g
                else:
                    p.latitude = p.longitude = p.location_note = None
                    flash("Your village was not found for weather. Enter farm latitude/longitude (from Google Maps) to enable weather alerts.", "warning")
            if not p.push_topic:
                p.push_topic = "plantadv-" + secrets.token_urlsafe(12)
            a = a or AgriculturalInformation(user_id=current_user.id)
            for f in AgriculturalInformation.FIELDS:
                v = getattr(form, f).data
                if isinstance(v, str):
                    v = v.strip() or None
                setattr(a, f, v)
            current_user.email = form.email.data.strip().lower()
            db.session.add_all([p, a])
            db.session.commit()
            flash("Profile saved.", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("farmer/profile.html", form=form, p=current_user.profile, ntfy=current_app.config["NTFY_SERVER"])
