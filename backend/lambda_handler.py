from mangum import Mangum
from backend.main import app
from backend.config import VILLAGES
from backend.weather.archive import fetch_and_store

api_handler = Mangum(app)


def handler(event, context):
    if event.get("source") == "aws.events":
        return {key: fetch_and_store(key) for key in VILLAGES}
    return api_handler(event, context)
