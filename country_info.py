import json

import requests
from colorama import Fore, Style, init
from http_client import get as http_get


REQUEST_TIMEOUT_SECONDS = 20
init(autoreset=True)


def _print_field(label: str, value: str) -> None:
    print(f"{Fore.CYAN}  {label}:{Style.RESET_ALL} {Fore.WHITE}{value}{Style.RESET_ALL}")


def _print_country_data(country_data: dict) -> None:
    name = country_data.get("name", {}).get("common", "N/A")
    official_name = country_data.get("name", {}).get("official", "N/A")
    capital = ", ".join(country_data.get("capital", ["N/A"]))
    region = country_data.get("region", "N/A")
    subregion = country_data.get("subregion", "N/A")
    population = country_data.get("population", "N/A")
    area = country_data.get("area", "N/A")
    currencies = country_data.get("currencies", {})
    languages = country_data.get("languages", {})

    currency_names = (
        ", ".join(
            f"{value.get('name', key)} ({key})"
            for key, value in currencies.items()
            if isinstance(value, dict)
        )
        if currencies
        else "N/A"
    )
    language_names = ", ".join(languages.values()) if languages else "N/A"

    print(f"\n{Fore.GREEN}Информация о стране:{Style.RESET_ALL}")
    _print_field("Название", str(name))
    _print_field("Официальное название", str(official_name))
    _print_field("Столица", str(capital))
    _print_field("Регион", str(region))
    _print_field("Субрегион", str(subregion))
    _print_field("Население", str(population))
    _print_field("Площадь (км²)", str(area))
    _print_field("Валюты", str(currency_names))
    _print_field("Языки", str(language_names))


def pretty_print_country_info(country: str) -> None:
    url = f"https://restcountries.com/v3.1/name/{country}"
    try:
        response = http_get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        payload = response.json()
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 404:
            print(f"{Fore.YELLOW}Страна '{country}' не найдена.{Style.RESET_ALL}")
            return
        print(f"{Fore.RED}Ошибка запроса информации о стране: {error}{Style.RESET_ALL}")
        return
    except requests.RequestException as error:
        print(f"{Fore.RED}Ошибка запроса информации о стране: {error}{Style.RESET_ALL}")
        return
    except json.JSONDecodeError:
        print(f"{Fore.RED}Не удалось прочитать ответ сервера как JSON.{Style.RESET_ALL}")
        return

    if not isinstance(payload, list) or not payload:
        print(f"{Fore.RED}Сервер вернул неожиданный формат данных.{Style.RESET_ALL}")
        return

    _print_country_data(payload[0])
