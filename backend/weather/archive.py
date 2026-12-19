from uuid import uuid4
from backend.storage.repository import store
from backend.weather.service import get_weather


def fetch_and_store(village_id):
    weather = get_weather(village_id)
    store.put("weather", {"id": str(uuid4()), "created_at": weather["retrieved_at"], "weather": weather})
    return weather
