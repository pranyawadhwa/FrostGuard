from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend.config import CONFIG, VILLAGES
from backend.weather.archive import fetch_and_store
from backend.api.weather_models import Weather, WeatherBatch
from backend.storage.repository import store
from backend.api.models import (FarmerCreate, Farmer, AssessmentCreate, Assessment,
    Alert, VoiceRequest, VoiceResponse, SmsRequest, SmsResponse, FeedbackCreate, Feedback)

app = FastAPI(title="FrostGuard Bathinda Pilot", version="1.0.0")


def stamp():
    return datetime.now(timezone.utc).isoformat()


def identify():
    return {"id": str(uuid4()), "created_at": stamp()}


def require_village(village_id):
    if village_id not in VILLAGES:
        raise HTTPException(404, "Unknown pilot village")


def save(kind, model):
    store.put(kind, model.model_dump(mode="json"))
    return model


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "frostguard"}


@app.get("/api/config")
def config():
    return CONFIG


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
    return save("farmer", Farmer(**body.model_dump(), **identify()))


@app.get("/api/farmers", response_model=list[Farmer])
def farmers():
    return store.list("farmer")


@app.post("/api/assessments", response_model=Assessment, status_code=202)
def assessment(body: AssessmentCreate):
    require_village(body.village_id)
    return save("assessment", Assessment(**body.model_dump(), **identify()))


@app.get("/api/alerts", response_model=list[Alert])
def alerts():
    return store.list("alert")


@app.post("/api/voice", response_model=VoiceResponse)
def voice(body: VoiceRequest):
    return VoiceResponse(status="text_ready", **body.model_dump())


@app.post("/api/alerts/{alert_id}/sms", response_model=SmsResponse, status_code=202)
def sms(alert_id: str, body: SmsRequest):
    if not store.get("alert", alert_id):
        raise HTTPException(404, "Unknown alert")
    farmer = store.get("farmer", body.farmer_id)
    if not farmer:
        raise HTTPException(404, "Unknown farmer")
    if not farmer.get("sms_consent") or not farmer.get("phone"):
        raise HTTPException(422, "Farmer phone and SMS consent required")
    result = SmsResponse(id=str(uuid4()), alert_id=alert_id, farmer_id=body.farmer_id, status="recorded_only")
    return save("sms", result)


@app.post("/api/feedback", response_model=Feedback, status_code=201)
def feedback(body: FeedbackCreate):
    if body.farmer_id and not store.get("farmer", body.farmer_id):
        raise HTTPException(404, "Unknown farmer")
    return save("feedback", Feedback(**body.model_dump(), **identify()))
