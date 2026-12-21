"""Config-driven classifier: preprocessing -> adapter inference -> postprocessing.
One loaded model per crop, created lazily, reused, and reloaded if the file changes."""
import json
import threading
from pathlib import Path

import numpy as np
from PIL import Image

from ml_models import model_config
from .model_adapters import ADAPTERS, ModelError

ROOT = Path(__file__).resolve().parents[2]
_cache, _lock = {}, threading.Lock()


def _abs(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def load_class_names(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ModelError(f"Class names file not found: {path}")
    except ValueError as e:
        raise ModelError(f"Class names file is not valid JSON ({path}): {e}")
    if isinstance(data, dict):
        data = [data[k] for k in sorted(data, key=lambda k: int(k))]
    if not isinstance(data, list) or not data:
        raise ModelError(f"Class names file must hold a non-empty list or dict: {path}")
    return [str(x) for x in data]


def get_config(crop_key):
    cfg = model_config.CROP_MODELS.get(crop_key)
    if cfg is None:
        raise ModelError(f"No model configured for crop '{crop_key}' in ml_models/model_config.py")
    return cfg


def model_status(crop_key):
    """Cheap check (no loading) used by the UI: (ok, message)."""
    try:
        cfg = get_config(crop_key)
    except ModelError as e:
        return False, str(e)
    if cfg["framework"] not in ADAPTERS:
        return False, f"Unknown framework '{cfg['framework']}'."
    for key, label in (("model_path", "Model file"), ("class_names_path", "Class names file")):
        if not _abs(cfg[key]).is_file():
            return False, f"{label} not found: {cfg[key]}. Place your trained file there (see README)."
    return True, "Ready"


class Classifier:
    def __init__(self, crop_key, cfg):
        self.crop_key, self.cfg = crop_key, dict(cfg)
        self.path = _abs(cfg["model_path"])
        self.mtime = self.path.stat().st_mtime
        self.classes = load_class_names(_abs(cfg["class_names_path"]))
        self.cfg["_num_classes"] = len(self.classes)
        self.adapter = ADAPTERS[cfg["framework"]](self.cfg, self.path)
        self.adapter.load()

    # --- preprocessing ---
    def preprocess(self, image_path):
        size = int(self.cfg["image_size"])
        img = Image.open(image_path).convert("RGB").resize((size, size), Image.BILINEAR)
        arr = np.asarray(img, dtype=np.float32) / float(self.cfg.get("scale", 255.0))
        if self.cfg.get("mean") is not None:
            arr = arr - np.array(self.cfg["mean"], dtype=np.float32)
        if self.cfg.get("std") is not None:
            arr = arr / np.array(self.cfg["std"], dtype=np.float32)
        return arr[None, ...].astype(np.float32)

    # --- postprocessing ---
    def to_probs(self, raw):
        mode = self.cfg.get("output", "auto")
        raw = raw.astype(np.float64)
        is_prob = raw.min() >= 0 and raw.max() <= 1 and abs(raw.sum() - 1) < 1e-3
        if mode == "probabilities" or (mode == "auto" and is_prob):
            return raw
        e = np.exp(raw - raw.max())
        return e / e.sum()

    def predict(self, image_path):
        raw = self.adapter.predict(self.preprocess(image_path))
        if raw.shape[0] != len(self.classes):
            raise ModelError(
                f"Model outputs {raw.shape[0]} values but the class names file lists "
                f"{len(self.classes)} classes. Fix classes.json or the model.")
        probs = self.to_probs(raw)
        order = np.argsort(probs)[::-1]
        top = [{"label": self.classes[i], "confidence": float(probs[i])} for i in order[:5]]
        conf = top[0]["confidence"]
        uncertain = conf < float(self.cfg.get("confidence_threshold", 0.6))
        return {
            "top_class": top[0]["label"], "confidence": conf, "is_uncertain": uncertain,
            "predicted_disease": "Uncertain / Unknown" if uncertain else top[0]["label"],
            "top": top, "model_name": self.cfg.get("model_name", crop_key_title(self.crop_key)),
            "model_version": str(self.cfg.get("model_version", "")),
        }


def crop_key_title(k):
    return f"{k.title()} disease model"


def get_classifier(crop_key):
    ok, msg = model_status(crop_key)
    if not ok:
        raise ModelError(msg)
    cfg = get_config(crop_key)
    mtime = _abs(cfg["model_path"]).stat().st_mtime
    with _lock:
        c = _cache.get(crop_key)
        if c is None or c.mtime != mtime or c.cfg.get("model_path") != cfg["model_path"]:
            _cache[crop_key] = c = Classifier(crop_key, cfg)   # loaded only when first needed
        return c


def classify(crop_key, image_path):
    return get_classifier(crop_key).predict(image_path)


def clear_cache():
    with _lock:
        _cache.clear()
