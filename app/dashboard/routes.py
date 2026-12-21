from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, send_from_directory, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
from ..extensions import db
from ..models import CropType, DiseaseDetection

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def home():
    return redirect(url_for("dashboard.index"))


@bp.route("/dashboard")
@login_required
def index():
    crops = CropType.query.filter_by(active=True).order_by(CropType.id).all()
    mine = DiseaseDetection.query.filter_by(user_id=current_user.id)
    recent = mine.order_by(DiseaseDetection.created_at.desc()).limit(5).all()
    counts = dict(db.session.query(DiseaseDetection.risk_level, func.count()).filter_by(
        user_id=current_user.id).group_by(DiseaseDetection.risk_level).all())
    return render_template("dashboard/index.html", crops=crops, recent=recent, counts=counts,
                           total=sum(counts.values()))


@bp.route("/history")
@login_required
def history():
    q = DiseaseDetection.query.filter_by(user_id=current_user.id)
    crop = request.args.get("crop")
    if crop:
        q = q.join(CropType).filter(CropType.key == crop)
    items = q.order_by(DiseaseDetection.created_at.desc()).all()
    return render_template("dashboard/history.html", items=items, crops=CropType.query.all(), crop=crop)


@bp.route("/history/compare")
@login_required
def compare():
    try:
        ids = [int(i) for i in request.args.getlist("ids")][:6]
    except ValueError:
        abort(400)
    items = DiseaseDetection.query.filter(DiseaseDetection.id.in_(ids), DiseaseDetection.user_id == current_user.id) \
        .order_by(DiseaseDetection.created_at).all() if ids else []
    if len(items) < 2:
        flash("Select at least two of your detections to compare.", "warning")
        return redirect(url_for("dashboard.history"))
    return render_template("dashboard/compare.html", items=items)
