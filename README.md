## Assumptions and Design Decisions

### Data ingestion and processing

- Exchange-rate events are continuously received through a Kafka topic in JSON format.
- Each event contains `event_id`, `event_time`, `ccy_couple`, and `rate`.
- Event timestamps are represented as Unix epoch milliseconds.
- Supported currency pairs are predefined in the application configuration.
- Zero rates are considered invalid and ignored.
- Events may arrive out of order or be delivered more than once.
- When multiple events have identical timestamps, the event with the highest `event_id` takes precedence.
- Events with future timestamps are considered invalid.

### Current and historical rates

- A rate is considered active if it is the latest valid rate for its currency pair and is not older than 30 seconds.
- The historical reference is the latest valid rate received within the 17:00:00 second of the previous calendar day in New York.
- Daylight saving time is handled automatically using the `America/New_York` timezone.
- No special treatment is applied to weekends or public holidays.
- If a historical reference rate is unavailable, the percentage change is returned as `NULL`.
- Currency pairs without active rates are excluded from the results.

### Caching and persistence

- Memcached is used as the shared state between the streaming consumer and the REST API.
- Current rates are temporary and do not require persistent storage.
- Current cache entries expire after 60 seconds, while the actual 30-second activity condition is validated on every API request.
- Historical rates are stored in both Memcached and persistent JSON files to prevent data loss following a cache restart or eviction.
- One historical file is maintained per calendar day, containing at most one reference rate per currency pair.
- Historical files are updated atomically to reduce the risk of file corruption.
- Historical cache entries expire after three days.
- Historical rates for today and yesterday are restored automatically when the consumer starts.
- A separate management command is provided for manual cache restoration.
- Historical files are assumed to reside on persistent storage and are not automatically deleted.

### API and real-time access

- The streaming consumer and Django REST API operate as independent processes.
- Two REST endpoints are provided: one for all active currency pairs and another for a specific currency pair.
- Percentage changes are calculated on demand rather than stored as redundant values.
- Decimal arithmetic is used to preserve financial precision.
- Percentage changes are returned with three decimal places.
- Real-time access is provided through continuously updated cache entries and client-side polling. WebSocket-based server push is outside the scope of this implementation.

### Scalability and limitations

- The implementation assumes a single streaming consumer writer to avoid concurrent cache and file-update conflicts.
- Bulk cache retrieval is used to reduce network overhead when requesting all currency pairs.
- API instances can be scaled independently of the streaming consumer.
- Horizontal scaling of the consumer would require additional concurrency controls and appropriate Kafka partitioning.
- If Memcached loses its contents while the consumer is running, historical rates must be restored manually or by restarting the consumer.
- Historical events must remain available in Kafka until successfully persisted. Events lost before persistence cannot be recovered from the JSON files alone.
