"""Open-Meteo weather + geocoding (free, no API key; free tier is for non-commercial use)."""
import threading
import time
import requests

GEO = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
TTL = 1800
_cache, _lock = {}, threading.Lock()
RANK = {"Medium": 1, "High": 2, "Critical": 3}
CODES = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
         51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
         80: "Rain showers", 81: "Rain showers", 82: "Violent rain showers", 95: "Thunderstorm",
         96: "Thunderstorm with hail", 99: "Thunderstorm with hail"}


def describe(code):
    return CODES.get(code, "Unknown")


def geocode(village, taluka, district, state="Maharashtra"):
    """Return (lat, lon, note) or None. Tries village, then taluka, then district."""
    d = (district or "").lower()
    for level, name in (("village", village), ("taluka", taluka), ("district", district)):
        if not name:
            continue
        r = requests.get(GEO, params={"name": name, "count": 10, "country_code": "IN", "language": "en"}, timeout=10)
        r.raise_for_status()
        for x in r.json().get("results") or []:
            if (x.get("admin1") or "").lower() != state.lower():
                continue
            if level != "district" and d and d not in (x.get("admin2") or "").lower():
                continue  # same village name in another district - skip
            return x["latitude"], x["longitude"], f"Approximate location matched at {level} level: {x.get('name')}"
    return None


def fetch(lat, lon):
    key = (round(lat, 2), round(lon, 2))
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < TTL:
            return hit[1]
    r = requests.get(FORECAST, params={
        "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "forecast_days": 3,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code",
        "daily": "precipitation_sum,precipitation_probability_max,temperature_2m_max,temperature_2m_min,wind_speed_10m_max,weather_code"},
        timeout=15)
    r.raise_for_status()
    j = r.json()
    c, d = j["current"], j["daily"]
    out = {"current": {"temp": c["temperature_2m"], "humidity": c["relative_humidity_2m"], "rain": c["precipitation"],
                       "wind": c["wind_speed_10m"], "code": c["weather_code"]},
           "daily": [{"date": d["time"][i], "rain": d["precipitation_sum"][i] or 0,
                      "prob": d["precipitation_probability_max"][i] or 0, "tmax": d["temperature_2m_max"][i],
                      "tmin": d["temperature_2m_min"][i], "wind": d["wind_speed_10m_max"][i] or 0,
                      "code": d["weather_code"][i]} for i in range(len(d["time"]))]}
    with _lock:
        _cache[key] = (time.time(), out)
    return out


def evaluate(wx, cfg):
    """Rule-based alerts. Rain classes follow IMD 24h categories (moderate 15.6, heavy 64.5, very heavy 115.6 mm)."""
    out = []
    for d in wx["daily"]:
        day, rain = d["date"], d["rain"]
        if rain >= cfg["ALERT_RAIN_VERY_HEAVY_MM"]:
            out.append(("rain", "Critical", day, f"Very heavy rain expected on {day}: about {rain:.0f} mm. Check field drainage and avoid spraying."))
        elif rain >= cfg["ALERT_RAIN_HEAVY_MM"]:
            out.append(("rain", "High", day, f"Heavy rain expected on {day}: about {rain:.0f} mm. Check field drainage and avoid spraying."))
        elif rain >= cfg["ALERT_RAIN_MODERATE_MM"] and d["prob"] >= 60:
            out.append(("rain", "Medium", day, f"Rain likely on {day}: about {rain:.0f} mm ({d['prob']}% chance). Avoid spraying."))
        if d["wind"] >= cfg["ALERT_WIND_KMH"]:
            out.append(("wind", "High" if d["wind"] >= 60 else "Medium", day, f"Strong wind expected on {day}: up to {d['wind']:.0f} km/h."))
        if d["tmax"] is not None and d["tmax"] >= cfg["ALERT_HEAT_C"]:
            out.append(("heat", "Critical" if d["tmax"] >= 45 else "High", day, f"Very hot day expected on {day}: up to {d['tmax']:.0f} C."))
        if d["code"] in (95, 96, 99):
            out.append(("thunderstorm", "High", day, f"Thunderstorm expected on {day}. Stay safe and avoid field work."))
    return out


def summary_for(profile):
    """Text for the LLM prompt. Never invents weather."""
    if not profile or profile.latitude is None or profile.longitude is None:
        return "LIVE WEATHER: not available (farm location not resolved). Do not assume any."
    try:
        wx = fetch(profile.latitude, profile.longitude)
    except Exception:
        return "LIVE WEATHER: could not be fetched right now. Do not assume any."
    c = wx["current"]
    lines = [f"LIVE WEATHER (Open-Meteo, approximate location): now {c['temp']} C, humidity {c['humidity']}%, "
             f"wind {c['wind']} km/h, {describe(c['code'])}, rain now {c['rain']} mm."]
    for d in wx["daily"]:
        lines.append(f"Forecast {d['date']}: max {d['tmax']} C, min {d['tmin']} C, rain {d['rain']} mm "
                     f"({d['prob']}% chance), wind up to {d['wind']} km/h.")
    return "\n".join(lines)
