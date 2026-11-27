"""
Weather API - Flask backend
- Weather data : Open-Meteo (free, no API key needed)
- MySQL        : stores search history (structured data)
- MongoDB      : stores raw API response logs (flexible JSON documents)
- Frontend     : served from ../frontend
"""
import os
from datetime import datetime, timezone

import mysql.connector
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from pymongo import MongoClient, DESCENDING

load_dotenv()

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather code -> (description, sky theme used by the frontend)
WEATHER_CODES = {
    0: ("Clear sky", "clear"), 1: ("Mostly clear", "clear"),
    2: ("Partly cloudy", "cloudy"), 3: ("Overcast", "cloudy"),
    45: ("Fog", "fog"), 48: ("Rime fog", "fog"),
    51: ("Light drizzle", "rain"), 53: ("Drizzle", "rain"), 55: ("Heavy drizzle", "rain"),
    61: ("Light rain", "rain"), 63: ("Rain", "rain"), 65: ("Heavy rain", "rain"),
    71: ("Light snow", "snow"), 73: ("Snow", "snow"), 75: ("Heavy snow", "snow"),
    80: ("Rain showers", "rain"), 81: ("Rain showers", "rain"), 82: ("Violent showers", "rain"),
    95: ("Thunderstorm", "storm"), 96: ("Thunderstorm, hail", "storm"), 99: ("Severe thunderstorm", "storm"),
}


def describe(code):
    return WEATHER_CODES.get(code, ("Unknown", "cloudy"))


# ---------------------------------------------------------------- MySQL
def mysql_config(with_db=True):
    cfg = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", 3306)),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
    }
    if with_db:
        cfg["database"] = os.getenv("MYSQL_DATABASE", "weather_db")
    return cfg


def init_mysql():
    """Create database and table if they do not exist yet."""
    db_name = os.getenv("MYSQL_DATABASE", "weather_db")
    conn = mysql.connector.connect(**mysql_config(with_db=False))
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
    cur.execute(f"USE `{db_name}`")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS search_history (
            id INT AUTO_INCREMENT PRIMARY KEY,
            city VARCHAR(120) NOT NULL,
            country VARCHAR(120),
            latitude DOUBLE,
            longitude DOUBLE,
            temperature DOUBLE,
            conditions VARCHAR(60),
            searched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    cur.close()
    conn.close()


def save_history(place, current, conditions):
    try:
        conn = mysql.connector.connect(**mysql_config())
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO search_history
               (city, country, latitude, longitude, temperature, conditions)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (place["name"], place.get("country"), place["latitude"],
             place["longitude"], current["temperature_2m"], conditions),
        )
        conn.commit()
        cur.close()
        conn.close()
        return True
    except Exception as exc:
        app.logger.warning("MySQL unavailable: %s", exc)
        return False


# -------------------------------------------------------------- MongoDB
_mongo = None


def mongo_logs():
    global _mongo
    if _mongo is None:
        _mongo = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"),
                             serverSelectionTimeoutMS=2000)
    return _mongo[os.getenv("MONGO_DATABASE", "weather_db")]["api_logs"]


def save_log(query, raw):
    try:
        mongo_logs().insert_one({
            "query": query,
            "raw_response": raw,
            "created_at": datetime.now(timezone.utc),
        })
        return True
    except Exception as exc:
        app.logger.warning("MongoDB unavailable: %s", exc)
        return False


# --------------------------------------------------------------- Routes
@app.route("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/api/weather")
def weather():
    city = (request.args.get("city") or "").strip()
    if not city:
        return jsonify(error="Enter a city name."), 400

    try:
        geo = requests.get(GEO_URL, params={"name": city, "count": 1}, timeout=10).json()
        if not geo.get("results"):
            return jsonify(error=f"No city found for \"{city}\". Check the spelling."), 404
        place = geo["results"][0]

        raw = requests.get(FORECAST_URL, params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                       "weather_code,wind_speed_10m,pressure_msl",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_probability_max",
            "timezone": "auto",
            "forecast_days": 5,
        }, timeout=10).json()
    except requests.RequestException:
        return jsonify(error="Weather service is unreachable. Check your internet connection."), 502

    current = raw["current"]
    text, sky = describe(current["weather_code"])

    daily = raw["daily"]
    forecast = []
    for i, day in enumerate(daily["time"]):
        d_text, d_sky = describe(daily["weather_code"][i])
        forecast.append({
            "date": day,
            "conditions": d_text,
            "sky": d_sky,
            "max": daily["temperature_2m_max"][i],
            "min": daily["temperature_2m_min"][i],
            "rain_chance": daily["precipitation_probability_max"][i],
        })

    mysql_ok = save_history(place, current, text)
    mongo_ok = save_log(city, raw)

    return jsonify(
        city=place["name"],
        country=place.get("country", ""),
        region=place.get("admin1", ""),
        current={
            "temperature": current["temperature_2m"],
            "feels_like": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "wind": current["wind_speed_10m"],
            "pressure": current["pressure_msl"],
            "conditions": text,
            "sky": sky,
        },
        forecast=forecast,
        saved={"mysql": mysql_ok, "mongodb": mongo_ok},
    )


@app.route("/api/history")
def history():
    try:
        conn = mysql.connector.connect(**mysql_config())
        cur = conn.cursor(dictionary=True)
        cur.execute("""SELECT id, city, country, temperature, conditions, searched_at
                       FROM search_history ORDER BY id DESC LIMIT 10""")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        for r in rows:
            r["searched_at"] = r["searched_at"].isoformat()
        return jsonify(rows)
    except Exception as exc:
        return jsonify(error=f"MySQL not available: {exc}"), 503


@app.route("/api/history", methods=["DELETE"])
def clear_history():
    try:
        conn = mysql.connector.connect(**mysql_config())
        cur = conn.cursor()
        cur.execute("TRUNCATE TABLE search_history")
        conn.commit()
        cur.close()
        conn.close()
        return jsonify(message="History cleared.")
    except Exception as exc:
        return jsonify(error=f"MySQL not available: {exc}"), 503


@app.route("/api/logs")
def logs():
    try:
        col = mongo_logs()
        docs = col.find({}, {"query": 1, "created_at": 1}).sort("created_at", DESCENDING).limit(10)
        items = [{"query": d["query"], "created_at": d["created_at"].isoformat()} for d in docs]
        return jsonify(total=col.count_documents({}), recent=items)
    except Exception as exc:
        return jsonify(error=f"MongoDB not available: {exc}"), 503


@app.route("/api/health")
def health():
    status = {"api": True, "mysql": False, "mongodb": False}
    try:
        mysql.connector.connect(**mysql_config()).close()
        status["mysql"] = True
    except Exception:
        pass
    try:
        mongo_logs().database.client.admin.command("ping")
        status["mongodb"] = True
    except Exception:
        pass
    return jsonify(status)


if __name__ == "__main__":
    try:
        init_mysql()
        print("MySQL ready.")
    except Exception as exc:
        print(f"MySQL not available (weather will still work): {exc}")
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
