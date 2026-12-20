"""DataUpdateCoordinator for eTilbudsavis."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    API_AV,
    API_BASE,
    API_CATALOGS,
    API_LOCALE,
    CATALOG_MAX_PAGES,
    CATALOG_RADIUS,
    CATALOG_TYPES,
    CONF_CANS_ONLY,
    CONF_CATALOGS,
    CONF_MAX_OFFERS,
    CONF_PRICE_PER_KG,
    CONF_PRICE_PER_LITER,
    CONF_RADIUS,
    CONF_SEARCH_TERMS,
    CONF_STORES,
    DEFAULT_LIMIT,
    DEFAULT_RADIUS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    RETRY_INTERVAL,
    STORE_ALIASES,
)

_LOGGER = logging.getLogger(__name__)

CAN_KEYWORDS = ["dåse", "dåser", "can", "cans"]
UNIT_TO_LITER = {"cl": 0.01, "ml": 0.001, "l": 1.0, "dl": 0.1}
UNIT_TO_KG = {"g": 0.001, "kg": 1.0, "hg": 0.1}


def _normalize_store(name: str) -> str:
    """Normalize a store name so "Rema1000" matches the API's "REMA 1000"."""
    key = re.sub(r"[^0-9a-zæøå]", "", name.lower())
    return STORE_ALIASES.get(key, key)


def _extract_liter(offer: dict) -> float | None:
    """Try to extract total liters from quantity fields."""
    q = offer.get("quantity", {})
    if not q:
        return None
    size = (q.get("size") or {}).get("from", 0)
    pieces = (q.get("pieces") or {}).get("from", 1)
    unit = ((q.get("unit") or {}).get("symbol") or "").lower()
    factor = UNIT_TO_LITER.get(unit)
    if factor and size and pieces:
        return size * pieces * factor
    return None


def _extract_kg(offer: dict) -> float | None:
    """Try to extract total kilograms from quantity fields."""
    q = offer.get("quantity", {})
    if not q:
        return None
    size = (q.get("size") or {}).get("from", 0)
    pieces = (q.get("pieces") or {}).get("from", 1)
    unit = ((q.get("unit") or {}).get("symbol") or "").lower()
    factor = UNIT_TO_KG.get(unit)
    if factor and size and pieces:
        return size * pieces * factor
    return None


def _parse_offers(
    raw: list,
    stores: list,
    cans_only: bool,
    price_per_liter: bool,
    price_per_kg: bool,
) -> list:
    """Filter and format all matching offers from an API response."""
    stores_norm = {_normalize_store(s) for s in stores} if stores else set()
    results = []

    for offer in raw:
        branding = offer.get("branding") or {}
        store_name = branding.get("name", "")

        if stores_norm and _normalize_store(store_name) not in stores_norm:
            continue

        if cans_only:
            heading = (offer.get("heading") or "").lower()
            desc = (offer.get("description") or "").lower()
            combined = heading + " " + desc
            if not any(kw in combined for kw in CAN_KEYWORDS):
                continue

        pricing = offer.get("pricing") or {}
        price = pricing.get("price")
        if not price:
            continue

        entry = {
            "store": store_name,
            "heading": offer.get("heading", ""),
            "description": offer.get("description", ""),
            "price": round(float(price), 2),
            "currency": pricing.get("currency", "DKK"),
            "run_from": offer.get("run_from", ""),
            "run_till": offer.get("run_till", ""),
            "catalog_page": offer.get("catalog_page"),
        }

        if price_per_liter:
            liters = _extract_liter(offer)
            if liters and liters > 0:
                entry["price_per_liter"] = round(float(price) / liters, 2)
                entry["total_liters"] = round(liters, 2)

        if price_per_kg:
            kg = _extract_kg(offer)
            if kg and kg > 0:
                entry["price_per_kg"] = round(float(price) / kg, 2)
                entry["total_kg"] = round(kg, 2)

        results.append(entry)

    return results


def _best_offer(offers: list) -> dict | None:
    """Pick the cheapest offer, comparing like with like.

    Price per liter or per kg is used when at least half of the offers have it,
    whichever unit more offers share (liter on a tie). Offers without that unit
    are not compared. Otherwise the plain price decides, so a few offers with a
    unit price cannot hide all the others.
    """
    if not offers:
        return None
    liter = [o for o in offers if o.get("price_per_liter") is not None]
    kg = [o for o in offers if o.get("price_per_kg") is not None]
    unit_key, pool = (
        ("price_per_liter", liter) if len(liter) >= len(kg) else ("price_per_kg", kg)
    )
    if pool and len(pool) * 2 >= len(offers):
        return min(pool, key=lambda o: o[unit_key])
    return min(offers, key=lambda o: o["price"])


async def _get_json(session: aiohttp.ClientSession, url: str, params: dict) -> list:
    """GET a JSON list from the API."""
    try:
        async with session.get(
            url, params=params, timeout=aiohttp.ClientTimeout(total=15)
        ) as resp:
            if resp.status != 200:
                raise UpdateFailed(f"API returned {resp.status}")
            return await resp.json()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise UpdateFailed(f"Request failed: {err}") from err


