import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings


def history_path(date):
    directory = Path(getattr(settings, "FX_HISTORY_DIR", settings.BASE_DIR / "history"))
    return directory / f"{date}.json"


def load_history(date):
    try:
        with history_path(date).open("r", encoding="utf-8") as file:
            return json.load(file)

    except FileNotFoundError:
        return {}


def event_order(event):
    return event["event_time"], event["event_id"]


def save_history(date, event):
    path = history_path(date)
    rates = load_history(date)

    pair = event["ccy_couple"]
    previous = rates.get(pair)

    if previous is not None and event_order(previous) >= event_order(event):
        return previous

    rates[pair] = event

    path.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None

    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temp_path = Path(file.name)
            json.dump(rates, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp_path, path)

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

    return event
