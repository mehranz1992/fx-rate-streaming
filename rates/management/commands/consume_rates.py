import json
from decimal import Decimal, InvalidOperation

from confluent_kafka import Consumer, KafkaException
from django.conf import settings
from django.core.management.base import BaseCommand

from rates.cache_service import process_event
from rates.cache_service import restore_history


class Command(BaseCommand):
    def handle(self, *args, **options):
        restored = restore_history()
        self.stdout.write(f"Loaded {restored} historical entries")
        supported_pairs = set(settings.CURRENCY_PAIRS)

        consumer = Consumer({
            "bootstrap.servers": settings.KAFKA_BOOTSTRAP_SERVERS,
            "group.id": "exchange-rates-stream",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": True,
            "enable.auto.offset.store": False,
            "auto.commit.interval.ms": 1000,
        })

        consumer.subscribe([settings.KAFKA_TOPIC])

        self.stdout.write("Exchange-rate consumer started")

        try:
            while True:

                message = consumer.poll(1.0)
                if message is None:
                    continue
                if message.error():
                    raise KafkaException(message.error())

                try:
                    payload = json.loads(message.value(), parse_float=Decimal)
                    rate = Decimal(str(payload["rate"]))

                    if not rate.is_finite():
                        raise ValueError("Invalid rate")

                    event = {
                        "event_id": int(payload["event_id"]),
                        "event_time": int(payload["event_time"]),
                        "ccy_couple": payload["ccy_couple"],
                        "rate": format(rate, "f"),
                    }

                except (ValueError, TypeError, KeyError, InvalidOperation) as exc:
                    self.stderr.write(str(exc))
                    consumer.store_offsets(message=message)
                    continue

                if event["ccy_couple"] in supported_pairs:
                    process_event(event)

                consumer.store_offsets(message=message)

        except KeyboardInterrupt:
            pass

        finally:
            consumer.close()
