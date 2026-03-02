from typing import Any

import requests


def get(
    url: str,
    params: dict[str, Any] | None = None,
    timeout: int = 10,
) -> requests.Response:
    response = requests.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response
