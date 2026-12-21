<p align="center">
  <img src="custom_components/etilbudsavis/brand/icon.png" alt="eTilbudsavis" width="120" />
</p>

<h1 align="center">eTilbudsavis</h1>

<p align="center">
  Track weekly offers from eTilbudsavis.dk for products you care about — one sensor per search term, updated every 6 hours.
</p>

<p align="center">
  <a href="https://github.com/hacs/integration">
    <img src="https://img.shields.io/badge/HACS-Custom-orange.svg" alt="HACS Custom" />
  </a>
  <a href="https://github.com/macokay/hacs-etilbudsavis/releases">
    <img src="https://img.shields.io/github/v/release/macokay/hacs-etilbudsavis" alt="GitHub release" />
  </a>
  <a href="https://github.com/macokay/hacs-etilbudsavis/blob/main/LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License" />
  </a>
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/macokay">
    <img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-%23FFDD00.svg?logo=buy-me-a-coffee&logoColor=black" alt="Buy Me A Coffee" />
  </a>
</p>

---

## Features

- Search for any product — one sensor per search term
- Filter by specific stores
- The price of the best offer per search term as its own numeric sensor (disabled by default)
- Optional: filter for canned drinks only
- Optional: calculate price per liter (great for beverages)
- Optional: calculate price per kg (great for food items)
- Uses your Home Assistant home location automatically
- Configurable search radius for item search
- Follow search terms, store catalogs, or both — you choose during setup
- Watch catalogs from chosen stores — see when a new catalog is released and when it takes effect
- All settings editable after setup via the Options flow
- Entity names in Danish or English, chosen when you add the integration and changeable later under **Reconfigure**

---

## Requirements

| Requirement | Version / Details |
|---|---|
| Home Assistant | 2024.10 or newer |
| eTilbudsavis.dk | No API key required — uses unofficial public API |

---

## Installation

### Automatic — via HACS

1. Open **HACS** in Home Assistant.
2. Go to **Integrations** → three-dot menu (⋮) → **Custom repositories**.
3. Add `https://github.com/macokay/hacs-etilbudsavis` as **Integration**.
4. Search for **eTilbudsavis** and click **Download**.
5. Restart Home Assistant.

### Manual

