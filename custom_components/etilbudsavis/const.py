"""Constants for the eTilbudsavis integration."""

from homeassistant.core import HomeAssistant

DOMAIN = "etilbudsavis"
PLATFORMS = ["sensor"]

API_BASE = "https://api.etilbudsavis.dk/v2/offers/search"
API_CATALOGS = "https://api.etilbudsavis.dk/v2/catalogs"
API_LOCALE = "da_DK"
API_AV = "0.3.0"

DEFAULT_RADIUS = 25000
DEFAULT_SCAN_INTERVAL = 21600  # 6 hours
RETRY_INTERVAL = 900  # 15 minutes, used after a failed update
DEFAULT_LIMIT = 100  # API maximum per request
CATALOG_MAX_PAGES = 5
# Catalogs are fetched nationwide so stores far from home (border shops) work
CATALOG_RADIUS = 500000
# "paged" = printed-style catalogs, "incito" = digital catalogs (e.g. Biltema, BAUHAUS)
CATALOG_TYPES = ["paged", "incito"]

CONF_SEARCH_TERMS = "search_terms"
CONF_RADIUS = "radius"
CONF_STORES = "stores"
CONF_CANS_ONLY = "cans_only"
CONF_PRICE_PER_LITER = "price_per_liter"
CONF_PRICE_PER_KG = "price_per_kg"
CONF_MAX_OFFERS = "max_offers"
CONF_CATALOGS = "catalogs"
CONF_FEATURES = "features"
FEATURE_SEARCH = "search"
CONF_LANGUAGE = "language"
LANGUAGES = {"en": "English", "da": "Dansk"}
# Entries made before the language choice existed have Danish names
LEGACY_LANGUAGE = "da"
FEATURE_CATALOGS = "catalogs"

ALL_STORES = [
    "Bilka",
    "Coop 365",
    "Fakta",
    "Føtex",
    "Kvickly",
    "Lidl",
    "Meny",
    "Netto",
    "Rema1000",
    "Spar",
    "SuperBrugsen",
]

# Store names as users type them, mapped to the API's branding name
STORE_ALIASES = {
    "coop365": "365discount",
    "fakta": "365discount",  # Fakta was renamed Coop 365
}


def default_language(hass: HomeAssistant) -> str:
    """Use the language of Home Assistant when it is supported, otherwise English."""
    language = hass.config.language.split("-")[0]
    return language if language in LANGUAGES else "en"