async def fetch_catalogs(
    session: aiohttp.ClientSession, lat: float, lon: float, radius: int
) -> list:
    """Fetch current and upcoming catalogs near a location, all pages."""
    params = {
        "r_lat": lat,
        "r_lng": lon,
        "r_radius": radius,
        "r_locale": API_LOCALE,
        "api_av": API_AV,
        "limit": DEFAULT_LIMIT,
    }
    catalogs: list = []
    for kind in CATALOG_TYPES:
        for page in range(CATALOG_MAX_PAGES):
            batch = await _get_json(
                session,
                API_CATALOGS,
                {**params, "types": kind, "offset": page * DEFAULT_LIMIT},
            )
            catalogs += batch
            if len(batch) < DEFAULT_LIMIT:
                break
    return catalogs


def _parse_catalogs(raw: list, stores: list) -> dict[str, list]:
    """Group catalogs by watched store, newest publication first."""
    wanted = {_normalize_store(s): s for s in stores}
    results: dict[str, list] = {s: [] for s in stores}

    for catalog in raw:
        store_name = (catalog.get("branding") or {}).get("name", "")
        store = wanted.get(_normalize_store(store_name))
        if store is None:
            continue
        images = catalog.get("images") or {}
        results[store].append(
            {
                "label": (catalog.get("label") or "").strip(),
                "published": catalog.get("publish", ""),
                "run_from": catalog.get("run_from", ""),
                "run_till": catalog.get("run_till", ""),
                "page_count": catalog.get("page_count"),
                "offer_count": catalog.get("offer_count"),
                "pdf_url": catalog.get("pdf_url"),
                "image": images.get("view"),
            }
        )

    for catalogs in results.values():
        catalogs.sort(key=lambda c: c["published"], reverse=True)
    return results


def parse_api_datetime(value: str) -> datetime | None:
    """Parse API timestamps like 2026-10-24T22:00:00+0000."""
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S%z")
    except (TypeError, ValueError):
        return None


class EtilbudsavisCoordinator(DataUpdateCoordinator):
    """Coordinator to fetch all search term offers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize."""
        self.entry = entry
        self.names: dict[str, str] = {}
        lat = hass.config.latitude
        lon = hass.config.longitude

        options = {**entry.data, **entry.options}
        self.search_terms: list[str] = options.get(CONF_SEARCH_TERMS, [])
        self.radius: int = options.get(CONF_RADIUS, DEFAULT_RADIUS)
        self.stores: list[str] = options.get(CONF_STORES, [])
        self.cans_only: bool = options.get(CONF_CANS_ONLY, False)
        self.price_per_liter: bool = options.get(CONF_PRICE_PER_LITER, False)
        self.price_per_kg: bool = options.get(CONF_PRICE_PER_KG, False)
        self.max_offers: int = options.get(CONF_MAX_OFFERS, 5)
        self.catalog_stores: list[str] = options.get(CONF_CATALOGS, [])
        self._lat = lat
        self._lon = lon

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _async_update_data(self) -> dict:
        """Fetch offers for all search terms and catalogs for watched stores.

        A search that fails is left out, so its sensor turns unavailable instead
        of showing 0 offers. Catalogs keep their last known value.
        """
        results: dict[str, list] = {}
        best: dict[str, dict] = {}
        catalogs: dict[str, list] = {s: [] for s in self.catalog_stores}
        attempts = len(self.search_terms) + (1 if self.catalog_stores else 0)
        failures = 0
        async with aiohttp.ClientSession() as session:
            tasks = [self._fetch_term(session, term) for term in self.search_terms]
            fetched = await asyncio.gather(*tasks, return_exceptions=True)
            if self.catalog_stores:
                try:
                    raw = await fetch_catalogs(
                        session, self._lat, self._lon, CATALOG_RADIUS
                    )
                    catalogs = _parse_catalogs(raw, self.catalog_stores)
                except UpdateFailed as err:
                    failures += 1
                    _LOGGER.warning("Failed to fetch catalogs: %s", err)
                    if self.data:
                        # Keep the last known catalogs so a transient error
                        # does not flip the sensors to unknown
                        catalogs = self.data["catalogs"]

        for term, data in zip(self.search_terms, fetched, strict=True):
            if isinstance(data, Exception):
                failures += 1
                _LOGGER.warning("Failed to fetch offers for '%s': %s", term, data)
                continue
            offers = _parse_offers(
                data,
                self.stores,
                self.cans_only,
                self.price_per_liter,
                self.price_per_kg,
            )
            results[term] = offers[: self.max_offers]
            if offers:
                best[term] = _best_offer(offers)

        if failures and failures == attempts and not self.data:
            raise UpdateFailed("Could not reach eTilbudsavis")

        # Try again soon after a failure instead of waiting a full interval
        self.update_interval = timedelta(
            seconds=RETRY_INTERVAL if failures else DEFAULT_SCAN_INTERVAL
        )
        return {"offers": results, "best": best, "catalogs": catalogs}

    async def _fetch_term(self, session: aiohttp.ClientSession, term: str) -> list:
        """Fetch offers for a single search term."""
        params = {
            "r_lat": self._lat,
            "r_lng": self._lon,
            "r_radius": self.radius,
            "r_locale": API_LOCALE,
            "api_av": API_AV,
            "query": term,
            "offset": 0,
            "limit": DEFAULT_LIMIT,
        }
        return await _get_json(session, API_BASE, params)