1. Download the latest release from [GitHub Releases](https://github.com/macokay/hacs-etilbudsavis/releases).
2. Copy the `custom_components/etilbudsavis` folder to your `config/custom_components/` directory.
3. Restart Home Assistant.

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **eTilbudsavis**.
3. Choose what to follow: **Search for items**, **Store catalogs**, or both, and the language of the entity names (Danish or English, preselected from the language of Home Assistant).
4. Enter the search terms and/or the stores whose catalogs you want to follow:

| Field | Description |
|---|---|
| Search terms | Comma-separated product names (e.g. `pepsi max, faxe kondi, tuborg classic`) |
| Stores for catalogs | Comma-separated stores (e.g. `Netto, Rema1000, Lidl, Biltema`). Each name is checked against eTilbudsavis. Both printed-style and digital catalogs are included, and stores far from home such as border shops work too |

If you only follow catalogs, setup finishes after the store list. The search settings are only asked about when search is selected.

To change the language later, open the integration under **Settings → Devices & services**, choose the three-dot menu (⋮) and **Reconfigure**. The names change, the entity IDs do not. An install made before the language choice existed keeps its Danish names until you change it.

Post-setup options are available via **Configure** on the integration card:

| Option | Description | Default |
|---|---|---|
| Stores | Comma-separated list of stores to include in item search results. Empty = all. Does not affect catalogs | All stores |
| Radius | Search radius in meters from your home location. Applies to item search only; catalogs are fetched for all of Denmark | 25000 |
| Cans only | Only include offers where "dåse/can" appears in the offer text | Off |
| Price per liter | Calculate and expose price per liter where quantity data is available | Off |
| Price per kg | Calculate and expose price per kg where weight data is available | Off |
| Max offers per item | Maximum number of offers to return per search term | 5 |
| Search terms | Comma-separated product names. Empty = none | As entered at setup |
| Watch catalogs | Comma-separated list of stores whose catalogs you want to follow. Empty = none. Every store you add, at setup or under Configure, is checked against eTilbudsavis and rejected if it publishes no catalogs (for example `Biltema` works, `Ikea` does not). | As entered at setup |

**Supported stores:** Bilka, Coop 365, Fakta, Føtex, Kvickly, Lidl, Meny, Netto, Rema1000, Spar, SuperBrugsen

---

## Data

### Entities

| Entity | Type | Description |
|---|---|---|
| `sensor.tilbud_{search_term}` | `int` | Number of active offers found for the search term |
| `sensor.bedste_pris_{search_term}` or `sensor.best_price_{search_term}` | `float` (kr) | Price of the best offer for the search term, chosen as `best_offer`. Disabled by default. The ID follows the language chosen when the sensor was created |
| `sensor.tilbudsavis_{store}` | `timestamp` | When the store's newest catalog was released. Changes when a new catalog comes out, so you can trigger automations on it |

### Attributes

| Attribute | Description |
|---|---|
| `search_term` | The search term used |
| `offers` | List of all offers found (store, heading, price, dates, etc.) |
| `best_offer` | The cheapest offer among **all** matches, not only the listed ones. Offers are compared by price per liter or per kg when at least half of the offers have one (liter on a tie), and offers without that unit price are not compared. Otherwise the plain price decides. It can be an offer that is not in `offers`, because that list is cut to *Max offers per item* |

The best price sensor has `search_term` and the fields of `best_offer`. Its state is always a price in kroner. With price per liter or per kg turned on, the offer is the best value per unit, which is not always the cheapest one: for a broad term such as `kaffe` that keeps a small cheap product from hiding the real offers. To trigger on a unit price instead, use the `price_per_liter` or `price_per_kg` attribute.

**Example automation — notify when coffee is under 30 kr** (turn on price per kg and enable the sensor first):

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.best_price_kaffe
    below: 30
actions:
  - action: notify.notify
    data:
      message: >
        {{ state_attr('sensor.best_price_kaffe', 'heading') }} til
        {{ states('sensor.best_price_kaffe') }} kr i
        {{ state_attr('sensor.best_price_kaffe', 'store') }}
```

**Example `offers` attribute:**

```json
[
  {
    "store": "Netto",
    "heading": "Pepsi Max dåser 24x33 cl",
    "price": 89.0,
    "price_per_liter": 11.24,
    "total_liters": 7.92,
    "run_from": "2024-01-15T00:00:00+01:00",
    "run_till": "2024-01-21T23:59:59+01:00"
  }
]
```

### Catalog attributes

| Attribute | Description |
|---|---|
| `store` | The store as you entered it |
| `latest` | The newest catalog |
| `upcoming` | Catalogs that are released but not yet valid |
| `catalogs` | All current and upcoming catalogs, newest first |

Each catalog has `label`, `published`, `run_from`, `run_till`, `page_count`, `offer_count`, `pdf_url` and `image` (cover page). Digital catalogs (for example Biltema and BAUHAUS) have no `page_count` or `pdf_url`. Some stores publish several variants at once, such as a national and a local one, and the sensor follows whichever was published last.

**Example automation — notify when a new catalog is out:**

```yaml
triggers:
  - trigger: state
    entity_id: sensor.tilbudsavis_rema1000
conditions:
  - condition: template
    value_template: >
      {{ trigger.from_state.state not in ['unknown', 'unavailable']
         and trigger.to_state.state not in ['unknown', 'unavailable'] }}
actions:
  - action: notify.notify
    data:
      message: >
        Ny avis fra {{ state_attr('sensor.tilbudsavis_rema1000', 'store') }}:
        {{ state_attr('sensor.tilbudsavis_rema1000', 'latest').label }},
        gælder fra {{ as_timestamp(state_attr('sensor.tilbudsavis_rema1000', 'latest').run_from) | timestamp_custom('%d/%m') }}
```

### Update interval

Data is fetched every 6 hours. If an update fails, it is retried after 15 minutes and goes back to 6 hours once it works.

---

## Updating

**Via HACS:** HACS will notify you when an update is available. Click **Update** on the integration card.

**Manual:** Replace the `custom_components/etilbudsavis` folder with the new version and restart Home Assistant.

---

## Known Limitations

- The eTilbudsavis API is unofficial and undocumented — it may change without notice
- Price per liter and price per kg require quantity data in the offer text — not always available
- The best price is picked among everything that matches the search term, and a broad term such as `kaffe` also matches products like iced coffee. Without price per liter or per kg it is simply the cheapest match. Use a narrower term or a store filter
- Offers are only shown if currently active in your configured search area
- Catalogs are fetched for all of Denmark, so a chain with regional catalogs can have several current variants and the sensor follows whichever was published last
- New catalogs are picked up on the next 6-hour update, so a notification can arrive up to 6 hours after release
- If a search fails, its sensor is `unavailable` until the next successful update, instead of showing 0 offers. Other searches are not affected. An automation that triggers on any state change of the sensor will fire on this, so add `not_to: unavailable` (or a condition) if that is unwanted
- If a catalog update fails, the sensors keep their last known value until the next successful update
- If every request fails when Home Assistant starts, the integration is retried automatically until eTilbudsavis answers

---

## Credits

- [eTilbudsavis.dk](https://etilbudsavis.dk) — Danish offer aggregator (unofficial API)

---

## License

&copy; 2026 Mac O Kay. Licensed under the MIT License. See [LICENSE](LICENSE) for details.
