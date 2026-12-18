import json
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent / "pilot_config.json").read_text(encoding="utf-8"))
VILLAGES = {v["id"]: v for v in CONFIG["villages"]}
