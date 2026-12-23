# Buy Me a Pie for Home Assistant

A Home Assistant custom integration for the [Buy Me a Pie](https://buymeapie.com) shopping list service. Syncs your shopping lists as todo entities with a custom Lovelace card featuring autocomplete from your item history.

## Features

- **Todo entities** for each Buy Me a Pie shopping list (Shopping list, Krea, Amazon, etc.)
- **Custom Lovelace card** with autocomplete from your 2000+ item history
- **Quantity parsing** matching the real app: `Mælk 2 l`, `Bread: 1 loaf`, or add multiple items with `Milk, Eggs, Bread`
- **Category colors** from Buy Me a Pie (29 color groups) shown in autocomplete suggestions
- **Voice control** via Home Assistant Assist: "Add milk to shopping list"
- **Optimistic UI** - items toggle and delete instantly
- Supports **light mode, dark mode**, and custom theme colors
- Optional **custom API endpoint** for self-hosted or mock servers

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace (recommended)

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=poulpreben&repository=ha-buymeapie&category=integration)

1. Select the button above to open this repository in **Settings** > **Marketplace**
2. Confirm adding it as a custom repository, if asked
3. Select **Install**

The Marketplace is built into Home Assistant 2026.11 and newer. On older versions, add this repository to HACS as a custom repository of type **Integration**.

### Manual

1. Copy `custom_components/buymeapie/` to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

<!-- ha-marketplace:exclude-end -->
## Removal

1. Go to **Settings** > **Devices & Services**
2. Click the **Buy Me a Pie** integration card
3. Click the three-dot menu on the account entry and choose **Delete**
4. (Marketplace) Open **Settings** > **Marketplace** > **Buy Me a Pie** and uninstall it
5. (Manual) Delete `custom_components/buymeapie/` from your `config/` directory
6. Remove any `custom:buymeapie-card` entries from your dashboards
7. Restart Home Assistant

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=buymeapie)

1. Go to **Settings** > **Devices & Services** > **Add Integration**
2. Search for **Buy Me a Pie**
3. Fill in the form:

| Field | Description |
|---|---|
| Login | The login you use in the Buy Me a Pie app. |
| PIN | The 4-digit PIN you use in the app. |
| API URL (advanced) | Leave as is, unless you run a self-hosted or mock server. |

Repeat this for each account you want to add. To change the PIN or API URL later, choose **Reconfigure** in the account's three-dot menu. If Buy Me a Pie rejects your PIN, Home Assistant asks you to sign in again.

## What you get

Each account becomes a service with one to-do entity per shopping list. Lists you create or delete in the app appear in and disappear from Home Assistant by themselves. Items can be added, renamed, checked off, given an amount (the to-do description) and deleted. New items reuse the category they had last time.

### Data updates

The account is polled every 30 seconds. Changes made in Home Assistant are sent right away, followed by a refresh.

### Example: get the list when you arrive at the shop

```yaml
triggers:
  - trigger: zone
    entity_id: person.anna
    zone: zone.supermarket
    event: enter
actions:
  - action: todo.get_items
    target:
      entity_id: todo.shopping_list
    data:
      status: needs_action
    response_variable: list
  - action: notify.mobile_app_phone
    data:
      title: Shopping list
      message: "{{ list['todo.shopping_list']['items'] | map(attribute='summary') | join(', ') }}"
```

### Example: restock automatically

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.dishwasher_tablets
    below: 5
actions:
  - action: todo.add_item
    target:
      entity_id: todo.shopping_list
    data:
      item: Dishwasher tablets
      description: 1 pk
```

### Known limitations

- The Buy Me a Pie API is unofficial and may change without notice.
- Changes made in the app take up to 30 seconds to show up.
- Items can't be reordered or given a due date, as Buy Me a Pie supports neither.
- With several accounts, the card's autocomplete and category colors come from the first account.
- A list renamed in the app keeps its old name until the integration is reloaded.

### Troubleshooting

- **The lists are unavailable:** Home Assistant can't reach Buy Me a Pie. The reason is in **Settings** > **System** > **Logs**, and the lists recover by themselves.
- **"Invalid login or PIN":** check that you can sign in to the app with the same login and PIN.
- **The card is missing or outdated after an update:** restart Home Assistant and reload the page without cache.
- **Reporting an issue:** attach the file from **Download diagnostics** in the account's three-dot menu. It holds no credentials, list names or items.

## Lovelace Card

The card is automatically registered. Add it to any dashboard:

### Via UI
- Edit dashboard > Add Card > search "Buy Me a Pie"

### Via YAML
```yaml
type: custom:buymeapie-card
entity: todo.shopping_list
show_completed: true
```

### Card features
- **Autocomplete** - type to search your item history with category color dots and usage counts
- **Quantity support** - type `Mælk 2 l` or `Bread: 1 loaf` to set amounts
- **Multi-add** - type `Milk, Eggs, Bread` to add three items at once
- **Click to toggle** - click the checkbox to check/uncheck an item
- **Fast entry** - keep typing while earlier items are still being saved
- **Hover to delete** - hover over an item to reveal the delete button

## Development

### Prerequisites

- [Podman](https://podman.io/) (or Docker)
- [uv](https://docs.astral.sh/uv/)

### Quick start

```bash
# Dump your real Buy Me a Pie account data (optional, for realistic mock data)
uv run dump_account.py

# Start mock API + Home Assistant
podman compose up -d --build

# Home Assistant: http://localhost:8123
# Mock API: http://localhost:8080
```

### Mock API

The mock API server (`mock_server/`) implements the full Buy Me a Pie API with:
- Basic Auth (any login + 4-digit PIN)
- Seed data from `bmap_dump.json` (if present) or minimal fallback
- Soft-delete with item revival on re-add
- Autocomplete dictionary (unique items)

### Running tests

```bash
# Integration: tests with coverage, types and linting
uv run pytest
uv run mypy
uv run ruff check custom_components tests

# Card, without Home Assistant
npm install --no-save @playwright/test
npx playwright install chromium
npx playwright test --config tests/e2e/playwright.config.js typing

# Card, against the podman setup above
npx playwright test --config tests/e2e/playwright.config.js buymeapie-card
```

## API

The integration uses the unofficial Buy Me a Pie API at `https://api.buymeapie.com`. See `openapi.json` for the full specification (reverse-engineered from the web app).

## License

MIT
