# Frost engine handover for Person 4

> Historical handover. This document describes an earlier project stage. See README.md and docs/api.md for current behavior.

Person 3 owns the frost-risk calculation. This library does not change the API, the weather fetcher, storage, or notifications. Call it with a weather object Person 2 already returns, plus a crop, a growth stage, and a language.

The score is an illustrative prototype. It is not a validated frost probability. Do not send it to farmers as a confirmed warning, and do not turn it into advice to irrigate, harvest, spray, or use other protection.

## What to call

From the repository root, with the virtual environment activated:

```python
from backend.weather.service import get_weather
from backend.frost_engine import assess_frost_risk

weather = get_weather("035749")
result = assess_frost_risk(
    weather,
    crop="Wheat",
    growth_stage="vegetative",
    language="pa",
)
```

`get_weather` is Person 2's function. Leave `backend/weather/` unchanged. `assess_frost_risk` does not fetch weather and does not write to the database.

Village ids come from `backend/config/pilot_config.json`:

| Village | Id |
| --- | --- |
| Goniana Kalan | `035749` |
| Gill Patti | `035740` |
| Bhucho Kalan | `035734` |

Crops and languages also come from that file: `Wheat`, `Mustard`, `Potato`, and `en`, `hi`, `pa`. Do not copy those lists into a new config.

`POST /api/assessments` is still Person 2's route. It stores `village_id` and `crop` with status `pending_engine`. It has no growth stage. This engine does not subscribe to that route. When you integrate later, read the pending assessment, choose a growth stage from the list below, load that village's weather, then call `assess_frost_risk`.

## The three building blocks

```python
from backend.frost_engine import (
    calculate_village_risk,
    personalize_crop_risk,
    generate_advisory,
)

village = calculate_village_risk(weather)
crop = personalize_crop_risk(village["village_score"], "Mustard", "sensitive_growth")
note = generate_advisory("Mustard", "sensitive_growth", crop["risk_category"], "hi")
```

- `calculate_village_risk(weather)` uses weather only. The same weather always returns the same village score.
- `personalize_crop_risk(village_score, crop, growth_stage)` starts from that score and adds the configured crop and stage adjustments. It stays inside 0–100.
- `generate_advisory(crop, growth_stage, risk_level, language)` returns English, Hindi, or Punjabi. If Hindi or Punjabi text is missing, the result is an error. English is not substituted.

`assess_frost_risk` calls those three and returns one object.

## Growth stages you may pass

These ids are defined in `backend/frost_engine/crop_profiles.json`. Any other string is rejected.

| Id | Meaning in this prototype |
| --- | --- |
| `establishment` | Just after sowing or planting. The caller supplies this label. The engine cannot see the field. |
| `vegetative` | Leaves and stems are growing. Caller-supplied label only. |
| `sensitive_growth` | Stand-in for the period this prototype treats as more vulnerable, such as flowering or tuber bulking. Not a diagnosis. |
| `maturity` | Nearing maturity. This does not recommend harvest. |

## Output shape

A successful forecast looks like this. Factor arrays are shortened here; the live object includes every factor.

```json
{
  "status": "ok",
  "village_id": "035749",
  "village_name": "Goniana Kalan",
  "latitude": 30.3419,
  "longitude": 74.9487,
  "provider": "open-meteo",
  "data_type": "forecast",
  "simulated": false,
  "demo_notice": null,
  "retrieved_at": "2026-01-01T00:00:00+00:00",
  "timezone": "Asia/Kolkata",
  "forecast_start": "2026-01-01T00:00:00+05:30",
  "forecast_end": "2026-01-01T02:00:00+05:30",
  "fallback_reason": null,
  "prototype_only": true,
  "use_for_operational_decision": false,
  "village_risk": {
    "score": 74,
    "category": "High",
    "factors": [],
    "explanation": "Each used factor is named here, with its component and the points it added."
  },
  "crop_risk": {
    "crop": "Wheat",
    "growth_stage": "vegetative",
    "village_score": 74,
    "crop_adjustment": 0,
    "stage_adjustment": 0,
    "raw_score": 74,
    "personalized_score": 74,
    "clamped": false,
    "category": "High",
    "explanation": "Started from the village score of 74..."
  },
  "advisory": {
    "status": "ok",
    "language": "en",
    "crop": "Wheat",
    "growth_stage": "vegetative",
    "risk_level": "High",
    "message": "Wheat (leafy growth): prototype frost category is High. ...",
    "source": "configured_rule",
    "expert_validation_required": true,
    "disclaimer": "Prototype guidance only. ..."
  },
  "disclaimer": "Illustrative prototype for the Bathinda pilot. ..."
}
```

