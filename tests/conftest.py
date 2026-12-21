import json
import sys
from pathlib import Path
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.config import Config
from app.extensions import db
from app.services import model_loader
from app.services.model_adapters import BaseAdapter, register_adapter
from ml_models import model_config


class StubAdapter(BaseAdapter):
    """TEST-ONLY adapter used to exercise the pipeline without real weights. Never registered in the app."""
    def load(self): self.model = True
    def predict(self, batch): return np.array([0.2, 4.0, 0.1], dtype=np.float32)


@pytest.fixture()
def app(tmp_path):
    class T(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = "sqlite://"
        WTF_CSRF_ENABLED = False
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        KNOWLEDGE_BASE_DIR = str(tmp_path / "kb")
        SQLALCHEMY_ENGINE_OPTIONS = {}
    a = create_app(T)
    yield a
    with a.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def stub_models(tmp_path, monkeypatch):
    register_adapter("stub", StubAdapter)
    mdir = tmp_path / "m"; mdir.mkdir()
    (mdir / "w.bin").write_bytes(b"x")
    (mdir / "c.json").write_text(json.dumps(["Healthy", "Bacterial_blight", "Leaf_spot"]))
    (mdir / "i.json").write_text(json.dumps({"Bacterial_blight": {"severity": "High"}}))
    cfg = {"framework": "stub", "model_path": str(mdir / "w.bin"), "class_names_path": str(mdir / "c.json"),
           "image_size": 32, "scale": 255.0, "mean": None, "std": None, "output": "auto",
           "confidence_threshold": 0.6, "model_name": "stub-test", "model_version": "t",
           "disease_info_path": str(mdir / "i.json")}
    monkeypatch.setattr(model_config, "CROP_MODELS", {"cotton": dict(cfg), "soybean": dict(cfg)})
    model_loader.clear_cache()
    yield
    model_loader.clear_cache()


def register(client, name="farmera", email=None):
    return client.post("/register", data={"full_name": name.upper(), "username": name,
        "email": email or ("a@x.com" if name == "farmera" else f"{name}@x.com"), "password": "Password123", "confirm": "Password123"},
        follow_redirects=True)


PROFILE = {"full_name": "Farmer A", "email": "a@x.com", "state": "Maharashtra", "district": "Yavatmal",
           "taluka": "Kelapur", "village": "Vill", "farm_location": "Near temple",
           "preferred_language": "Marathi", "farm_size_unit": "acres", "soil_type": "",
           "irrigation_method": "", "water_availability": "", "growth_stage": ""}


def png_bytes():
    import io
    b = io.BytesIO(); Image.new("RGB", (64, 64), (30, 140, 40)).save(b, "PNG"); b.seek(0); return b
