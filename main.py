import json

import requests
from colorama import Fore, Style

from currency import run_currency_converter_interface
from country_info import pretty_print_country_info
from http_client import get as http_get


DEFAULT_URL = "https://httpbin.org/anything"
REQUEST_TIMEOUT_SECONDS = 20


def print_response(response: requests.Response) -> None:
    print(f"\nStatus code: {response.status_code}")
    print("Headers:")
    for key, value in response.headers.items():
        print(f"  {key}: {value}")

    print("\nBody:")
    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        try:
            print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        except ValueError:
            print(response.text)
    else:
        print(response.text)


def ask_url() -> str:
    raw_url = input(f"Введите URL (Enter = {DEFAULT_URL}): ").strip()
    return raw_url or DEFAULT_URL


def send_get_request() -> None:
    url = ask_url()
    try:
        response = http_get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        print_response(response)
    except requests.RequestException as error:
        print(f"\nОшибка GET запроса: {error}")

def get_country_info() -> None:
    country = input("Введите название страны: ").strip()
    if not country:
        print("Название страны не должно быть пустым.")
        return
    pretty_print_country_info(country)


def get_random_dog_image() -> None:
    url = "https://dog.ceo/api/breeds/image/random"
    try:
        response = http_get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        payload = response.json()
    except requests.RequestException as error:
        print(f"\nОшибка запроса случайной собаки: {error}")
        return
    except json.JSONDecodeError:
        print("\nНе удалось прочитать ответ сервера как JSON.")
        return

    if not isinstance(payload, dict):
        print("\nСервер вернул неожиданный формат данных.")
        return

    image_url = payload.get("message")
    status = payload.get("status")
    if status != "success" or not isinstance(image_url, str):
        print("\nНе удалось получить ссылку на изображение собаки.")
        return

    print(f"\nСлучайная собака: {image_url}")


def main() -> None:
    actions = {
        "1": send_get_request,
        "2": get_country_info,
        "3": get_random_dog_image,
        "4": run_currency_converter_interface,
    }
    print("Простое CLI-меню")

    while True:
        print("\n1 — GET по URL")
        print("2 — Страна")
        print("3 — Случайная собака")
        print("4 — Конвертер валют")
        print("0 — Выход")
        choice = input("Выберите действие (0/1/2/3/4): ").strip()

        if choice == "0":
            print(Fore.GREEN + "Завершение программы." + Style.RESET_ALL)
            return

        action = actions.get(choice)
        if action is None:
            print("Неизвестный выбор. Используйте 0, 1, 2, 3 или 4.")
            continue

        action()


if __name__ == "__main__":
    main()
