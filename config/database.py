"""Local MySQL settings. Environment variables override db_config.json."""
import json
import os
from pathlib import Path
from re import fullmatch
BASE_DIR = Path(__file__).resolve().parent.parent
config = json.loads((BASE_DIR / "db_config.json").read_text(encoding="utf-8"))
def connection_options():
    options = {k: os.getenv("MYSQL_" + k.upper(), str(v)) for k, v in config.items()}
    if not fullmatch(r"[A-Za-z0-9_]{1,64}", options["name"]):
        raise ValueError("MYSQL_NAME must use only letters, numbers and underscores.")
    return options
def django_database():
    c = connection_options()
    return {"ENGINE": "django.db.backends.mysql", "NAME": c["name"], "USER": c["user"],
            "PASSWORD": c["password"], "HOST": c["host"], "PORT": c["port"],
            "OPTIONS": {"charset": "utf8mb4", "init_command": "SET sql_mode='STRICT_TRANS_TABLES'"}}
