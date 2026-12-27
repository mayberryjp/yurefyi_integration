# Yure FYI API contract, v1 (prototype)

The integration requires the endpoints below under the configured base URL. Responses are UTF-8 JSON. This contract is proposed; no production service is included.

## Earthquake record

```json
{
  "id": "quake-123",
  "revision": 2,
  "occurred_at": "2026-12-27T06:42:00Z",
  "updated_at": "2026-12-27T06:45:00Z",
  "epicenter": "Tokyo Bay",
  "magnitude": 4.8,
  "max_shindo": "5_lower",
  "observed_prefectures": { "tokyo": "5_lower", "chiba": "4" }
}
```

All fields are required. `id` is a stable nonempty string, and `revision` is a positive integer increasing on every subsequent change for that ID, including cancellation. Times are ISO 8601 with an explicit UTC offset. `epicenter` is a string; `magnitude` is a finite number or null. `max_shindo` is the maximum observed nationwide intensity or null if none is known. Each `observed_prefectures` key is one of the lowercase codes in `custom_components/yure_fyi/const.py`; its value is the highest observed intensity in that prefecture. Missing keys mean no observation was reported. Observations cannot exceed the nationwide maximum.

The ordered intensity values are `0`, `1`, `2`, `3`, `4`, `5_lower`, `5_upper`, `6_lower`, `6_upper`, `7`. They are strings, not decimal values.

## `GET /v1/snapshot`

```json
{ "cursor": "opaque-position", "earthquakes": [] }
```

Return the current records and a nonempty cursor corresponding **atomically** to the snapshot. Include enough history for users' latest-per-prefecture sensors. The snapshot contains no cancelled events. Changes occurring after the snapshot's cursor must be available from the change feed. The integration does not fire notifications for snapshot records.

## `GET /v1/earthquake-changes?after=<cursor>`

```json
{
  "changes": [
    { "type": "created", "earthquake": { "...": "full record" } }
  ],
  "next_cursor": "opaque-next-position",
  "has_more": false
}
```

- Return changes strictly after the cursor, in stable order. Types are `created`, `updated`, `cancelled`. Every change, including cancellation, contains the full record. Cancelled records must contain the final matching observations.
- Cursors are opaque nonempty strings. A page containing changes must advance the cursor. `has_more: true` must advance the cursor even for an empty page. Once caught up, return an empty page with the same cursor and `has_more: false`.
- A cursor must not skip concurrent changes. Retain the log long enough for expected downtime; return HTTP **410 Gone** when the cursor can no longer be replayed. Never reuse a cursor for a different log generation.
- Support `ETag` and `If-None-Match` per exact URL and query. Return **304 Not Modified** only when that request's representation is unchanged. The integration sends a validator only for an unchanged-cursor page. It does not persist ETags across restarts.
- Return explicit HTTP errors for failures. The integration retries on its normal polling schedule; it does not yet implement authentication or `Retry-After`.
- The client processes at most 100 pages per poll and continues at the next poll. It commits cursor and records only after successfully processing the fetched batch. Automation events are emitted after the commit and are therefore not guaranteed after a crash.

Use HTTPS outside a trusted local network. The mock server is a development aid, not a production reference implementation.