Categories, for both the village score and the personalized score:

| Score | Category |
| --- | --- |
| 0–39 | Low |
| 40–69 | Moderate |
| 70–100 | High |

The final score is rounded to the nearest integer. A `.5` rounds up.

### Status values

| `status` | Meaning |
| --- | --- |
| `ok` | Village score, crop score, and advisory are all present. |
| `unavailable` | Temperature was missing, so no score was invented. `village_risk.score` is null. |
| `error` | The weather, crop, stage, language, or a translation was invalid. A village score is still included when the weather itself was valid. |

`use_for_operational_decision` is always `false`. The formula is a teaching prototype, including when `data_type` is `forecast`.

## Simulated weather

Person 2 sets `data_type` to `simulated` and `provider` to `frostguard-demo` when Open-Meteo cannot be used. The engine still calculates a demo score, and it keeps those fields.

When `simulated` is `true`:

- `demo_notice` is a visible sentence in the requested language.
- English begins with `SIMULATED WEATHER`.
- Hindi begins with `सिमुलेटेड मौसम`.
- Punjabi begins with `ਸਿਮੂਲੇਟਡ ਮੌਸਮ`.
- Do not use that result for an operational frost decision. Show the notice if you display the demo.

A live forecast has `simulated: false` and `demo_notice: null`.

## Worked example

Input weather for Goniana Kalan, Open-Meteo shape:

- Daily minimum: `4.0°C`
- Hourly temperature: `2.0`, `1.0`, `6.0`
- Humidity: `85`, `90`, and one null (null is skipped)
- Wind km/h: `6`, `4`, `8`
- Cloud cover: `20`, `10`, `30`
- Dew point: `0.5`, `0.0`, and one null

Village score: **74, High**. Crop and stage do not change that 74.

| Crop | Stage | Adjustments | Personalized score |
| --- | --- | --- | --- |
| Wheat | vegetative | +0 crop, +0 stage | 74 High |
| Mustard | sensitive_growth | +6 crop, +10 stage | 90 High |
| Potato | establishment | +10 crop, +6 stage | 90 High |

The same weather with only the daily minimum, and every hourly reading null:

| Daily minimum | Village score | Category |
| --- | --- | --- |
| 10°C or 8°C | 0 | Low |
| 4.88°C | 39 | Low |
| 4.8°C | 40 | Moderate |
| 4°C | 50 | Moderate |
| 2.48°C | 69 | Moderate |
| 2.4°C | 70 | High |
| 0°C or colder | 100 | High |

Personalized scores are clamped. Potato at `sensitive_growth` added to a village score of 100 would be 122, and the engine returns 100. Wheat at `maturity` added to 0 would be -4, and the engine returns 0.

## Advisory examples

English, wheat, leafy growth, High:

> Wheat (leafy growth): prototype frost category is High. Contact an agricultural expert or a local extension officer about this crop and stage. This message does not tell you to irrigate, harvest early, spray chemicals, or use other protection. This is not a confirmed frost warning. Crop note: written for wheat. It does not measure how vulnerable this wheat crop actually is. Stage note: leafy growth. The engine cannot see the real stage in the field.

Hindi, mustard, sensitive growth, High:

> सरसों (संवेदनशील बढ़त अवस्था): इस प्रारूप में पाला श्रेणी अधिक है। इस फसल और अवस्था के बारे में कृषि विशेषज्ञ या स्थानीय विस्तार अधिकारी से संपर्क करें। यह संदेश सिंचाई, जल्दी कटाई, दवा या अन्य सुरक्षा नहीं कहता। यह पक्की ठंड चेतावनी नहीं है। फसल नोट: यह सरसों के लिए लिखा गया है। यह इस सरसों की असली संवेदनशीलता नहीं मापता। अवस्था नोट: प्रारूप की संवेदनशील बढ़त। इंजन खेत की असली अवस्था नहीं देख सकता।

Punjabi, potato, early establishment, High:

