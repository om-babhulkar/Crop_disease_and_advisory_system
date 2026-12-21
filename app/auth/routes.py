import smtplib
from email.message import EmailMessage
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_user, logout_user, login_required, current_user
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from ..extensions import db
from ..forms import RegisterForm, LoginForm, ForgotForm, ResetForm
from ..models import User, FarmerProfile

bp = Blueprint("auth", __name__)


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="pwd-reset")


def _safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else None


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(username=form.username.data.strip(), email=form.email.data.strip().lower())
        user.set_password(form.password.data)
        user.profile = FarmerProfile(full_name=form.full_name.data.strip())
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Account created. Please complete your farmer profile.", "success")
        return redirect(url_for("farmer.profile"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = LoginForm()
    if form.validate_on_submit():
        ident = form.identifier.data.strip()
        user = User.query.filter((User.email.ilike(ident)) | (User.username == ident)).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            return redirect(_safe_next(request.args.get("next")) or url_for("dashboard.index"))
        flash("Invalid credentials.", "danger")
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


def _send_reset(user, link):
    c = current_app.config
    if not c["MAIL_SERVER"]:
        current_app.logger.warning("PASSWORD RESET LINK for %s: %s", user.email, link)
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = "Reset your password", c["MAIL_FROM"], user.email
    msg.set_content(f"Use this link within 1 hour to reset your password:\n{link}")
    with smtplib.SMTP(c["MAIL_SERVER"], c["MAIL_PORT"], timeout=20) as s:
        s.starttls()
        if c["MAIL_USERNAME"]:
            s.login(c["MAIL_USERNAME"], c["MAIL_PASSWORD"])
        s.send_message(msg)


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    form = ForgotForm()
    if form.validate_on_submit():
        user = User.query.filter(User.email.ilike(form.email.data.strip())).first()
        if user:
            token = _serializer().dumps({"id": user.id, "h": user.password_hash[-12:]})
            try:
                _send_reset(user, url_for("auth.reset", token=token, _external=True))
            except Exception:
                current_app.logger.exception("Could not send reset email")
        flash("If that email is registered, a reset link has been sent.", "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot.html", form=form)


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    try:
        data = _serializer().loads(token, max_age=current_app.config["RESET_TOKEN_MAX_AGE"])
    except (BadSignature, SignatureExpired):
        flash("Reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot"))
    user = db.session.get(User, data["id"])
    if not user or user.password_hash[-12:] != data["h"]:   # token is single-use
        flash("Reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot"))
    form = ResetForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        db.session.commit()
        flash("Password updated. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", form=form)
