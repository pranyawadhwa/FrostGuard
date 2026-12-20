from typing import Literal
from pydantic import BaseModel, Field, field_validator
from backend.frost_engine import supported_growth_stages
from backend.api.weather_models import Weather


class StageModel(BaseModel):
    growth_stage: str = "vegetative"

    @field_validator("growth_stage")
    @classmethod
    def valid_stage(cls, value):
        if value not in supported_growth_stages():
            raise ValueError("Unknown growth stage")
        return value


class FarmerCreate(StageModel):
    name: str = Field(min_length=1, max_length=100)
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]
    language: Literal["en", "hi", "pa"] = "en"
    phone: str | None = Field(default=None, max_length=20)
    sms_consent: bool = False


class Farmer(FarmerCreate):
    id: str
    created_at: str


class AssessmentCreate(StageModel):
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]
    language: Literal["en", "hi", "pa"] = "en"
    farmer_id: str | None = None


class Assessment(AssessmentCreate):
    id: str
    created_at: str
    status: str
    weather_source: str
    data_type: str
    observation_or_forecast: Literal["forecast", "observation"]
    weather_retrieved_at: str
    weather: Weather | None = None
    simulated: bool
    risk_score: int | None
    risk_category: str | None
    advisory_language: str
    advisories: dict[str, str]
    result: dict


class Alert(BaseModel):
    id: str
    assessment_id: str
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]
    growth_stage: str
    message: str
    language: Literal["en", "hi", "pa"]
    created_at: str
    farmer_id: str | None = None
    simulated: bool
    data_type: str
    observation_or_forecast: Literal["forecast", "observation"] = "forecast"
    weather_source: str
    weather_retrieved_at: str
    risk_score: int | None
    risk_category: str | None


class VoiceRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    language: Literal["en", "hi", "pa"] = "en"


class VoiceResponse(BaseModel):
    status: str
    language: str
    voice: str | None = None
    mime_type: str | None = None
    audio_base64: str | None = None
    detail: str | None = None


class SmsRequest(BaseModel):
    farmer_id: str


class SmsResponse(BaseModel):
    id: str
    alert_id: str
    farmer_id: str
    status: str
    message_id: str | None = None
    delivery: str = "not_attempted"
    detail: str | None = None


class FeedbackCreate(BaseModel):
    farmer_id: str | None = None
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=1000)


class Feedback(FeedbackCreate):
    id: str
    created_at: str
