# Yure FYI

A prototype Home Assistant custom integration and dashboard card for earthquakes observed in Japan. It connects to `http://api.yure.fyi`, which must implement [API_CONTRACT.md](API_CONTRACT.md); no API service is included in this repository. A local mock is included for client development.

**Not an earthquake early-warning or safety system.** The integration polls at a configurable interval (60 seconds by default), depends on the network and API, and can miss or delay data.

## What it provides

- Select any of the 47 prefectures. A prefecture matches only when the API reports an observation there.
- Optional nationwide sensors for any observed prefecture and for earthquakes whose nationwide maximum observed shindo meets a threshold (default 5).
- New setups default to **Any prefecture** unchecked and **Any large earthquake** checked. Existing saved selections are preserved.
- A timestamp sensor for the latest matching earthquake, with magnitude, epicenter, local shindo, nationwide maximum and event ID as attributes.
- A `yure_fyi_earthquake` Home Assistant event for each matching change after the initial snapshot. Its `change_type` is `created`, `updated`, or `cancelled`; `matched` lists selected prefecture codes and/or `any` and `large`; `earthquake` contains the API record. A change matching several selections produces one bus event, not one per selection. An update that newly qualifies also emits an `updated` event. Cancellations are matched using their supplied final record.
- A custom card showing the latest selected sensor states.

Intensity values `5` and `6` group their lower and upper levels because the fetcher does not preserve that distinction. Existing `5_lower` and `5_upper` thresholds both become `5`, and `6_lower` and `6_upper` become `6`; upper thresholds may therefore match more events than before. Previously saved detailed intensities are grouped in the same way.

The integration loads its first snapshot without firing historical events. Progress and the earthquake records are persisted in Home Assistant storage; a restart resumes from the cursor. A change is saved before its event is fired: a crash in between can lose that automation event. Events during Home Assistant startup may also be missed by automations that are not listening yet. This is not a guaranteed-delivery alert system.

The API must retain the change log long enough to cover downtime. On cursor expiry, polling fails visibly and sensors become unavailable; remove and re-add the integration to take a new baseline, understanding that missed events are not replayed. Removing the integration deletes its stored cursor. The service's snapshot determines how much historical data sensors can show. Earthquake records are retained locally and may grow over time.

An adapter that samples the fetcher database can miss intermediate changes and cannot report cancellations that the fetcher does not record. Check the API service's limitations before relying on its change feed.

## Install

### HACS

1. In Home Assistant, open **HACS**, select the three-dot menu, and choose **Custom repositories**.
2. Add `https://github.com/mayberryjp/yurefyi_integration` with the type **Integration**.
3. Find **Yure FYI** in HACS and download it, then restart Home Assistant.
4. In **Settings → Devices & services → Add integration**, select **Yure FYI** and select prefectures and/or aggregates.
5. Use **Configure** on the integration to change selections or the polling interval (60–3,600 seconds). Deselected entities are removed from the entity registry; selecting them again creates them again.

This is a custom repository, not a default HACS listing. HACS installs from the default branch when there are no releases. Home Assistant 2026.3 or later displays the included integration icon. Installing the integration with HACS does not automatically install the card below.

### Manual installation

Copy `custom_components/yure_fyi` into your Home Assistant configuration directory under `custom_components/yure_fyi`, restart Home Assistant, and complete the integration setup described above.

### Upgrading from Japan Shaking

The rename changes the integration domain, sensor IDs, event type, and dashboard card type. Remove the old integration and its files, install Yure FYI, and configure it again. The new integration takes a fresh snapshot; the old stored cursor and history are not migrated and missed automation events are not replayed. Update dashboard resources, card configurations, entity references, and automations to use the new names shown below.

### Card

Copy `www/yure-fyi-card.js` to the Home Assistant configuration directory as `www/yure-fyi-card.js`, then add `/local/yure-fyi-card.js` as a dashboard resource of type **JavaScript module**. Add a manual dashboard card using your actual entity IDs:

```yaml
type: custom:yure-fyi-card
title: Latest earthquakes
entities:
  - sensor.yure_fyi_tokyo
  - sensor.yure_fyi_any_prefecture
```

The card highlights the most recent matching earthquake and shows the latest state of each configured sensor; different selections may refer to different earthquakes. It links to the Yure FYI atlas and, when an event has a 14-digit JMA ID, to that earthquake's page. An event may not be present in the website's archive. The card is not an earthquake history. Its entity list must be updated if the monitored sensors change. Open `card-preview.html` in a browser to see light and dark examples with sample data.

### Automation example

```yaml
alias: Tokyo earthquake
triggers:
  - trigger: event
    event_type: yure_fyi_earthquake
conditions:
  - condition: template
    value_template: "{{ 'tokyo' in trigger.event.data.matched and trigger.event.data.change_type == 'created' }}"
actions:
  - action: persistent_notification.create
    data:
      title: Earthquake observed in Tokyo
      message: "{{ trigger.event.data.earthquake.epicenter }} ({{ trigger.event.data.earthquake.id }})"
```

## Local mock

Requires Node.js. Start `node mock-api\server.js`. The mock listens on `127.0.0.1:8099` by default; if a test client runs on another machine or in a container, set `HOST` to an appropriate interface and use a reachable address. The integration itself always uses the fixed API URL; the mock is for client tests. **Only expose the mock on a trusted network:** it has no authentication and accepts writes.

With PowerShell, add a test change:

```powershell
$body = @{ type = 'created'; earthquake = @{ id = 'test-1'; revision = 1; occurred_at = '2026-01-01T00:00:00Z'; updated_at = '2026-01-01T00:00:00Z'; epicenter = 'Tokyo Bay'; magnitude = 4.8; max_shindo = '5'; observed_prefectures = @{ tokyo = '5'; chiba = '4' } } } | ConvertTo-Json -Depth 5;
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8099/mock/change' -ContentType 'application/json' -Body $body;
```

The mock keeps everything in memory. Restarting it expires existing cursors, so test clients must take a new snapshot.

## Development

Run `python -m unittest discover -s tests` and `node --test tests\test_card.js`. The Python tests require `aiohttp` and `voluptuous` and use minimal Home Assistant doubles; they do not replace testing inside an actual Home Assistant installation.
