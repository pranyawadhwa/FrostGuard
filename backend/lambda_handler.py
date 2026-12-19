from mangum import Mangum
from backend.main import app
from backend.config import VILLAGES
from backend.integration import scheduled_assessments

api_handler = Mangum(app)


def handler(event, context):
    if event.get("source") == "aws.events":
        return scheduled_assessments()
    return api_handler(event, context)
