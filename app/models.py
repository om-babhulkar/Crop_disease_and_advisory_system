import json
from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    profile = db.relationship("FarmerProfile", uselist=False, back_populates="user",
                              cascade="all, delete-orphan")
    agri = db.relationship("AgriculturalInformation", uselist=False, back_populates="user",
                           cascade="all, delete-orphan")
    detections = db.relationship("DiseaseDetection", back_populates="user",
                                 cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class FarmerProfile(db.Model):
    __tablename__ = "farmer_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    state = db.Column(db.String(60), nullable=False, default="Maharashtra")
    district = db.Column(db.String(80))
    taluka = db.Column(db.String(80))
    village = db.Column(db.String(80))
    farm_location = db.Column(db.String(255))
    preferred_language = db.Column(db.String(20), nullable=False, default="English")
    mobile_number = db.Column(db.String(20))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    location_note = db.Column(db.String(160))
    alerts_enabled = db.Column(db.Boolean, nullable=False, default=True)
    push_topic = db.Column(db.String(60))
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    user = db.relationship("User", back_populates="profile")

    REQUIRED = ("full_name", "state", "district", "taluka", "village", "farm_location",
                "preferred_language")

    @property
    def is_complete(self):
        return all((getattr(self, f) or "").strip() for f in self.REQUIRED)


class AgriculturalInformation(db.Model):
    """All fields optional - never blocks disease detection."""
    __tablename__ = "agricultural_information"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        unique=True, nullable=False)
    farm_size = db.Column(db.Float)
    farm_size_unit = db.Column(db.String(10))
    soil_type = db.Column(db.String(80))
    irrigation_method = db.Column(db.String(80))
    water_availability = db.Column(db.String(80))
    watering_frequency = db.Column(db.String(120))
    fertilizers_used = db.Column(db.Text)
    pesticides_used = db.Column(db.Text)
    previous_crops = db.Column(db.Text)
    sowing_date = db.Column(db.Date)
    growth_stage = db.Column(db.String(80))
    recent_weather = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    user = db.relationship("User", back_populates="agri")

    FIELDS = ("farm_size", "farm_size_unit", "soil_type", "irrigation_method",
              "water_availability", "watering_frequency", "fertilizers_used",
              "pesticides_used", "previous_crops", "sowing_date", "growth_stage",
              "recent_weather")


class CropType(db.Model):
    __tablename__ = "crop_types"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(60), nullable=False)
    description = db.Column(db.String(255))
    image = db.Column(db.String(120))
    active = db.Column(db.Boolean, nullable=False, default=True)


class DiseaseDetection(db.Model):
    __tablename__ = "disease_detections"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crop_types.id"), nullable=False, index=True)
    image_path = db.Column(db.String(255), nullable=False)
    predicted_disease = db.Column(db.String(160), nullable=False)
    top_class = db.Column(db.String(160))
    confidence = db.Column(db.Float, nullable=False)
    is_uncertain = db.Column(db.Boolean, nullable=False, default=False)
    model_name = db.Column(db.String(160), nullable=False)
    model_version = db.Column(db.String(60))
    risk_level = db.Column(db.String(10), nullable=False)
    risk_reasons = db.Column(db.Text)
    probabilities_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    user = db.relationship("User", back_populates="detections")
    crop = db.relationship("CropType")
    advisory = db.relationship("AdvisoryReport", uselist=False, back_populates="detection",
                               cascade="all, delete-orphan")

    @property
    def top_predictions(self):
        return json.loads(self.probabilities_json or "[]")

    @property
    def reasons(self):
        return json.loads(self.risk_reasons or "[]")


class AdvisoryReport(db.Model):
    __tablename__ = "advisory_reports"
    id = db.Column(db.Integer, primary_key=True)
    detection_id = db.Column(db.Integer, db.ForeignKey("disease_detections.id", ondelete="CASCADE"),
                             unique=True, nullable=False)
    content = db.Column(db.Text(length=16777215), nullable=False)
    llm_model = db.Column(db.String(80), nullable=False)
    sources_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    detection = db.relationship("DiseaseDetection", back_populates="advisory")

    @property
    def sources(self):
        return json.loads(self.sources_json or "[]")


class WeatherAlert(db.Model):
    __tablename__ = "weather_alerts"
    __table_args__ = (db.UniqueConstraint("user_id", "alert_type", "alert_date", name="uq_alert"),)
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    alert_type = db.Column(db.String(30), nullable=False)
    severity = db.Column(db.String(10), nullable=False)
    alert_date = db.Column(db.Date, nullable=False)
    message = db.Column(db.Text, nullable=False)
    channels = db.Column(db.String(40))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


DEFAULT_CROPS = [
    ("cotton", "Cotton", "Detect leaf diseases in cotton and get an advisory.", "cotton.svg"),
    ("soybean", "Soybean", "Detect leaf diseases in soybean and get an advisory.", "soybean.svg"),
]


def seed_crops():
    for key, name, desc, img in DEFAULT_CROPS:
        if not CropType.query.filter_by(key=key).first():
            db.session.add(CropType(key=key, name=name, description=desc, image=img))
    db.session.commit()
