"""Frankfurter API ile döviz dönüşümü.

Kurlar istek başına bir kez çekilip bellekte tutulur. Sıra:
  1. Frankfurter v2 (/v2/rates): ECB'nin yanında başka merkez bankalarını da
     kapsar; ECB'nin yayımlamadığı para birimleri (ör. RSD, GEL) burada olabilir.
  2. Frankfurter v1 (/latest): yalnızca ECB kurları.
  3. Aşağıdaki yaklaşık sabit kur tablosu.

Bir para birimi canlı kaynaklarda yoksa tablodaki yaklaşık kur kullanılır ve
`approx_currencies` kümesine eklenir; arayüz bu şehirleri kullanıcıya bildirir.
"""
from __future__ import annotations

import threading
from typing import Dict, Set

from api_client import ApiClient, ApiError, default_client

FRANKFURTER_V2_URL = "https://api.frankfurter.dev/v2/rates"
FRANKFURTER_V1_URL = "https://api.frankfurter.app/latest"

# 1 EUR = x birim. YAKLAŞIK değerlerdir (2026 ortası bilgisine dayanır); yalnızca canlı
# kur alınamayan para birimleri ve çevrimdışı/demo modu için kullanılır. Ekip doğrulamalı.
FALLBACK_EUR_RATES: Dict[str, float] = {
    "EUR": 1.0, "USD": 1.16, "TRY": 50.0, "GBP": 0.86, "CHF": 0.93,
    "CZK": 24.5, "HUF": 390.0, "PLN": 4.25, "RON": 5.08, "DKK": 7.46,
    "SEK": 11.0, "NOK": 11.7,
    "BGN": 1.95583,   # sabit kur (euroya geçiş oranı)
    "BAM": 1.95583,   # euroya sabitlenmiş
    "MKD": 61.5, "RSD": 117.2, "ALL": 97.0, "GEL": 3.15, "MDL": 19.8, "RUB": 92.0,
}


class ExchangeService:
    def __init__(self, client: ApiClient = default_client, offline: bool = False):
        self.client = client
        self.offline = offline
        self.using_fallback = offline          # canlı kaynak hiç alınamadı mı
        self.source = "offline" if offline else ""
        self.approx_currencies: Set[str] = set()
        self._eur_rates: Dict[str, float] | None = None
        self._lock = threading.Lock()   # Paralel şehir çekiminde kurlar bir kez yüklensin

    def _fetch_v2(self) -> Dict[str, float]:
        data = self.client.get_json("Frankfurter", FRANKFURTER_V2_URL, {"base": "EUR"})
        if not isinstance(data, list):
            raise ApiError("Frankfurter", "beklenmeyen v2 yanıtı")
        return {str(r["quote"]).upper(): float(r["rate"]) for r in data if r.get("rate")}

    def _fetch_v1(self) -> Dict[str, float]:
        data = self.client.get_json("Frankfurter", FRANKFURTER_V1_URL, {"from": "EUR"})
        return {k.upper(): float(v) for k, v in data["rates"].items()}

    def _load_rates(self) -> Dict[str, float]:
        with self._lock:
            if self._eur_rates is not None:
                return self._eur_rates
            rates: Dict[str, float] = {}
            if not self.offline:
                for name, fetch in (("frankfurter-v2", self._fetch_v2), ("frankfurter-v1", self._fetch_v1)):
                    try:
                        rates = fetch()
                        self.source = name
                        break
                    except (ApiError, KeyError, TypeError, ValueError):
                        continue
            if not rates:
                self.using_fallback = True
                self.source = self.source or "fallback"
            rates["EUR"] = 1.0
            self._eur_rates = rates
            return rates

    def _eur_rate(self, ccy: str) -> float:
        rates = self._load_rates()
        if ccy in rates:
            return rates[ccy]
        if ccy in FALLBACK_EUR_RATES:
            self.approx_currencies.add(ccy)
            return FALLBACK_EUR_RATES[ccy]
        raise ApiError("Frankfurter", f"{ccy} kuru bulunamadı")

    def rate(self, from_ccy: str, to_ccy: str) -> float:
        """1 birim from_ccy kaç birim to_ccy eder (EUR üzerinden çapraz kur)."""
        from_ccy, to_ccy = from_ccy.upper(), to_ccy.upper()
        if from_ccy == to_ccy:
            return 1.0
        return self._eur_rate(to_ccy) / self._eur_rate(from_ccy)

    def is_approx(self, ccy: str) -> bool:
        """Bu para birimi için yaklaşık (sabit tablo) kur mu kullanılıyor?"""
        ccy = ccy.upper()
        if ccy == "EUR":
            return False
        return ccy not in self._load_rates() and ccy in FALLBACK_EUR_RATES

    def convert(self, amount: float, from_ccy: str, to_ccy: str) -> float:
        return amount * self.rate(from_ccy, to_ccy)
