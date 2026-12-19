from typing import Literal
from pydantic import BaseModel, Field


class FarmerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]
    language: Literal["en", "hi", "pa"] = "en"
    phone: str | None = Field(default=None, max_length=20)
    sms_consent: bool = False


class Farmer(FarmerCreate):
    id: str
    created_at: str


class AssessmentCreate(BaseModel):
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]


class Assessment(AssessmentCreate):
    id: str
    created_at: str
    status: Literal["pending_engine"] = "pending_engine"


class Alert(BaseModel):
    id: str
    village_id: str
    crop: Literal["Wheat", "Mustard", "Potato"]
    message: str
    language: Literal["en", "hi", "pa"] = "en"
    created_at: str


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
