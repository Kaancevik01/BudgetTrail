"""SQLite kayıtları (slayt 10'daki şema)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import List

import pandas as pd

from models import CityResult, Trip

DB_PATH = Path(__file__).parent / "budgettrail.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS trips (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,
    start_date   TEXT NOT NULL,
    end_date     TEXT NOT NULL,
    travelers    INTEGER NOT NULL,
    budget       REAL NOT NULL,
    currency     TEXT NOT NULL,
    cost_weight  REAL NOT NULL,
    hotel_tier   TEXT NOT NULL,
    food_tier    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS destinations (
    key          TEXT PRIMARY KEY,
    name_tr      TEXT NOT NULL,
    country_code TEXT NOT NULL,
    currency     TEXT NOT NULL,
    latitude     REAL,
    longitude    REAL
);
CREATE TABLE IF NOT EXISTS trip_costs (
    trip_id   INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    city_key  TEXT NOT NULL REFERENCES destinations(key),
    transport REAL, stay REAL, food REAL, local REAL, activity REAL, buffer REAL, total REAL,
    PRIMARY KEY (trip_id, city_key)
);
CREATE TABLE IF NOT EXISTS weather_results (
    trip_id      INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    city_key     TEXT NOT NULL REFERENCES destinations(key),
    day          TEXT NOT NULL,
    temp_max     REAL, temp_min REAL, precip_probability REAL, precip_sum REAL, wind_max REAL,
    source       TEXT NOT NULL,
    PRIMARY KEY (trip_id, city_key, day)
);
CREATE TABLE IF NOT EXISTS recommendations (
    trip_id       INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    city_key      TEXT NOT NULL REFERENCES destinations(key),
    rank          INTEGER NOT NULL,
    cost_score    REAL, weather_score REAL, overall REAL,
    within_budget INTEGER NOT NULL,
    explanation   TEXT,
    PRIMARY KEY (trip_id, city_key)
);
"""


@contextmanager
def connect(path: Path = DB_PATH):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(path: Path = DB_PATH) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


def save_comparison(trip: Trip, results: List[CityResult], path: Path = DB_PATH) -> int:
    init_db(path)
    with connect(path) as conn:
        cur = conn.execute(
            "INSERT INTO trips (created_at, start_date, end_date, travelers, budget, currency, "
            "cost_weight, hotel_tier, food_tier) VALUES (?,?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(timespec="seconds"), trip.start_date.isoformat(),
             trip.end_date.isoformat(), trip.travelers, trip.budget, trip.currency,
             trip.cost_weight, trip.hotel_tier, trip.food_tier),
        )
        trip_id = cur.lastrowid
        for r in results:
            c = r.city
            conn.execute(
                "INSERT INTO destinations (key, name_tr, country_code, currency, latitude, longitude) "
                "VALUES (?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET name_tr=excluded.name_tr",
                (c.key, c.name_tr, c.country_code, c.currency, c.latitude, c.longitude),
            )
            k = r.cost
            conn.execute(
                "INSERT INTO trip_costs VALUES (?,?,?,?,?,?,?,?,?)",
                (trip_id, c.key, k.transport, k.stay, k.food, k.local, k.activity, k.buffer, k.total),
            )
            conn.executemany(
                "INSERT INTO weather_results VALUES (?,?,?,?,?,?,?,?,?)",
                [(trip_id, c.key, d.day.isoformat(), d.temp_max, d.temp_min, d.precip_probability,
                  d.precip_sum, d.wind_max, r.weather.source) for d in r.weather.days],
            )
            conn.execute(
                "INSERT INTO recommendations VALUES (?,?,?,?,?,?,?,?)",
                (trip_id, c.key, r.rank, r.cost_score, r.weather_score.total, r.overall,
                 int(r.within_budget), "; ".join(r.reasons) + (f" | {r.warning}" if r.warning else "")),
            )
    return trip_id


def history(path: Path = DB_PATH) -> pd.DataFrame:
    init_db(path)
    query = """
        SELECT t.id AS "No", t.created_at AS "Kayıt zamanı",
               t.start_date || ' → ' || t.end_date AS "Tarihler",
               t.travelers AS "Kişi", t.budget AS "Bütçe", t.currency AS "Para birimi",
               GROUP_CONCAT(d.name_tr, ', ') AS "Şehirler",
               (SELECT d2.name_tr FROM recommendations r2 JOIN destinations d2 ON d2.key = r2.city_key
                 WHERE r2.trip_id = t.id AND r2.rank = 1) AS "Öneri"
        FROM trips t
        JOIN recommendations r ON r.trip_id = t.id
        JOIN destinations d ON d.key = r.city_key
        GROUP BY t.id
        ORDER BY t.id DESC
    """
    with connect(path) as conn:
        return pd.read_sql_query(query, conn)


def delete_trip(trip_id: int, path: Path = DB_PATH) -> None:
    with connect(path) as conn:
        conn.execute("DELETE FROM trips WHERE id = ?", (trip_id,))
