from unittest.mock import patch

import pytest

from tests.helpers import FakeApi


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components."""
    yield


@pytest.fixture
def api():
    fake = FakeApi()
    with patch("custom_components.etilbudsavis.coordinator._get_json", fake):
        yield fake
