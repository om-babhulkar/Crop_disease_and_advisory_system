from flask_wtf import FlaskForm
from flask_login import current_user
from wtforms import (StringField, PasswordField, BooleanField, SelectField, FloatField,
                     DateField, TextAreaField)
from wtforms.validators import (DataRequired, Email, Length, EqualTo, Regexp, Optional,
                                ValidationError)
from .models import User

LANGS = [("English", "English"), ("Marathi", "मराठी (Marathi)"), ("Hindi", "हिंदी (Hindi)")]
SOIL = ["", "Black (Regur)", "Red", "Alluvial", "Laterite", "Sandy loam", "Clay loam", "Other"]
IRRIG = ["", "Rainfed", "Drip", "Sprinkler", "Flood/Furrow", "Canal", "Other"]
WATER = ["", "Adequate", "Limited", "Scarce"]
STAGE = ["", "Germination", "Seedling", "Vegetative", "Flowering", "Boll formation", "Pod formation",
         "Pod filling", "Maturity"]
opt = lambda items: [(i, i or "Not specified") for i in items]


class RegisterForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    username = StringField("Username", validators=[
        DataRequired(), Regexp(r"^[A-Za-z0-9_]{3,50}$", message="3-50 letters, digits or underscore.")])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password", "Passwords must match.")])

    def validate_username(self, f):
        if User.query.filter(User.username.ilike(f.data)).first():
            raise ValidationError("This username is already taken.")

    def validate_email(self, f):
        if User.query.filter(User.email.ilike(f.data)).first():
            raise ValidationError("This email is already registered.")


class LoginForm(FlaskForm):
    identifier = StringField("Email or username", validators=[DataRequired()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Keep me signed in")


class ForgotForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])


class ResetForm(FlaskForm):
    password = PasswordField("New password", validators=[DataRequired(), Length(min=8, max=128)])
    confirm = PasswordField("Confirm password", validators=[DataRequired(), EqualTo("password", "Passwords must match.")])


class ProfileForm(FlaskForm):
    full_name = StringField("Full name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    state = StringField("State", default="Maharashtra", validators=[DataRequired(), Length(max=60)])
    district = StringField("District", validators=[DataRequired(), Length(max=80)])
    taluka = StringField("Taluka", validators=[DataRequired(), Length(max=80)])
    village = StringField("Village", validators=[DataRequired(), Length(max=80)])
    farm_location = StringField("Farm location (survey no. / landmark)", validators=[DataRequired(), Length(max=255)])
    preferred_language = SelectField("Preferred language", choices=LANGS)
    mobile_number = StringField("Mobile number", validators=[Optional(), Regexp(r"^\+?[0-9 ]{10,15}$", message="Enter a valid mobile number, e.g. 9876543210.")])
    latitude = FloatField("Farm latitude (optional)", validators=[Optional()])
    longitude = FloatField("Farm longitude (optional)", validators=[Optional()])
    alerts_enabled = BooleanField("Send me weather alerts", default=True)
    # optional agricultural information
    farm_size = FloatField("Farm size", validators=[Optional()])
    farm_size_unit = SelectField("Unit", choices=[("acres", "acres"), ("hectares", "hectares")], validators=[Optional()])
    soil_type = SelectField("Soil type", choices=opt(SOIL), validators=[Optional()])
    irrigation_method = SelectField("Irrigation method", choices=opt(IRRIG), validators=[Optional()])
    water_availability = SelectField("Water availability", choices=opt(WATER), validators=[Optional()])
    watering_frequency = StringField("Irrigation amount / frequency", validators=[Optional(), Length(max=120)])
    fertilizers_used = TextAreaField("Fertilizers used", validators=[Optional(), Length(max=1000)])
    pesticides_used = TextAreaField("Pesticides used", validators=[Optional(), Length(max=1000)])
    previous_crops = TextAreaField("Previous crop history", validators=[Optional(), Length(max=1000)])
    sowing_date = DateField("Sowing date", validators=[Optional()])
    growth_stage = SelectField("Current growth stage", choices=opt(STAGE), validators=[Optional()])
    recent_weather = TextAreaField("Recent weather (your observation)", validators=[Optional(), Length(max=500)])

    def validate_email(self, f):
        other = User.query.filter(User.email.ilike(f.data), User.id != current_user.id).first()
        if other:
            raise ValidationError("This email is used by another account.")
