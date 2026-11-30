import tempfile
import unittest
from pathlib import Path

from app.services import CalendarService, WeatherService


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    def test_weather_city_parser(self):
        service = WeatherService("Almaty")
        self.assertEqual(service._city_from_text("weather in Astana today"), "Astana")
        self.assertEqual(service._city_from_text("какая погода в Шымкенте сегодня"), "Шымкенте")
        self.assertEqual(service._city_from_text("what is the weather"), "Almaty")

    async def test_calendar_add_query_remove(self):
        with tempfile.TemporaryDirectory() as folder:
            calendar = CalendarService(Path(folder) / "calendar.db")
            added = await calendar.handle("calendar_set", 7, "meeting tomorrow at 15:00", "en")
            self.assertIn("Event #", added)
            queried = await calendar.handle("calendar_query", 7, "events tomorrow", "en")
            self.assertIn("meeting tomorrow", queried)
            event_id = int(added.split("#")[1].split()[0])
            removed = await calendar.handle("calendar_remove", 7, f"remove event {event_id}", "en")
            self.assertIn("removed", removed)


if __name__ == "__main__":
    unittest.main()
