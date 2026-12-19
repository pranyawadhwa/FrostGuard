"""Village frost score and crop personalization.

The score uses only weather. Crop and growth stage are applied afterwards.
Same weather always produces the same village score. Nothing here is random,
and the clock is not consulted.

This is an illustrative prototype, not a validated frost-probability model.
"""

import json
import math
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from backend.config import CONFIG
from backend.frost_engine.advisories import generate_advisory, supported_languages

_DIR = Path(__file__).resolve().parent
SCORING = json.loads((_DIR / "scoring_config.json").read_text(encoding="utf-8"))
PROFILES = json.loads((_DIR / "crop_profiles.json").read_text(encoding="utf-8"))

FACTOR_ORDER = (
    "minimum_temperature",
    "cold_persistence",
    "humidity",
    "wind",
    "cloud_cover",
    "dew_point",
)


def supported_crops():
    return list(CONFIG["crops"])


def supported_growth_stages():
    return [stage["id"] for stage in PROFILES["stages"]]


def _check_config():
    weights = SCORING["weights"]
    missing = [name for name in FACTOR_ORDER if name not in weights]
    if missing:
        raise ValueError(f"Scoring config is missing weights: {', '.join(missing)}")
    for name, weight in weights.items():
        if not isinstance(weight, int) or isinstance(weight, bool) or weight <= 0:
            raise ValueError(f"Weight for {name} must be a positive integer")
    bands = SCORING["categories"]
    if [band["name"] for band in bands] != ["Low", "Moderate", "High"]:
        raise ValueError("Categories must be Low, Moderate, then High")
    if [(band["min"], band["max"]) for band in bands] != [(0, 39), (40, 69), (70, 100)]:
        raise ValueError("Category bounds must be 0-39, 40-69, and 70-100")
    configured = set(PROFILES["crops"])
    expected = set(CONFIG["crops"])
    if configured != expected:
        raise ValueError(
            "Crop profiles must match pilot_config crops. "
            f"Config has {sorted(expected)}. Profiles have {sorted(configured)}."
        )
    stage_ids = supported_growth_stages()
    if len(stage_ids) != len(set(stage_ids)):
        raise ValueError("Growth stage ids must be unique")
    for crop, profile in PROFILES["crops"].items():
        if set(profile["stages"]) != set(stage_ids):
            raise ValueError(f"{crop} must define every supported growth stage")
        for value in [profile["vulnerability_adjustment"], *profile["stages"].values()]:
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{crop} adjustments must be integers")
    for code in supported_languages():
        if code not in SCORING["simulated_notices"]:
            raise ValueError(f"Simulated-weather notice is missing language {code}")


_check_config()


def _error(code, message, **extra):
    body = {"status": "error", "error": code, "message": message, "disclaimer": SCORING["disclaimer"]}
    body.update(extra)
    return body


def _as_mapping(weather):
    if hasattr(weather, "model_dump"):
        weather = weather.model_dump()
    if isinstance(weather, dict):
        return weather
    return None


def _finite(value, label, errors):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{label} must be a number or null")
        return None
    if not math.isfinite(value):
        errors.append(f"{label} must be a finite number")
        return None
    return float(value)


def _rows(weather, key, errors):
    if key not in weather or weather[key] is None:
        return []
    rows = weather[key]
    if not isinstance(rows, list):
        errors.append(f"{key} must be a list")
        return []
    cleaned = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            errors.append(f"{key}[{index}] must be an object")
            continue
        cleaned.append(row)
    return cleaned


def _column(rows, key, label, errors, minimum=None, maximum=None):
    values = []
    for index, row in enumerate(rows):
        if key not in row:
            continue
        number = _finite(row[key], f"{label}[{index}]", errors)
        if number is None:
            continue
        if minimum is not None and number < minimum:
            errors.append(f"{label}[{index}] is below {minimum}")
        elif maximum is not None and number > maximum:
            errors.append(f"{label}[{index}] is above {maximum}")
        else:
            values.append(number)
    return values


def _decimal(value):
    return Decimal(str(value))


def _rising(value, low, high):
    number = _decimal(value)
    start = _decimal(low)
    end = _decimal(high)
    if number <= start:
        return Decimal(0)
    if number >= end:
        return Decimal(100)
    return (number - start) / (end - start) * Decimal(100)


def _falling(value, full_risk, no_risk):
    number = _decimal(value)
    full = _decimal(full_risk)
    quiet = _decimal(no_risk)
    if number <= full:
        return Decimal(100)
    if number >= quiet:
        return Decimal(0)
    return (quiet - number) / (quiet - full) * Decimal(100)


def _mean(values):
    total = sum((_decimal(value) for value in values), Decimal(0))
    return total / Decimal(len(values))


