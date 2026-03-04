import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

WEATHER_API_KEY = ((os.getenv("OW_API_KEY") or os.getenv("API_WEATHER_KEY")) or "").strip()
BASE_URL = "https://api.openweathermap.org"
REQUEST_TIMEOUT = 20
MAX_RETRIES = 3
RETRY_DELAYS = [1, 2, 4]
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def _api_error(message: str) -> dict[str, str]:
    return {"error": message}


def _request_json(path: str, params: dict[str, Any]) -> tuple[dict | list | None, str | None]:
    if not WEATHER_API_KEY:
        return None, "Не задан OW_API_KEY (или API_WEATHER_KEY) в .env"

    url = f"{BASE_URL}{path}"
    merged_params = dict(params)
    merged_params["appid"] = WEATHER_API_KEY

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=merged_params, timeout=REQUEST_TIMEOUT)
        except requests.RequestException:
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAYS[attempt])
                continue
            return None, "Сетевая ошибка при обращении к API погоды"

        if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAYS[attempt])
            continue

        if response.status_code != 200:
            if response.status_code == 429:
                return None, "Сервис погоды временно перегружен (429), попробуйте позже"
            return None, f"Ошибка API погоды ({response.status_code})"

        try:
            payload = response.json()
        except ValueError:
            return None, "Некорректный ответ API погоды"
        return payload, None

    return None, "Не удалось получить ответ от API погоды"


def get_coordinates(city: str, limit: int = 1) -> tuple[float, float] | None:
    payload, error = _request_json(
        "/geo/1.0/direct",
        {"q": city, "limit": limit, "lang": "ru"},
    )
    if error or not isinstance(payload, list) or not payload:
        return None

    location = payload[0]
    lat = location.get("lat")
    lon = location.get("lon")
    if lat is None or lon is None:
        return None
    return float(lat), float(lon)


def get_current_weather(lat: float, lon: float) -> dict:
    payload, error = _request_json(
        "/data/2.5/weather",
        {"lat": lat, "lon": lon, "units": "metric", "lang": "ru"},
    )
    if error:
        return _api_error(error)
    if not isinstance(payload, dict):
        return _api_error("Пустой ответ о текущей погоде")
    return payload


def get_forecast_5d3h(lat: float, lon: float) -> list[dict]:
    payload, error = _request_json(
        "/data/2.5/forecast",
        {"lat": lat, "lon": lon, "units": "metric", "lang": "ru"},
    )
    if error or not isinstance(payload, dict):
        return []

    forecast = payload.get("list")
    if not isinstance(forecast, list):
        return []
    return [item for item in forecast if isinstance(item, dict)]


def get_air_pollution(lat: float, lon: float) -> dict:
    payload, error = _request_json("/data/2.5/air_pollution", {"lat": lat, "lon": lon})
    if error:
        return _api_error(error)
    if not isinstance(payload, dict):
        return _api_error("Пустой ответ по качеству воздуха")

    items = payload.get("list")
    if not isinstance(items, list) or not items:
        return _api_error("Нет данных по качеству воздуха")

    first = items[0]
    if not isinstance(first, dict):
        return _api_error("Некорректный формат данных качества воздуха")
    return first.get("components") or {}


def analyze_air_pollution(components: dict, extended: bool = False) -> dict:
    if not isinstance(components, dict) or not components:
        return {"status": "Нет данных", "details": {}}

    # Простая эвристика по PM2.5 и PM10 для RU-статуса.
    pm25 = float(components.get("pm2_5", 0.0))
    pm10 = float(components.get("pm10", 0.0))

    if pm25 <= 12 and pm10 <= 20:
        status = "Хорошее"
    elif pm25 <= 35 and pm10 <= 50:
        status = "Умеренное"
    elif pm25 <= 55 and pm10 <= 100:
        status = "Неблагоприятное для чувствительных групп"
    else:
        status = "Неблагоприятное"

    result: dict[str, Any] = {"status": status}
    if extended:
        result["details"] = {
            "co": components.get("co"),
            "no": components.get("no"),
            "no2": components.get("no2"),
            "o3": components.get("o3"),
            "so2": components.get("so2"),
            "pm2_5": components.get("pm2_5"),
            "pm10": components.get("pm10"),
            "nh3": components.get("nh3"),
        }
    return result