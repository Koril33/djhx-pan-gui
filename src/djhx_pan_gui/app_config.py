from pathlib import Path

PROJECT_NAME = "djhx-pan"
PROJECT_CN_NAME = "DJHX-云盘"

APP_VERSION = "v0.0.5"

DB_PATH = Path.home() / f"{PROJECT_NAME}" / f"{PROJECT_NAME}.db"

if not DB_PATH.parent.exists():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)