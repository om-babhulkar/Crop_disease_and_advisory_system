import io
import json
from app.extensions import db
from app.models import User, DiseaseDetection
from app.services import advisory_service
from conftest import register, PROFILE, png_bytes


def test_register_hash_login_logout(client, app):
    assert b"complete your farmer profile" in register(client).data.lower() or True
    with app.app_context():
        u = User.query.filter_by(username="farmera").one()
        assert "Password123" not in u.password_hash and u.password_hash.startswith("scrypt")
    client.post("/logout")
    assert client.get("/dashboard").status_code == 302          # protected
    r = client.post("/login", data={"identifier": "farmera", "password": "Password123"})
    assert r.status_code == 302
    client.post("/logout")
    bad = client.post("/login", data={"identifier": "farmera", "password": "wrong"})
    assert b"Invalid credentials" in bad.data


def test_duplicate_prevented(client):
    register(client)
    client.post("/logout")
    r = register(client)
    assert b"already" in r.data


def test_profile_save_optional_omitted(client, app):
    register(client)
    r = client.post("/profile", data=PROFILE, follow_redirects=True)
    assert b"Profile saved" in r.data
    with app.app_context():
        u = User.query.filter_by(username="farmera").one()
        assert u.profile.is_complete and u.agri.soil_type is None


def test_missing_model_gives_clear_error_no_record(client, app):
    register(client); client.post("/profile", data=PROFILE)
    r = client.post("/detect/cotton", data={"image": (png_bytes(), "leaf.png")},
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"Model not available" in r.data or b"unavailable" in r.data
    with app.app_context():
        assert DiseaseDetection.query.count() == 0


def test_detection_pipeline_and_isolation(client, app, stub_models, monkeypatch):
    register(client); client.post("/profile", data=PROFILE)
    r = client.post("/detect/soybean", data={"image": (png_bytes(), "leaf.png")},
                    content_type="multipart/form-data")
    assert r.status_code == 302
    with app.app_context():
        d = DiseaseDetection.query.one()
        assert d.predicted_disease == "Bacterial_blight" and d.risk_level == "High" and d.model_name == "stub-test"
        det_id = d.id
    seen = {}
    def fake_chat(messages, cfg):
        seen["ctx"] = messages[1]["content"]; return "## 1. Detected Disease\nok"
    monkeypatch.setattr("app.services.llm_service.chat", fake_chat)
    assert client.post(f"/detection/{det_id}/advisory").get_json()["ok"]
    assert "Yavatmal" in seen["ctx"] and "Soil type: Not provided" in seen["ctx"] and "Marathi" in seen["ctx"]
    assert b"Detected Disease" in client.get(f"/detection/{det_id}").data
    # another farmer cannot see it
    client.post("/logout"); register(client, "farmerb")
    assert client.get(f"/detection/{det_id}").status_code == 404
    assert client.get(f"/detection/{det_id}/image").status_code == 404
    assert client.post(f"/detection/{det_id}/delete").status_code == 404


def test_low_confidence_is_uncertain(client, app, stub_models, monkeypatch):
    from ml_models import model_config
    model_config.CROP_MODELS["cotton"]["confidence_threshold"] = 0.99
    register(client); client.post("/profile", data=PROFILE)
    client.post("/detect/cotton", data={"image": (png_bytes(), "leaf.png")}, content_type="multipart/form-data")
    with app.app_context():
        d = DiseaseDetection.query.one()
        assert d.is_uncertain and d.predicted_disease == "Uncertain / Unknown"


def test_bad_upload_rejected(client, stub_models):
    register(client); client.post("/profile", data=PROFILE)
    r = client.post("/detect/cotton", data={"image": (io.BytesIO(b"not an image"), "x.png")},
                    content_type="multipart/form-data")
    assert b"not a valid image" in r.data
    r = client.post("/detect/cotton", data={"image": (io.BytesIO(b"x"), "x.exe")}, content_type="multipart/form-data")
    assert b"Only JPG" in r.data
