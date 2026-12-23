"""Ortak HTTP istemcisi: zaman aşımı, yeniden deneme ve anlaşılır hata mesajları."""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

import requests


class ApiError(Exception):
    """Dış servis yanıt vermediğinde ya da beklenmeyen veri döndürdüğünde fırlatılır."""

    def __init__(self, service: str, message: str):
        super().__init__(f"{service}: {message}")
        self.service = service
        self.message = message


class ApiClient:
    def __init__(self, timeout: float = 8.0, retries: int = 2, backoff: float = 0.6):
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "BudgetTrail/1.0 (COMP303 course project)"})

    def get_json(self, service: str, url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        last_error = "bilinmeyen hata"
        for attempt in range(self.retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
                if response.status_code == 200:
                    return response.json()
                last_error = f"HTTP {response.status_code}"
                if 400 <= response.status_code < 500:
                    break  # İstemci hatası: tekrar denemek işe yaramaz.
            except requests.Timeout:
                last_error = "zaman aşımı"
            except requests.ConnectionError:
                last_error = "bağlantı kurulamadı"
            except ValueError:
                last_error = "geçersiz JSON"
                break
            time.sleep(self.backoff * (attempt + 1))
        raise ApiError(service, last_error)


# Uygulama genelinde tek bir istemci yeterli (requests.Session thread-safe kullanım için
# yalnızca GET yapıyoruz).
default_client = ApiClient()
