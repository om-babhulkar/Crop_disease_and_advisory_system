import json
from pathlib import Path
from flask import (Blueprint, render_template, redirect, url_for, flash, request, abort,
                   current_app, send_from_directory, jsonify, Response, stream_with_context)
from flask_login import login_required, current_user
from ..extensions import db
from ..models import CropType, DiseaseDetection
from ..services import image_service, model_loader, risk_assessment, advisory_service
from ..services.image_service import ImageError
from ..services.model_adapters import ModelError
from ..services.llm_service import LLMError

bp = Blueprint("detection", __name__)


def _own(det_id):
    det = db.session.get(DiseaseDetection, det_id) or abort(404)
    if det.user_id != current_user.id and not current_user.is_admin:
        abort(404)
    return det


@bp.route("/detect/<crop_key>", methods=["GET", "POST"])
@login_required
def detect(crop_key):
    crop = CropType.query.filter_by(key=crop_key, active=True).first_or_404()
    if not current_user.profile or not current_user.profile.is_complete:
        flash("Please complete the mandatory profile fields first.", "warning")
        return redirect(url_for("farmer.profile"))
    ok, msg = model_loader.model_status(crop.key)
    if request.method == "POST":
        root = current_app.config["UPLOAD_FOLDER"]
        try:
            rel = image_service.save_upload(request.files.get("image"), current_user.id, root)
        except ImageError as e:
            flash(str(e), "danger")
            return render_template("detection/detect.html", crop=crop, ok=ok, msg=msg)
        try:
            result = model_loader.classify(crop.key, Path(root) / rel)
        except ModelError as e:
            image_service.delete_image(root, rel)
            flash(f"Disease detection is unavailable: {e}", "danger")
            return render_template("detection/detect.html", crop=crop, ok=False, msg=str(e))
        except Exception:
            current_app.logger.exception("Inference failed")
            image_service.delete_image(root, rel)
            flash("Inference failed. Check that the model matches the configuration.", "danger")
            return render_template("detection/detect.html", crop=crop, ok=False, msg="Inference failed; see server log.")
        level, reasons = risk_assessment.assess(crop.key, result, current_user.agri)
        det = DiseaseDetection(
            user_id=current_user.id, crop_id=crop.id, image_path=rel,
            predicted_disease=result["predicted_disease"], top_class=result["top_class"],
            confidence=result["confidence"], is_uncertain=result["is_uncertain"],
            model_name=result["model_name"], model_version=result["model_version"],
            risk_level=level, risk_reasons=json.dumps(reasons),
            probabilities_json=json.dumps(result["top"]))
        db.session.add(det)
        db.session.commit()
        return redirect(url_for("detection.result", det_id=det.id))
    return render_template("detection/detect.html", crop=crop, ok=ok, msg=msg)


@bp.route("/detection/<int:det_id>")
@login_required
def result(det_id):
    det = _own(det_id)
    return render_template("detection/result.html", det=det,
                           disease=advisory_service.display_name(det.top_class))


@bp.route("/detection/<int:det_id>/image")
@login_required
def image(det_id):
    det = _own(det_id)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], det.image_path)


@bp.route("/detection/<int:det_id>/advisory", methods=["POST"])
@login_required
def generate_advisory(det_id):
    det = _own(det_id)
    try:
        advisory_service.generate_for(det)
    except LLMError as e:
        return jsonify(ok=False, error=str(e)), 503
    except Exception:
        current_app.logger.exception("Advisory generation failed")
        return jsonify(ok=False, error="Advisory generation failed. See server log."), 500
    return jsonify(ok=True)


@bp.route("/detection/<int:det_id>/delete", methods=["POST"])
@login_required
def delete(det_id):
    det = _own(det_id)
    image_service.delete_image(current_app.config["UPLOAD_FOLDER"], det.image_path)
    db.session.delete(det)
    db.session.commit()
    flash("Record deleted.", "info")
    return redirect(url_for("dashboard.history"))


@bp.route("/detection/<int:det_id>/advisory/stream", methods=["POST"])
@login_required
def stream_advisory(det_id):
    det = _own(det_id)
    messages, srcs = advisory_service.prepare(det)
    cfg = dict(current_app.config)

    def gen():
        parts = []
        try:
            for piece in advisory_service.llm_service.chat_stream(messages, cfg):
                parts.append(piece)
                yield piece
            text = "".join(parts).strip()
            if not text:
                raise LLMError("The LLM returned an empty answer.")
            advisory_service.save(db.session.get(DiseaseDetection, det_id), text, srcs)
        except LLMError as e:
            yield "\n[[ERROR]]" + str(e)
        except Exception:
            current_app.logger.exception("Advisory streaming failed")
            yield "\n[[ERROR]]Advisory generation failed. See server log."

    return Response(stream_with_context(gen()), mimetype="text/plain",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
