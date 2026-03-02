import os
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
API_WEATHER_KEY = (os.getenv("API_WEATHER_KEY") or "").strip()
REQUEST_TIMEOUT_SECONDS = 20
MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
CACHE_MAX_AGE = timedelta(hours=3)
CACHE_FILE = Path(__file__).with_name("weather_cache.json")


class NetworkFetchError(Exception):
    pass


def request_with_retries(url: str, params: dict | None = None) -> requests.Response:
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        except (requests.ConnectionError, requests.Timeout) as error:
            if attempt < MAX_RETRIES:
                delay = 2 ** attempt
                print(f"Временная сетевая ошибка: {error}. Повтор через {delay}с...")
                time.sleep(delay)
                continue
            raise NetworkFetchError(str(error)) from error

        if response.status_code in RETRYABLE_STATUS_CODES:
            if attempt < MAX_RETRIES:
                delay = 2 ** attempt
                print(
                    f"Временная ошибка API ({response.status_code}). "
                    f"Повтор через {delay}с..."
                )
                time.sleep(delay)
                continue
            raise NetworkFetchError(f"Временная ошибка API: {response.status_code}")

        return response

    raise NetworkFetchError("Не удалось получить ответ от сервиса")


def save_cache(city: str, lat: float, lon: float, weather: dict) -> None:
    payload = {
        "city": city,
        "lat": lat,
        "lon": lon,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "weather": weather,
    }
    try:
        CACHE_FILE.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError as error:
        print(f"Не удалось сохранить кэш: {error}")


def load_fresh_cache() -> dict | None:
    if not CACHE_FILE.exists():
        return None

    try:
        cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    fetched_at_raw = cached.get("fetched_at")
    if not isinstance(fetched_at_raw, str):
        return None

    try:
        fetched_at = datetime.fromisoformat(fetched_at_raw)
    except ValueError:
        return None

    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) - fetched_at > CACHE_MAX_AGE:
        return None

    weather = cached.get("weather")
    if not isinstance(weather, dict):
        return None

    return cached


def print_weather_line(city: str, weather: dict, from_cache: bool = False) -> None:
    temperature = weather.get("main", {}).get("temp")
    description = weather.get("weather", [{}])[0].get("description", "без описания")
    if temperature is None:
        print("Не удалось получить температуру из ответа API")
        return

    suffix = " [из кэша]" if from_cache else ""
    print(f"Погода в {city}: {temperature:.1f}°C, {description}{suffix}")


def try_show_cached_weather() -> dict | None:
    cached = load_fresh_cache()
    if cached is None:
        print("Свежий кэш недоступен (старше 3 часов или отсутствует).")
        return None

    answer = input("Сетевая ошибка. Показать данные из кэша? (y/n): ").strip().lower()
    if answer not in {"y", "yes", "д", "да"}:
        return None

    city = str(cached.get("city") or f"{cached.get('lat')}, {cached.get('lon')}")
    weather = cached.get("weather")
    if not isinstance(weather, dict):
        return None

    print_weather_line(city, weather, from_cache=True)
    return weather


def get_coordinates(city: str) -> tuple[float, float] | None:
    if not API_WEATHER_KEY:
        print("Переменная API_WEATHER_KEY не задана в .env")
        return None

    url = "https://api.openweathermap.org/geo/1.0/direct"
    params = {
        "q": city,
        "limit": 1,
        "appid": API_WEATHER_KEY,
    }

    try:
        response = request_with_retries(url, params=params)
    except NetworkFetchError:
        raise

    if response.status_code != 200:
        print(f"Ошибка geocoding API: {response.status_code}")
        return None

    locations = response.json()
    if not locations:
        print(f"Город '{city}' не найден")
        return None

    return locations[0]["lat"], locations[0]["lon"]


def get_current_weather(
    city: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict | None:
    try:
        if city:
            coordinates = get_coordinates(city)
            if coordinates is None:
                return None
            latitude, longitude = coordinates
            city_label = city
        elif latitude is not None and longitude is not None:
            city_label = f"{latitude}, {longitude}"
        else:
            print("Не указан город или координаты")
            return None

        weather = get_weather_by_coordinates(latitude, longitude)
    except NetworkFetchError as error:
        print(f"Сетевая ошибка: {error}")
        return try_show_cached_weather()

    if weather is None:
        print("Не удалось получить погоду")
        return None

    print_weather_line(city_label, weather)
    save_cache(city_label, latitude, longitude, weather)
    return weather


def get_weather_by_coordinates(latitude: float, longitude: float) -> dict | None:
    if not API_WEATHER_KEY:
        print("Переменная API_WEATHER_KEY не задана в .env")
        return None

    url = f"https://api.openweathermap.org/data/2.5/weather?lat={latitude}&lon={longitude}&appid={API_WEATHER_KEY}&units=metric&lang=ru"

    try:
        response = request_with_retries(url)
    except NetworkFetchError:
        raise

    if response.status_code == 200:
        return response.json()
    print(f"Ошибка weather API: {response.status_code}")
    return None


def cli_main() -> None:
    while True:
        print("\n1 — по городу")
        print("2 — по координатам")
        print("0 — выход")
        mode = input("Выберите режим (0/1/2): ").strip()

        if mode == "0":
            print("Выход.")
            return

        if mode == "1":
            city = input("Введите город: ").strip()
            if not city:
                print("Город не введен")
                continue
            get_current_weather(city=city)
            continue

        if mode == "2":
            raw_lat = input("Введите широту (lat): ").strip()
            raw_lon = input("Введите долготу (lon): ").strip()
            try:
                lat = float(raw_lat)
                lon = float(raw_lon)
            except ValueError:
                print("Координаты должны быть числами")
                continue
            get_current_weather(latitude=lat, longitude=lon)
            continue

        print("Неизвестный режим. Используйте 0, 1 или 2.")


if __name__ == "__main__":
    cli_main()