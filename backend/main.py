import os
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from backend.integration import create_assessment, notification_key
from backend.frost_engine import supported_growth_stages, supported_languages

from fastapi import FastAPI, HTTPException

from backend.config import CONFIG, VILLAGES
from backend.weather.archive import fetch_and_store
from backend.api.weather_models import Weather, WeatherBatch
from backend.storage import repository
from backend.storage.repository import (create_farmer as store_farmer, get_farmer,
    list_farmers, get_alerts, save_feedback)
from backend.notifications.polly_service import synthesize_advisory
from backend.notifications.sns_service import publish_frost_sms
from backend.api.models import (FarmerCreate, Farmer, AssessmentCreate, Assessment,
    Alert, VoiceRequest, VoiceResponse, SmsRequest, SmsResponse, FeedbackCreate, Feedback)

app = FastAPI(title="FrostGuard Bathinda Pilot", version="1.0.0")
_origins = os.getenv("FROSTGUARD_CORS_ORIGINS", "*").strip()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _origins == "*" else [item.strip() for item in _origins.split(",") if item.strip()],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


def stamp():
    return datetime.now(timezone.utc).isoformat()


def identify():
    return {"id": str(uuid4()), "created_at": stamp()}


def require_village(village_id):
    if village_id not in VILLAGES:
        raise HTTPException(404, "Unknown pilot village")


def save(kind, model):
    repository.store.put(kind, model.model_dump(mode="json"))
    return model


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "frostguard"}


@app.get("/api/status")
def integration_status():
    """Report configuration only. This does not prove that an AWS call succeeded."""
    aws = os.getenv("FROSTGUARD_AWS_MODE", "local").lower() == "aws"
    table = os.getenv("FROSTGUARD_TABLE", "").strip()
    sms = os.getenv("FROSTGUARD_SMS_ENABLED", "false").lower() == "true"
    return {
        "weather_mode": os.getenv("FROSTGUARD_WEATHER_MODE", "live"),
        "storage": "dynamodb" if table else "memory",
        "table_configured": bool(table),
        "aws_mode": aws,
        "polly": "aws" if aws else "local_demo",
        "sns": "enabled" if aws and sms else "disabled",
        "sms_enabled": sms,
        "verified_live_aws": False,
        "detail": "Configuration snapshot only. A successful AWS call is reported on the response that made that call.",
    }


@app.get("/")
def dashboard():
    return FileResponse(FRONTEND / "dashboard.html")


@app.get("/api/config")
def config():
    return CONFIG


@app.get("/api/options")
def options():
    return {"growth_stages": supported_growth_stages(), "languages": supported_languages()}


@app.get("/api/villages")
def villages():
    return list(VILLAGES.values())


@app.get("/api/weather", response_model=WeatherBatch)
def all_weather():
    results = []
    failures = []
    for village_id, village in VILLAGES.items():
        try:
            result = fetch_and_store(village_id)
        except Exception:
            failures.append({"village_id": village_id, "village_name": village["name"],
                             "reason": "Weather request or storage failed"})
            continue
        results.append(result)
        if result["data_type"] == "simulated":
            failures.append({"village_id": village_id, "village_name": village["name"],
                             "reason": result["fallback_reason"] or "Live forecast unavailable"})
    return {"weather": results, "failures": failures}


@app.get("/api/weather/{village_id}", response_model=Weather)
def weather(village_id: str):
    require_village(village_id)
    return fetch_and_store(village_id)


@app.post("/api/farmers", response_model=Farmer, status_code=201)
def create_farmer(body: FarmerCreate):
    require_village(body.village_id)
    farmer = Farmer(**body.model_dump(), **identify())
    store_farmer(farmer.model_dump(mode="json"))
    return farmer


@app.get("/api/farmers", response_model=list[Farmer])
def farmers():
    return list_farmers()


@app.post("/api/assessments", response_model=Assessment, status_code=202)
def assessment(body: AssessmentCreate):
    require_village(body.village_id)
    if body.farmer_id:
        farmer = get_farmer(body.farmer_id)
        if not farmer:
            raise HTTPException(404, "Unknown farmer")
        if (farmer["village_id"], farmer["crop"]) != (body.village_id, body.crop):
            raise HTTPException(422, "Farmer village and crop must match assessment")
        farmer.update(growth_stage=body.growth_stage, language=body.language)
        store_farmer(farmer)
    return create_assessment(**body.model_dump())


@app.get("/api/assessments", response_model=list[Assessment])
def assessments():
    return sorted(repository.store.list("assessment"), key=lambda item: item["created_at"], reverse=True)


@app.get("/api/alerts", response_model=list[Alert])
def alerts():
    return get_alerts()


@app.post("/api/voice", response_model=VoiceResponse)
def voice(body: VoiceRequest):
    return VoiceResponse(**synthesize_advisory(body.text, body.language))


@app.post("/api/alerts/{alert_id}/sms", response_model=SmsResponse, status_code=202)
def sms(alert_id: str, body: SmsRequest):
    alert = repository.store.get("alert", alert_id)
    if not alert:
        raise HTTPException(404, "Unknown alert")
    farmer = get_farmer(body.farmer_id)
    if not farmer:
        raise HTTPException(404, "Unknown farmer")
    if not farmer.get("sms_consent") or not farmer.get("phone"):
        raise HTTPException(422, "Farmer phone and SMS consent required")
    if (farmer["village_id"], farmer["crop"]) != (alert["village_id"], alert["crop"]):
        raise HTTPException(422, "Farmer and alert must match")
    key = notification_key(alert, farmer)
    pending = {"id": key, "alert_id": alert_id, "farmer_id": body.farmer_id,
               "status": "pending", "created_at": stamp()}
    if not repository.store.claim("sms_notification", pending):
        previous = repository.store.get("sms_notification", key)
        return SmsResponse(**{**previous, "status": "duplicate",
                              "detail": "A notification for this forecast date was already attempted."})
    if alert["simulated"]:
        published = {"status": "simulated_blocked", "message_id": None, "delivery": "not_attempted",
                     "detail": "Simulated weather cannot trigger SMS."}
    else:
        published = publish_frost_sms(farmer["phone"], alert["message"])
    result = {**pending, **published}
    repository.store.put("sms_notification", result)
    return SmsResponse(**result)


@app.post("/api/feedback", response_model=Feedback, status_code=201)
def feedback(body: FeedbackCreate):
    if body.farmer_id and not get_farmer(body.farmer_id):
        raise HTTPException(404, "Unknown farmer")
    record = Feedback(**body.model_dump(), **identify())
    save_feedback(record.model_dump(mode="json"))
    return record


app.mount("/", StaticFiles(directory=FRONTEND), name="frontend")