def _display(number):
    quantized = _decimal(number).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized == quantized.to_integral_value():
        return int(quantized)
    return float(quantized)


def _round_score(number):
    return int(_decimal(number).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def risk_category(score):
    for band in SCORING["categories"]:
        if band["min"] <= score <= band["max"]:
            return band["name"]
    return None


def _unused(name, reason):
    return {
        "name": name,
        "used": False,
        "reason": reason,
        "configured_weight": SCORING["weights"][name],
        "note": SCORING["weight_notes"][name],
    }


def _used(name, component, detail):
    body = {
        "name": name,
        "used": True,
        "component": _display(component),
        "_exact": _decimal(component),
        "configured_weight": SCORING["weights"][name],
        "note": SCORING["weight_notes"][name],
    }
    body.update(detail)
    return body


def calculate_village_risk(weather):
    """Score one village from a Person 2 weather object. Crop is ignored."""
    source = _as_mapping(weather)
    if source is None:
        return _error("invalid_input", "Weather must be an object with Person 2's fields.")

    errors = []
    daily = _rows(source, "daily", errors)
    hourly = _rows(source, "hourly", errors)
    daily_mins = _column(daily, "temperature_2m_min", "daily.temperature_2m_min", errors)
    hourly_temps = _column(hourly, "temperature_2m", "hourly.temperature_2m", errors)
    humidity = _column(
        hourly, "relative_humidity_2m", "hourly.relative_humidity_2m", errors, 0, 100
    )
    wind = _column(hourly, "wind_speed_10m", "hourly.wind_speed_10m", errors, 0, None)
    cloud = _column(hourly, "cloud_cover", "hourly.cloud_cover", errors, 0, 100)
    dew_points = _column(hourly, "dew_point_2m", "hourly.dew_point_2m", errors)
    if errors:
        return _error("invalid_input", " ".join(errors))

    data_type = source.get("data_type")
    if data_type not in ("forecast", "simulated"):
        return _error(
            "invalid_input",
            "data_type must be 'forecast' or 'simulated' so simulated demo data cannot be mistaken for a forecast.",
        )

    if not daily_mins and not hourly_temps:
        return {
            "status": "unavailable",
            "error": "insufficient_weather",
            "message": (
                "No usable temperature. Provide at least one daily temperature_2m_min "
                "or one hourly temperature_2m. Other fields may be null, but temperature cannot."
            ),
            "village_score": None,
            "risk_category": None,
            "disclaimer": SCORING["disclaimer"],
            **_identity(source),
        }

    factors = []
    if daily_mins:
        minimum = min(daily_mins)
        minimum_source = "lowest daily temperature_2m_min"
    else:
        minimum = min(hourly_temps)
        minimum_source = "lowest hourly temperature_2m, because every daily minimum was missing"
    limits = SCORING["minimum_temperature"]
    minimum_component = _falling(minimum, limits["full_risk_celsius"], limits["no_risk_celsius"])
    factors.append(_used("minimum_temperature", minimum_component, {
        "input_celsius": _display(minimum),
        "input_source": minimum_source,
        "full_risk_celsius": limits["full_risk_celsius"],
        "no_risk_celsius": limits["no_risk_celsius"],
    }))

    if hourly_temps:
        cutoff = SCORING["cold_persistence"]["cold_hour_at_or_below_celsius"]
        cold_hours = sum(1 for value in hourly_temps if _decimal(value) <= _decimal(cutoff))
        persistence = Decimal(100) * Decimal(cold_hours) / Decimal(len(hourly_temps))
        factors.append(_used("cold_persistence", persistence, {
            "cold_hours": cold_hours,
            "temperature_hours": len(hourly_temps),
            "cold_hour_at_or_below_celsius": cutoff,
        }))
    else:
        factors.append(_unused("cold_persistence", "No hourly temperature_2m values were available."))

    factors.extend(_optional_average("humidity", humidity, _rising, SCORING["humidity"]["no_risk_percent"], SCORING["humidity"]["full_risk_percent"], "percent"))
    factors.extend(_optional_average("wind", wind, _falling, SCORING["wind"]["full_risk_kmh"], SCORING["wind"]["no_risk_kmh"], "km/h"))
    factors.extend(_optional_average("cloud_cover", cloud, _falling, SCORING["cloud_cover"]["full_risk_percent"], SCORING["cloud_cover"]["no_risk_percent"], "percent"))
    factors.append(_dew_factor(hourly, dew_points))

    used = [factor for factor in factors if factor["used"]]
    weight_total = sum(factor["configured_weight"] for factor in used)
    exact_points = []
    for factor in used:
        share = Decimal(factor["configured_weight"]) / Decimal(weight_total)
        contributed = factor.pop("_exact") * share
        factor["weight_share"] = _display(share * Decimal(100))
        factor["points"] = _display(contributed)
        exact_points.append(contributed)
    score = _round_score(sum(exact_points, Decimal(0)))
    score = max(0, min(100, score))
    category = risk_category(score)
    return {
        "status": "ok",
        "village_score": score,
        "risk_category": category,
        "factors": factors,
        "how_to_read": SCORING["how_to_read"],
        "explanation": _village_explanation(score, category, factors),
        "disclaimer": SCORING["disclaimer"],
        **_identity(source),
    }


def _optional_average(name, values, scale, start, end, unit):
    if not values:
        return [_unused(name, "Every reading was missing or null.")]
    average = _mean(values)
    component = scale(average, start, end)
    return [_used(name, component, {
        "average": _display(average),
        "readings": len(values),
        "unit": unit,
        "scale_start": start,
        "scale_end": end,
    })]


def _dew_factor(hourly, dew_points):
    if not dew_points:
        return _unused("dew_point", "Every dew_point_2m reading was missing or null.")
    settings = SCORING["dew_point"]
    lowest = min(dew_points)
    coldness = _falling(lowest, settings["full_risk_celsius"], settings["no_risk_celsius"])
    pair = _coldest_pair(hourly)
    if pair is None:
        multiplier = Decimal(1)
        depression = None
        spread = "No hour had both temperature_2m and dew_point_2m, so dryness was not applied."
    else:
        depression = _decimal(pair[0]) - _decimal(pair[1])
        multiplier = _moisture_multiplier(depression, settings)
        spread = (
            f"At the coldest paired hour, temperature minus dew point was {_display(depression)}°C. "
            f"Moisture multiplier is {_display(multiplier)}."
        )
    component = coldness * multiplier
    return _used("dew_point", component, {
        "lowest_dew_point_celsius": _display(lowest),
        "coldness_component": _display(coldness),
        "depression_celsius": None if depression is None else _display(depression),
        "moisture_multiplier": _display(multiplier),
        "spread_note": spread,
    })


def _coldest_pair(hourly):
    chosen = None
    for row in hourly:
        temperature = row.get("temperature_2m")
        dew_point = row.get("dew_point_2m")
        if temperature is None or dew_point is None:
            continue
        if not isinstance(temperature, (int, float)) or isinstance(temperature, bool):
            continue
        if not isinstance(dew_point, (int, float)) or isinstance(dew_point, bool):
            continue
        if chosen is None or temperature < chosen[0]:
            chosen = (float(temperature), float(dew_point))
    return chosen


def _moisture_multiplier(depression, settings):
    moist = _decimal(settings["moist_depression_celsius"])
    dry = _decimal(settings["dry_depression_celsius"])
    floor = _decimal(settings["dry_multiplier"])
    if depression <= moist:
        return Decimal(1)
    if depression >= dry:
        return floor
    return Decimal(1) - (Decimal(1) - floor) * (depression - moist) / (dry - moist)


def _identity(source):
    simulated = source.get("data_type") == "simulated"
    notice = None
    if simulated:
        notice = SCORING["simulated_notices"]["en"]
    return {
        "village_id": source.get("village_id"),
        "village_name": source.get("village_name"),
        "latitude": source.get("latitude"),
        "longitude": source.get("longitude"),
        "provider": source.get("provider"),
        "data_type": source.get("data_type"),
        "retrieved_at": source.get("retrieved_at"),
        "timezone": source.get("timezone"),
        "forecast_start": source.get("forecast_start"),
        "forecast_end": source.get("forecast_end"),
        "fallback_reason": source.get("fallback_reason"),
        "simulated": simulated,
        "demo_notice": notice,
        "prototype_only": True,
        "use_for_operational_decision": False,
    }


def _village_explanation(score, category, factors):
    parts = []
    for factor in factors:
        if not factor["used"]:
            parts.append(f"{factor['name']} was not used: {factor['reason']}")
            continue
        parts.append(
            f"{factor['name']} scored {factor['component']} out of 100 "
            f"and added {factor['points']} points after weighting."
        )
    parts.append(
        f"Village score is {score}, category {category}. "
        "Crop and growth stage were not part of this number."
    )
    return " ".join(parts)


def personalize_crop_risk(village_score, crop, growth_stage):
    """Shift a finished village score by the configured crop and stage."""
    if isinstance(village_score, bool) or not isinstance(village_score, (int, float)):
        return _error("invalid_input", "village_score must be a number from 0 to 100.")
    if not math.isfinite(village_score) or village_score < 0 or village_score > 100:
        return _error("invalid_input", "village_score must be from 0 to 100.")
    crops = supported_crops()
    if crop not in crops:
        return _error(
            "unsupported_crop",
            f"Crop {crop!r} is not in the pilot configuration. Supported crops: {', '.join(crops)}.",
        )
    stages = supported_growth_stages()
    if growth_stage not in stages:
        return _error(
            "unsupported_growth_stage",
            f"Growth stage {growth_stage!r} is not configured. Supported stages: {', '.join(stages)}.",
        )
    profile = PROFILES["crops"][crop]
    stage_adjustment = profile["stages"][growth_stage]
    crop_adjustment = profile["vulnerability_adjustment"]
    raw = _decimal(village_score) + Decimal(crop_adjustment) + Decimal(stage_adjustment)
    clamped_value = min(Decimal(100), max(Decimal(0), raw))
    score = _round_score(clamped_value)
    meaning = next(stage["meaning"] for stage in PROFILES["stages"] if stage["id"] == growth_stage)
    return {
        "status": "ok",
        "crop": crop,
        "growth_stage": growth_stage,
        "village_score": _display(village_score),
        "crop_adjustment": crop_adjustment,
        "stage_adjustment": stage_adjustment,
        "raw_score": _display(raw),
        "personalized_score": score,
        "clamped": clamped_value != raw,
        "risk_category": risk_category(score),
        "profile_disclaimer": PROFILES["disclaimer"],
        "crop_why": profile["why"],
        "stage_meaning": meaning,
        "explanation": (
            f"Started from the village score of {_display(village_score)}. "
            f"Crop adjustment for {crop}: {crop_adjustment:+d}. "
            f"Growth-stage adjustment for {growth_stage}: {stage_adjustment:+d}. "
            f"Before clamping, the result was {_display(raw)}. "
            f"After keeping it inside 0 to 100 and rounding, the personalized score is {score} "
            f"({risk_category(score)}). {profile['why']}"
        ),
        "disclaimer": PROFILES["disclaimer"],
    }


def assess_frost_risk(weather, crop, growth_stage, language):
    """One object Person 4 can store or display. Does not call the API."""
    village = calculate_village_risk(weather)
    if village["status"] != "ok":
        return {
            "status": village["status"],
            "village_id": village.get("village_id"),
            "village_name": village.get("village_name"),
            "provider": village.get("provider"),
            "data_type": village.get("data_type"),
            "simulated": village.get("simulated", False),
            "demo_notice": _demo_notice(village, language),
            "village_risk": {
                "score": None,
                "category": None,
                "explanation": village.get("message"),
            },
            "crop_risk": None,
            "advisory": None,
            "use_for_operational_decision": False,
            "prototype_only": True,
            "disclaimer": SCORING["disclaimer"],
        }

    crop_risk = personalize_crop_risk(village["village_score"], crop, growth_stage)
    advisory = None
    if crop_risk["status"] == "ok":
        advisory = generate_advisory(crop, growth_stage, crop_risk["risk_category"], language)
    status = "ok" if advisory and advisory["status"] == "ok" else "error"
    return _assessment(village, language, status, _public_crop(crop_risk), advisory)


def _public_crop(crop_risk):
    if crop_risk["status"] != "ok":
        return crop_risk
    return {
        "crop": crop_risk["crop"],
        "growth_stage": crop_risk["growth_stage"],
        "village_score": crop_risk["village_score"],
        "crop_adjustment": crop_risk["crop_adjustment"],
        "stage_adjustment": crop_risk["stage_adjustment"],
        "raw_score": crop_risk["raw_score"],
        "personalized_score": crop_risk["personalized_score"],
        "clamped": crop_risk["clamped"],
        "category": crop_risk["risk_category"],
        "explanation": crop_risk["explanation"],
        "crop_why": crop_risk["crop_why"],
        "stage_meaning": crop_risk["stage_meaning"],
    }


def _assessment(village, language, status, crop_risk, advisory):
    return {
        "status": status,
        "village_id": village["village_id"],
        "village_name": village["village_name"],
        "latitude": village["latitude"],
        "longitude": village["longitude"],
        "provider": village["provider"],
        "data_type": village["data_type"],
        "simulated": village["simulated"],
        "demo_notice": _demo_notice(village, language),
        "retrieved_at": village["retrieved_at"],
        "timezone": village["timezone"],
        "forecast_start": village["forecast_start"],
        "forecast_end": village["forecast_end"],
        "fallback_reason": village["fallback_reason"],
        "prototype_only": True,
        "use_for_operational_decision": False,
        "village_risk": {
            "score": village["village_score"],
            "category": village["risk_category"],
            "factors": village["factors"],
            "explanation": village["explanation"],
        },
        "crop_risk": crop_risk,
        "advisory": advisory,
        "disclaimer": SCORING["disclaimer"],
    }


def _demo_notice(village, language):
    if not village.get("simulated"):
        return None
    return SCORING["simulated_notices"].get(language)
