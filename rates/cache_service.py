from datetime import datetime, timedelta
from decimal import Decimal
from time import time_ns
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.conf import settings

from rates.history_store import event_order, load_history, save_history

NY = ZoneInfo("America/New_York")

ACTIVE_PERIOD_MS = 30_000
CURRENT_TTL = 60
HISTORY_TTL = 3 * 24 * 60 * 60


def current_key(pair):
    return f"fx:current:{pair}"


def history_key(pair, date):
    return f"fx:history:{date}:{pair}"


def now_ms():
    return time_ns() // 1_000_000


def is_active(event, timestamp):
    return event is not None and 0 <= timestamp - event["event_time"] <= ACTIVE_PERIOD_MS


def store_if_newer(key, event, timeout):
    previous = cache.get(key)

    if previous is None or event_order(event) > event_order(previous):
        failed = cache.set_many({key: event}, timeout=timeout)

        if failed:
            raise RuntimeError(f"Cache write failed: {key}")


def process_event(event):
    timestamp = now_ms()

    if Decimal(event["rate"]) == 0:
        return

    if event["event_time"] > timestamp:
        return

    pair = event["ccy_couple"]

    # Current rate: Memcached only
    if is_active(event, timestamp):
        store_if_newer(current_key(pair), event, CURRENT_TTL)

    # Historical rate: File + Memcached
    event_dt = datetime.fromtimestamp(event["event_time"] // 1000, tz=NY)

    today = datetime.fromtimestamp(timestamp // 1000, tz=NY).date()

    yesterday = today - timedelta(days=1)

    if event_dt.date() in (today, yesterday) and event_dt.hour == 17 \
            and event_dt.minute == 0 and event_dt.second == 0:
        date = event_dt.date()
        saved_event = save_history(date, event)
        store_if_newer(history_key(pair, date), saved_event, HISTORY_TTL)


def get_rates(pairs):
    timestamp = now_ms()
    yesterday = datetime.fromtimestamp(timestamp // 1000, tz=NY).date() - timedelta(days=1)

    keys = []
    for pair in pairs:
        keys.append(current_key(pair))
        keys.append(history_key(pair, yesterday))

    cached_data = cache.get_many(keys)
    results = []

    for pair in pairs:

        current = cached_data.get(current_key(pair))

        if not is_active(current, timestamp):
            continue

        historical = cached_data.get(history_key(pair, yesterday))

        current_rate = Decimal(current["rate"])

        change = None

        if historical is not None:
            historical_rate = Decimal(historical["rate"])

            change = ((current_rate - historical_rate) / historical_rate) * 100

        results.append(
            {
                "ccy_couple": pair,
                "rate": format(current_rate, "f"),
                "change": format(change, ".3f") if change is not None else None
            }
        )

    return results


def restore_history():
    today = datetime.now(NY).date()

    supported_pairs = set(settings.CURRENCY_PAIRS)

    count = 0

    for date in (today - timedelta(days=1), today):

        for pair, event in load_history(date).items():
            if pair in supported_pairs:
                store_if_newer(history_key(pair, date), event, HISTORY_TTL)
            count += 1

    return count