> ਆਲੂ (ਸ਼ੁਰੂਆਤੀ ਅਵਸਥਾ): ਇਸ ਨਮੂਨੇ ਵਿੱਚ ਠੰਡ ਦੀ ਸ਼੍ਰੇਣੀ ਉੱਚੀ ਹੈ। ਇਸ ਫਸਲ ਅਤੇ ਅਵਸਥਾ ਬਾਰੇ ਖੇਤੀਬਾੜੀ ਮਾਹਿਰ ਜਾਂ ਸਥਾਨਕ ਖੇਤੀ ਅਧਿਕਾਰੀ ਨਾਲ ਸੰਪਰਕ ਕਰੋ। ਇਹ ਸੁਨੇਹਾ ਸਿੰਚਾਈ, ਜਲਦੀ ਵਾਢੀ, ਦਵਾਈ ਜਾਂ ਹੋਰ ਸੁਰੱਖਿਆ ਨਹੀਂ ਕਹਿੰਦਾ। ਇਹ ਪੱਕੀ ਠੰਡ ਚੇਤਾਵਨੀ ਨਹੀਂ ਹੈ। ਫਸਲ ਨੋਟ: ਇਹ ਆਲੂ ਲਈ ਲਿਖਿਆ ਗਿਆ ਹੈ। ਇਹ ਇਸ ਆਲੂ ਦੀ ਅਸਲ ਸੰਵੇਦਨਸ਼ੀਲਤਾ ਨਹੀਂ ਮਾਪਦਾ। ਅਵਸਥਾ ਨੋਟ: ਸ਼ੁਰੂਆਤੀ ਅਵਸਥਾ। ਇੰਜਣ ਖੇਤ ਦੀ ਅਸਲ ਅਵਸਥਾ ਨਹੀਂ ਵੇਖ ਸਕਦਾ।

Low and Moderate use the same pattern with calmer wording: watch the forecast, or check it again with an expert. They still refuse irrigation, early harvest, chemicals, and other protection.

If a specific rule is removed from `advisory_rules.json`, the engine uses the `fallback` text in the requested language. If that language is also missing, `status` is `error`, `error` is `missing_translation`, and no English message is returned.

## Scoring formula

Configuration lives in `backend/frost_engine/scoring_config.json`. Nothing is random. The clock is not used. Null measurements are skipped. A factor with no readings is left out, and the weights of the factors that remain are scaled so they still add up to the full score.

Each used factor first becomes a component from 0 to 100. Then:

`points = component × that factor's weight / sum of weights actually used`

`village score = round(sum of points)`

| Factor | Weight | What raises the prototype score |
| --- | --- | --- |
| Minimum temperature | 40 | Colder minimum. 0°C or below = 100. 8°C or above = 0. 4°C = 50. Uses the lowest daily `temperature_2m_min`. If every daily minimum is null, uses the lowest hourly `temperature_2m` and says so. |
| Cold persistence | 15 | Share of hourly temperatures at or below 2°C. Skipped when no hourly temperature exists. |
| Humidity | 15 | Higher average `relative_humidity_2m`. 40% or below = 0. 90% or above = 100. |
| Wind | 10 | Calmer average `wind_speed_10m` in km/h. 5 km/h or less = 100. 20 km/h or more = 0. This assumes still air favors cooling. That is a prototype assumption. |
| Cloud cover | 10 | Clearer average `cloud_cover`. 20% or less = 100. 80% or more = 0. |
| Dew point | 10 | Lower `dew_point_2m`. 0°C or below starts at 100. 6°C or above starts at 0. If, at the coldest hour that has both readings, temperature minus dew point is 2°C or less, keep the full dew-point component. If that gap is 8°C or more, multiply by 0.5. The multiplier is a straight line between those gaps. |

Straight lines connect every pair of cutoffs. Humidity must be 0–100, cloud cover must be 0–100, and wind cannot be negative. Anything outside that, or a non-numeric reading, returns `invalid_input` instead of a score. If there is no daily minimum and no hourly temperature, status is `unavailable`.

Crop formula, from `crop_profiles.json`:

`personalized = clamp(village score + crop adjustment + stage adjustment, 0, 100)`

| Crop | Crop adjustment | establishment | vegetative | sensitive_growth | maturity |
| --- | --- | --- | --- | --- | --- |
| Wheat | 0 | +4 | 0 | +8 | -4 |
| Mustard | +6 | +4 | +2 | +10 | -2 |
| Potato | +10 | +6 | +4 | +12 | 0 |

Wheat's 0 is a reference choice so the other two crops can show a difference in the pilot. Potato's +10 makes it the highest of the three in demos. These are not measured vulnerabilities.

## Files Person 4 can read

- `backend/frost_engine/__init__.py` exports the functions.
- `backend/frost_engine/frost_calculator.py` scores the village and the crop.
- `backend/frost_engine/advisories.py` builds the message.
- `backend/frost_engine/scoring_config.json` holds weights and cutoffs.
- `backend/frost_engine/crop_profiles.json` holds crop and stage adjustments.
- `backend/frost_engine/advisory_rules.json` holds the three languages. `overrides` can replace one crop, stage, risk, and language without changing the others.
- `tests/test_frost_engine.py` is the engine test suite.

## Setup check

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On 19 Dec 2026 this command ran 35 tests: the engine tests plus Person 2's existing tests. Result: `OK`. One Starlette deprecation warning appeared from the existing API test client. It did not fail any test.
