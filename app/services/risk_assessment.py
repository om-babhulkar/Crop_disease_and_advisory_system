"""Transparent, rule-based risk level (Low/Medium/High/Critical). The LLM explains it but does not set it.
Per-disease severity comes from the optional disease_info.json next to your model; nothing is invented."""
import json
from pathlib import Path
from .model_loader import _abs, get_config

LEVELS = ["Low", "Medium", "High", "Critical"]
SENSITIVE_STAGES = ("flower", "boll", "pod", "grain fill", "seed")


def _severity(crop_key, label):
    try:
        p = _abs(get_config(crop_key).get("disease_info_path", ""))
        if p.is_file():
            info = json.loads(Path(p).read_text(encoding="utf-8"))
            sev = (info.get(label) or {}).get("severity")
            if sev in LEVELS:
                return sev, f"Severity of '{label}' taken from disease_info.json."
    except (ValueError, OSError):
        pass
    return None, None


def is_healthy(label):
    return "healthy" in (label or "").lower()


def assess(crop_key, result, agri=None):
    reasons = []
    label = result["top_class"]
    if result["is_uncertain"]:
        reasons.append("Prediction confidence is low; the result is uncertain. Expert verification is advised.")
        return "Medium", reasons + ["Medium is a precautionary level until the disease is confirmed."]
    if is_healthy(label):
        return "Low", [f"Model predicts a healthy leaf ({result['confidence']:.0%} confidence)."]
    level, why = _severity(crop_key, label)
    if level is None:
        level = "Medium"
        why = "No severity data configured for this disease; default Medium applied."
    reasons.append(why)
    stage = (getattr(agri, "growth_stage", "") or "").lower()
    if stage and any(s in stage for s in SENSITIVE_STAGES) and level != "Critical":
        level = LEVELS[LEVELS.index(level) + 1]
        reasons.append(f"Crop is at a yield-sensitive stage ('{agri.growth_stage}'); risk raised one level.")
    return level, reasons
