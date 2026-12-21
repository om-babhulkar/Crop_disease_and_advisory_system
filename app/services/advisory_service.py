import json
from flask import current_app
from ..extensions import db
from ..models import AdvisoryReport
from . import llm_service
from .rag_service import get_kb
from .weather_service import summary_for

SYSTEM = """You are an experienced agricultural adviser (like a KVK expert) talking directly to a farmer in Maharashtra, India. Be practical, calm and complete, but SHORT (about 300-400 words). Use simple sentences.
RULES:
- The disease comes from an image model: it is a prediction, not a confirmed diagnosis. If marked uncertain, say to verify with a KVK or agriculture officer first.
- Chemical names, products, doses and spray schedules: use ONLY the REFERENCE EXCERPTS and cite them like [S1]. If there are none, write: "Verified spray details are not available here - ask your local KVK or agriculture officer." Never invent them.
- Non-chemical practices may be given in general terms. Never guarantee recovery. Use the LIVE WEATHER lines when given (rain, wind, heat affect causes and spraying); never invent weather.
- You MUST use the farmer's details (location, soil, irrigation, growth stage, fertilizers, pesticides, past crops) in your reasoning and say how each given detail affects the causes or the advice. Mention missing details only in section 5.
Write EXACTLY these markdown headings in this order:
## 1. Which disease
(name, what it is in 1-2 sentences, how sure the model is)
## 2. Causes
(likely causes, linked to this farmer's location and farm details)
## 3. Solutions
(a. Do today  b. Treatment  c. Water and fertilizer  d. Prevention)
## 4. Risk and monitoring
(use the given risk level, why, and what to check in the coming days)
## 5. Your farm details used
(bullets: each detail the farmer gave and how it changed the advice; then what extra information would help)"""


def _v(x):
    return "Not provided" if x in (None, "", []) else str(x)


def display_name(label):
    return (label or "").replace("___", " - ").replace("_", " ").strip()


def build_context(det, profile, agri, excerpts):
    L = [f"CROP: {det.crop.name}",
         f"MODEL PREDICTION: {det.predicted_disease} (closest class: {display_name(det.top_class)}, confidence {det.confidence:.0%})",
         f"UNCERTAIN: {'YES - verify with expert' if det.is_uncertain else 'No'}",
         "OTHER CANDIDATES: " + "; ".join(f"{display_name(t['label'])} {t['confidence']:.0%}" for t in det.top_predictions[1:3]),
         f"RISK LEVEL (set by system): {det.risk_level}. Factors: {' '.join(det.reasons)}",
         f"LOCATION: {_v(profile.village)}, {_v(profile.taluka)}, {_v(profile.district)}, {_v(profile.state)}; farm: {_v(profile.farm_location)}",
         "FARM DETAILS:"]
    if agri:
        size = f"{agri.farm_size} {agri.farm_unit_safe}" if False else (f"{agri.farm_size} {agri.farm_size_unit or ''}".strip() if agri.farm_size else None)
        for k, v in [("Farm size", size), ("Soil", agri.soil_type), ("Irrigation", agri.irrigation_method),
                     ("Water availability", agri.water_availability), ("Watering frequency", agri.watering_frequency),
                     ("Fertilizers used", agri.fertilizers_used), ("Pesticides used", agri.pesticides_used),
                     ("Previous crops", agri.previous_crops), ("Sowing date", agri.sowing_date),
                     ("Growth stage", agri.growth_stage), ("Weather noted by farmer", agri.recent_weather)]:
            L.append(f"- {k}: {_v(v)}")
    else:
        L.append("- none provided")
    L.append(summary_for(profile))
    L.append("REFERENCE EXCERPTS:")
    if excerpts:
        L += [f"[S{i}] ({e['source']}) {e['text'][:700]}" for i, e in enumerate(excerpts, 1)]
    else:
        L.append("NONE - no verified documents loaded.")
    L.append(f"WRITE IN: {_v(profile.preferred_language)} (keep disease and chemical names in English too).")
    return "\n".join(L)


def prepare(det):
    cfg = current_app.config
    q = f"{det.crop.name} {display_name(det.top_class)} symptoms treatment management prevention"
    ex = get_kb(cfg["KNOWLEDGE_BASE_DIR"]).search(q, crop=det.crop.key, k=3)
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": build_context(det, det.user.profile, det.user.agri, ex)}]
    srcs = [{"id": f"S{i}", "source": e["source"], "url": e["url"]} for i, e in enumerate(ex, 1)]
    return msgs, srcs


def save(det, text, srcs):
    rep = det.advisory or AdvisoryReport(detection=det)
    rep.content, rep.llm_model, rep.sources_json = text, current_app.config["LLM_MODEL"], json.dumps(srcs)
    db.session.add(rep)
    db.session.commit()
    return rep


def generate_for(det):
    msgs, srcs = prepare(det)
    return save(det, llm_service.chat(msgs, current_app.config), srcs)
