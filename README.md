# Intelligent Crop Risk and Advisory Management

A web app that helps farmers spot crop disease and weather risks early. 
Cotton and soybean are the demo crops. More crops can be added.

## Features

- Enter crop type, location, farm details and crop stage
- Analyse weather with a 3-day forecast from the Open-Meteo API
- Identify risks: excessive rainfall, high temperature, strong wind and thunderstorms
- Detect leaf disease from a photo, with top 5 probabilities and an "uncertain" flag
- Show risk levels with reasons, adjusted for sensitive crop stages
- Generate crop-care advice in English, Hindi or Marathi
- Send alerts by push notification (ntfy) and optional SMS (Twilio)
- View everything on an easy dashboard: crop picker, risk counts, weather, history and comparison
- Secure login, CSRF protection and password reset

## Tech Stack

| Layer | Tools |
|---|---|
| Frontend | Jinja2, Bootstrap 5.3.3, JavaScript, CSS |
| Backend | Python, Flask, Flask-Login, Flask-WTF, SQLAlchemy |
| Database | MySQL (PyMySQL), SQLite for tests |
| Vision models | PyTorch: EfficientNet-B0 (cotton), MobileNetV3-Small (soybean) |
| Advisory | Ollama (Gemma 3 4B), TF-IDF retrieval |
| Services | Open-Meteo, ntfy, Twilio |

## Architecture

A server-rendered, layered Flask application: Jinja2 views, a service layer and SQLAlchemy ORM persistence over MySQL.

```mermaid
flowchart TB
  UI[Presentation: Jinja2, Bootstrap, JavaScript] --> APP[Application: Flask routes]
  APP --> SVC[Service layer]
  SVC --> CV[CNN inference: PyTorch]
  SVC --> RE[Rule-based risk engine]
  SVC --> RAG[TF-IDF RAG] --> LLM[Gemma 3 via Ollama]
  SVC --> EXT[Open-Meteo, ntfy, Twilio]
  APP --> DB[(MySQL via SQLAlchemy ORM)]
```

### Request pipeline

```mermaid
flowchart LR
  A[Authenticate] --> B[Image validation] --> C[CNN inference] --> D[Risk scoring] --> E[Persist detection]
  E --> F[Context retrieval + live weather] --> G[Streaming LLM response] --> H[Persist advisory]
```

### Alert pipeline

```mermaid
flowchart LR
  A[Background scheduler thread] --> B[Weather API] --> C[Threshold rules] --> D[ntfy / SMS] --> E[Alert log]
```

### Design concepts

- **Lightweight CNNs:** EfficientNet-B0 and MobileNetV3-Small
- **Model adapters:** a model loader with a separate adapter for each framework
- **Hybrid decision system:** deep learning classifies the disease, deterministic rules score the risk
- **Retrieval-augmented generation:** TF-IDF retrieval adds context from knowledge files to the LLM prompt
- **Streaming inference:** the advisory appears as it is generated, with a JSON option
- **Security:** scrypt password hashing, CSRF tokens and session management with Flask-Login
- **Configuration-driven crops:** model settings are kept in `model_config.py`
- **Testing:** pytest with SQLite and stubbed services

## Modules

| Module | What it does |
|---|---|
| Auth | Register, login, logout, scrypt password hashing, password reset |
| Farmer | Profile, farm data and geocoding |
| Dashboard | Crop picker, risk counts, history and comparison |
| Detection | Upload, inference, streaming or JSON advisory, image viewing and deletion |
| Weather | Forecast card, manual check, test notification and background scheduler |
| Services | Model loading, image check, risk engine, retrieval, LLM client, notifications |
| Core | Configuration, database models, auto-migration and seed commands |

## Supported Classes

- **Cotton (6):** Aphids, Army worm, Bacterial Blight, Healthy, Powdery Mildew, Target spot
- **Soybean (5):** Bacterial Blight, Cercospora Leaf Blight, Healthy, Rust, Sudden Death Syndrome

## Risk Rules

| Condition | Medium | High | Critical |
|---|---|---|---|
| Rain in 24 h | 15.6 mm (60%+ chance) | 64.5 mm | 115.6 mm |
| Daily maximum temperature | – | 40 °C | 45 °C |
| Wind | 40 km/h | 60 km/h | – |
| Thunderstorm | – | Yes | – |

Disease risk: an uncertain result is Medium and a healthy leaf is Low. Otherwise the severity file applies (default Medium), raised one level in sensitive crop stages.

## Getting Started

You need Python, MySQL and [Ollama](https://ollama.com).

```bash
git clone <repository-url>
cd <project-folder>
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
ollama pull gemma3:4b
```

Create a MySQL database, add your database and service settings to `.env`, then start the app:

```bash
flask run
```

Open http://127.0.0.1:5000. Uploads must be JPG or PNG, up to 8 MB and at least 32 px.

## Adding a Crop

1. Add its settings to `model_config.py`.
2. Add model weights, a class list (JSON) and an optional severity file.
3. Register the crop in `models.py` or the database.
4. Add an icon (SVG) and knowledge base files.
