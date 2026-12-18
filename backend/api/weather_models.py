from typing import Literal
from pydantic import BaseModel


class Hour(BaseModel):
    time: str
    temperature_2m: float | None
    relative_humidity_2m: float | None
    wind_speed_10m: float | None
    cloud_cover: float | None
    dew_point_2m: float | None


class Day(BaseModel):
    date: str
    temperature_2m_min: float | None


class Weather(BaseModel):
    village_id: str
    village_name: str
    latitude: float
    longitude: float
    provider: Literal["open-meteo", "frostguard-demo"]
    data_type: Literal["forecast", "simulated"]
    retrieved_at: str
    timezone: Literal["Asia/Kolkata"]
    forecast_start: str
    forecast_end: str
    daily: list[Day]
    hourly: list[Hour]
    fallback_reason: str | None


class WeatherFailure(BaseModel):
    village_id: str
    village_name: str
    reason: str


class WeatherBatch(BaseModel):
    weather: list[Weather]
    failures: list[WeatherFailure]
