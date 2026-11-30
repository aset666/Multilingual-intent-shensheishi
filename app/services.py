import asyncio
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path


WEATHER_CODES_RU = {
    0: "ясно", 1: "преимущественно ясно", 2: "переменная облачность",
    3: "пасмурно", 45: "туман", 48: "туман", 51: "лёгкая морось",
    53: "морось", 55: "сильная морось", 61: "небольшой дождь",
    63: "дождь", 65: "сильный дождь", 71: "небольшой снег",
    73: "снег", 75: "сильный снег", 80: "ливень", 95: "гроза",
}
WEATHER_CODES_EN = {
    0: "clear", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "foggy", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    95: "thunderstorm",
}


def _read_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "Shensheishi-Intent-Bot/1.0"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


class WeatherService:
    """Real weather from Open-Meteo. It does not require an API key."""

    def __init__(self, default_city: str):
        self.default_city = default_city

    def _city_from_text(self, text: str) -> str:
        patterns = [
            r"(?:in|for)\s+([A-Za-z][A-Za-z\- ]{1,30})",
            r"(?:в|для)\s+([А-Яа-яЁёA-Za-z\- ]{2,30})",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                city = re.split(r"\b(?:today|tomorrow|сегодня|завтра)\b", match.group(1), flags=re.I)[0]
                city = city.strip(" ?!.,")
                if city:
                    return city
        return self.default_city

    def _weather_sync(self, text: str, language: str) -> str:
        city = self._city_from_text(text)
        query = urllib.parse.urlencode({"name": city, "count": 1, "language": language})
        geo = _read_json(f"https://geocoding-api.open-meteo.com/v1/search?{query}")
        results = geo.get("results") or []
        if not results:
            return (f"I could not find the city {city}." if language == "en"
                    else f"Я не нашёл город {city}.")
        place = results[0]
        params = urllib.parse.urlencode({
            "latitude": place["latitude"], "longitude": place["longitude"],
            "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
            "timezone": "auto",
        })
        data = _read_json(f"https://api.open-meteo.com/v1/forecast?{params}")
        current = data["current"]
        code = int(current.get("weather_code", -1))
        shown_city = place.get("name", city)
        if language == "en":
            condition = WEATHER_CODES_EN.get(code, "unknown conditions")
            return (
                f"Current weather in {shown_city}: {current['temperature_2m']:.0f}°C, "
                f"{condition}. It feels like {current['apparent_temperature']:.0f}°C. "
                f"Wind speed is {current['wind_speed_10m']:.0f} km/h."
            )
        condition = WEATHER_CODES_RU.get(code, "неизвестные условия")
        return (
            f"Сейчас в городе {shown_city}: {current['temperature_2m']:.0f}°C, {condition}. "
            f"Ощущается как {current['apparent_temperature']:.0f}°C. "
            f"Скорость ветра {current['wind_speed_10m']:.0f} км/ч."
        )

    async def weather(self, text: str, language: str) -> str:
        return await asyncio.to_thread(self._weather_sync, text, language)


@dataclass(frozen=True)
class CalendarEvent:
    event_id: int
    event_date: str
    event_time: str
    title: str


class CalendarService:
    """Small local calendar for a working demo; events are stored in SQLite."""

    def __init__(self, database_path: Path):
        self.database_path = database_path
        database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(database_path) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS events ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, "
                "event_date TEXT NOT NULL, event_time TEXT NOT NULL, title TEXT NOT NULL)"
            )

    @staticmethod
    def _date_from_text(text: str) -> date:
        lowered = text.lower()
        if "tomorrow" in lowered or "завтра" in lowered:
            return date.today() + timedelta(days=1)
        match = re.search(r"\b(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?\b", text)
        if match:
            day, month = int(match.group(1)), int(match.group(2))
            year = int(match.group(3) or date.today().year)
            if year < 100:
                year += 2000
            try:
                return date(year, month, day)
            except ValueError:
                pass
        return date.today()

    @staticmethod
    def _time_from_text(text: str) -> str:
        match = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", text)
        if match:
            return f"{int(match.group(1)):02d}:{int(match.group(2)):02d}"
        match = re.search(r"\b(?:at|в|на)\s+([01]?\d|2[0-3])\b", text, re.I)
        return f"{int(match.group(1)):02d}:00" if match else "--:--"

    def _add_sync(self, user_id: int, text: str, language: str) -> str:
        event_date = self._date_from_text(text).isoformat()
        event_time = self._time_from_text(text)
        with sqlite3.connect(self.database_path) as connection:
            cursor = connection.execute(
                "INSERT INTO events(user_id, event_date, event_time, title) VALUES(?,?,?,?)",
                (user_id, event_date, event_time, text.strip()),
            )
            event_id = cursor.lastrowid
        if language == "en":
            return f"Event #{event_id} was saved for {event_date} at {event_time}."
        return f"Событие №{event_id} сохранено на {event_date}, время {event_time}."

    def _query_sync(self, user_id: int, text: str, language: str) -> str:
        event_date = self._date_from_text(text).isoformat()
        with sqlite3.connect(self.database_path) as connection:
            rows = connection.execute(
                "SELECT id, event_time, title FROM events WHERE user_id=? AND event_date=? "
                "ORDER BY event_time, id", (user_id, event_date)
            ).fetchall()
        if not rows:
            return (f"You have no saved events for {event_date}." if language == "en"
                    else f"На {event_date} сохранённых событий нет.")
        lines = [f"#{event_id} {event_time} — {title}" for event_id, event_time, title in rows]
        header = (f"Events for {event_date}:" if language == "en" else f"События на {event_date}:")
        return header + "\n" + "\n".join(lines)

    def _remove_sync(self, user_id: int, text: str, language: str) -> str:
        match = re.search(r"#?\s*(\d+)", text)
        if not match:
            return ("Please include the event number, for example: remove event 3."
                    if language == "en" else
                    "Укажите номер события, например: удали событие 3.")
        event_id = int(match.group(1))
        with sqlite3.connect(self.database_path) as connection:
            cursor = connection.execute("DELETE FROM events WHERE id=? AND user_id=?", (event_id, user_id))
        if cursor.rowcount:
            return (f"Event #{event_id} was removed." if language == "en"
                    else f"Событие №{event_id} удалено.")
        return (f"Event #{event_id} was not found." if language == "en"
                else f"Событие №{event_id} не найдено.")

    async def handle(self, intent: str, user_id: int, text: str, language: str) -> str:
        if intent == "calendar_set":
            return await asyncio.to_thread(self._add_sync, user_id, text, language)
        if intent == "calendar_query":
            return await asyncio.to_thread(self._query_sync, user_id, text, language)
        return await asyncio.to_thread(self._remove_sync, user_id, text, language)

