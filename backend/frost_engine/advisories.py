"""Prototype advisories in English, Hindi, and Punjabi.

Messages are configuration, not agronomy. A missing translation is an error.
This module never substitutes English when Hindi or Punjabi was requested.
"""

import json
from pathlib import Path

from backend.config import CONFIG

_DIR = Path(__file__).resolve().parent
RULES = json.loads((_DIR / "advisory_rules.json").read_text(encoding="utf-8"))


def supported_languages():
    primary = CONFIG["languages"]["primary"]
    return [primary, *CONFIG["languages"]["alternatives"]]


def _require_translations(bucket, label):
    languages = supported_languages()
    missing = [code for code in languages if not _text(bucket.get(code))]
    if missing:
        raise ValueError(f"{label} is missing translations: {', '.join(missing)}")


def _validate_rules(rules):
    languages = supported_languages()
    crops = list(CONFIG["crops"])
    for crop in crops:
        if crop not in rules["crop_names"]:
            raise ValueError(f"Advisory rules have no crop name for {crop}")
        _require_translations(rules["crop_names"][crop], f"crop name {crop}")
        if crop not in rules["crop_sentences"]:
            raise ValueError(f"Advisory rules have no crop sentence for {crop}")
        _require_translations(rules["crop_sentences"][crop], f"crop sentence {crop}")
    for code in languages:
        if code not in rules["fallback"] or not _text(rules["fallback"][code]):
            raise ValueError(f"Advisory fallback is missing language {code}")
    return rules


def _text(value):
    return value.strip() if isinstance(value, str) else ""


_validate_rules(RULES)


def _error(code, message):
    return {
        "status": "error",
        "error": code,
        "message": message,
        "advisory_message": None,
        "expert_validation_required": True,
        "disclaimer": RULES["disclaimer"],
    }


def generate_advisory(crop, growth_stage, risk_level, language, rules=None):
    """Build one prototype advisory.

    ``rules`` is for tests. Production callers can omit it.
    """
    active = rules or RULES
    languages = supported_languages()
    if language not in languages:
        return _error(
            "unsupported_language",
            f"Language {language!r} is not in the pilot configuration. "
            f"Supported languages: {', '.join(languages)}. "
            "English was not substituted.",
        )
    crops = list(CONFIG["crops"])
    if crop not in crops:
        return _error(
            "unsupported_crop",
            f"Crop {crop!r} is not in the pilot configuration. Supported crops: {', '.join(crops)}.",
        )
    stage_labels = active.get("stage_labels", {})
    if growth_stage not in stage_labels:
        return _error(
            "unsupported_growth_stage",
            "Growth stage "
            f"{growth_stage!r} is not configured. Supported stages: {', '.join(stage_labels)}.",
        )
    risk_labels = active.get("risk_labels", {})
    if risk_level not in risk_labels:
        return _error(
            "unsupported_risk_level",
            f"Risk level {risk_level!r} is not configured. Supported levels: {', '.join(risk_labels)}.",
        )

    for label, bucket in (
        (f"crop name for {crop}", active["crop_names"].get(crop, {})),
        (f"stage label for {growth_stage}", stage_labels[growth_stage]),
        (f"risk label for {risk_level}", risk_labels[risk_level]),
        (f"crop sentence for {crop}", active["crop_sentences"].get(crop, {})),
        (f"stage sentence for {growth_stage}", active.get("stage_sentences", {}).get(growth_stage, {})),
    ):
        if not _text(bucket.get(language)):
            return _missing(language, label)

    override = (
        active.get("overrides", {})
        .get(crop, {})
        .get(growth_stage, {})
        .get(risk_level, {})
        .get(language)
    )
    template = active.get("templates", {}).get(risk_level, {}).get(language)
    if _text(override):
        text = override.strip()
        source = "override"
    elif _text(template):
        text = template.format(
            crop=active["crop_names"][crop][language].strip(),
            stage=stage_labels[growth_stage][language].strip(),
            risk=risk_labels[risk_level][language].strip(),
        )
        text = (
            f"{text} {active['crop_sentences'][crop][language].strip()} "
            f"{active['stage_sentences'][growth_stage][language].strip()}"
        )
        source = "configured_rule"
    else:
        fallback = active.get("fallback", {}).get(language)
        if not _text(fallback):
            return _missing(language, f"{risk_level} template and fallback")
        text = fallback.strip()
        source = "fallback"

    return {
        "status": "ok",
        "language": language,
        "crop": crop,
        "growth_stage": growth_stage,
        "risk_level": risk_level,
        "message": text,
        "source": source,
        "expert_validation_required": True,
        "disclaimer": active["disclaimer"],
    }


def _missing(language, label):
    return _error(
        "missing_translation",
        f"No {language} text for {label}. English was not substituted.",
    )
