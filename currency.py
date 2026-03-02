import json
from pathlib import Path
import requests
import time

FAVORITE_CURRENCIES = ["USD", "EUR", "GBP", "RUB"]
CURRENCY_RATES_FILE = "currency_rate.json"

def get_currency_rate(currency_code: str) -> dict[str, float] | None:
    URL = f"https://open.er-api.com/v6/latest/{currency_code}"

    response = requests.get(URL)
    if response. status_code != 200: 
        error_type = response.json()["error-type"]
        if error_type == "invalid_currency":
            print(f"Неизвестный код валюты: {currency_code}")
        elif error_type == "invalid_api_key":
            print(f"Неверный API ключ")
        elif error_type == "quota_exceeded":
            print(f"Превышен лимит запросов")
        elif error_type == "rate_limited":
            print(f"Превышен лимит запросов")
        elif error_type == "internal_server_error":
            print(f"Внутренняя ошибка сервера")
        elif error_type == "service_unavailable":
            print(f"Сервис не доступен")
        elif error_type == "timeout":
            print(f"Таймаут")
        else:
            print(f"Неизвестная ошибка, код: {response.status_code}")
        return None
    
    data = response.json()
    rates = data.get("rates")
    if not isinstance(rates, dict):
        print("Некорректный формат ответа API: отсутствует поле 'rates'.")
        return None
    return {code.upper(): float(value) for code, value in rates.items()}
    
def save_to_file(data: dict):
    with open(CURRENCY_RATES_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)

def update_currency_rates():
    all_data = {}
    for currency in FAVORITE_CURRENCIES:
        rate = get_currency_rate(currency)
        all_data[currency] = rate
    save_to_file(all_data)
    print(f"Данные обновлены в currency_rate.json")

def read_from_file():
    try:
        with open(CURRENCY_RATES_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        print(f"Не удалось загрузить курсы валют: {error}")
        return {}


def _load_rates_payload(path: str = CURRENCY_RATES_FILE) -> dict:
    try:
        return read_from_file()
    except ValueError as error:
        print(f"Ошибка при загрузке курсов валют: {error}")
        return {}

def _extract_rates(payload: dict) -> tuple[dict[str, float], str]:
    """
    Извлекает словарь курсов валют и название базовой валюты из payload, соответствующего формату currency_rate.json.
    Формат currency_rate.json:
    {
        "USD": {
            ...,
            "base_code": "USD",
            "rates": { ... }
        },
        "EUR": { ... },
        ...
    }
    """
    if not isinstance(payload, dict):
        raise ValueError("Корень currency_rate.json должен быть объектом.")

    # Например, payload["USD"]["rates"]
    for base, data in payload.items():
        if isinstance(data, dict) and "rates" in data:
            rates = data["rates"]
            if not isinstance(rates, dict):
                continue  # пропустим, если поле 'rates' не словарь
            return {k.upper(): float(v) for k, v in rates.items()}, base.upper()

    # Если payload сам выглядит как rates: {"USD": 1, "EUR": 0.93, ...}
    numeric_values = all(isinstance(value, (int, float)) for value in payload.values())
    if numeric_values and payload:
        rates = {k.upper(): float(v) for k, v in payload.items()}
        return rates, "BASE"

    raise ValueError(
        "Неподдерживаемый формат currency_rate.json. "
        "Ожидается формат: {\"USD\": { ... \"rates\": { ... } ... }, ...} "
        "либо простой словарь курсов."
    )


def _print_available_currencies(currencies: list[str]) -> None:
    print("\nДоступные валюты:")
    print(", ".join(currencies))


def _ask_currency(prompt: str, allowed: set[str]) -> str:
    while True:
        code = input(prompt).strip().upper()
        if code in allowed:
            return code
        print("Неизвестный код валюты. Выберите из списка.")


def _ask_amount() -> float:
    while True:
        raw_amount = input("Введите сумму для конвертации: ").strip().replace(",", ".")
        try:
            amount = float(raw_amount)
        except ValueError:
            print("Введите корректное число.")
            continue

        if amount < 0:
            print("Сумма не может быть отрицательной.")
            continue
        return amount


def run_currency_converter_interface() -> None:
    path = Path(CURRENCY_RATES_FILE)
    if not path.exists():
        print("Файл currency_rate.json не найден. Сначала создайте/обновите его с курсами.")
        return

    try:
        payload = _load_rates_payload(CURRENCY_RATES_FILE)
        rates, base_currency = _extract_rates(payload)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Не удалось загрузить курсы валют: {error}")
        return

    if base_currency != "BASE":
        rates.setdefault(base_currency, 1.0)

    currencies = sorted(rates.keys())
    if len(currencies) < 2:
        print("Недостаточно данных для конвертации. Нужны хотя бы 2 валюты.")
        return

    _print_available_currencies(currencies)
    allowed = set(currencies)

    source = _ask_currency("Из какой валюты (код, например USD): ", allowed)
    target = _ask_currency("В какую валюту (код, например EUR): ", allowed)
    amount = _ask_amount()

    source_rate = rates[source]
    target_rate = rates[target]
    converted = amount / source_rate * target_rate

    print(f"\n{amount:.2f} {source} = {converted:.4f} {target}")

def mini_cli_favorites_rates():
    path = Path(CURRENCY_RATES_FILE)
    now = time.time()
    need_update = True
    if path.exists():
        mtime = path.stat().st_mtime
        # Если файл младше 24 часов (86400 сек), читаем из файла
        if (now - mtime) < 86400:
            need_update = False

    if need_update:
        print("Загружаем/обновляем курсы валют...")
        try:
            # Функция обновления курсов должна быть реализована отдельно.
            update_currency_rates()  # должен создавать/обновлять файл CURRENCY_RATES_FILE
        except Exception as e:
            print(f"Не удалось обновить курсы: {e}")
            return

    # Читаем из файла
    try:
        payload = _load_rates_payload(CURRENCY_RATES_FILE)
        rates, base_currency = _extract_rates(payload)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Ошибка загрузки файла с курсами: {error}")
        return

    available_currencies = set(rates.keys())

    while True:
        print("\n--- Мини-курс валют ---")
        base = input(f"Введите базовую валюту (например, USD): ").strip().upper()
        if base not in available_currencies:
            print(f"Валюта {base} не найдена среди доступных: {', '.join(sorted(available_currencies))}")
            continue
        print(f"\nКурсы относительно {base}:")
        base_rate = rates[base]
        for code in FAVORITE_CURRENCIES:
            if code == base:
                print(f"  1.0000 {base} = 1.0000 {base}")
                continue
            if code in rates:
                rate = rates[code] / base_rate
                print(f"  1.0000 {base} = {rate:.4f} {code}")
            else:
                print(f"  {code}: нет данных")
        break


if __name__ == "__main__":
# Для теста мини-CLI (можно убрать или заменить на отдельный запуск)
    mini_cli_favorites_rates()