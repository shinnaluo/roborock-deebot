"""Global fixtures for Roborock integration."""
from unittest.mock import patch

import pytest

from .mock_data import PROP

try:  # dev-only dependency: pure unit tests must still run without it
    from pytest_homeassistant_custom_component.plugins import (
        enable_custom_integrations,  # noqa: F401
    )
except ImportError:  # pragma: no cover
    enable_custom_integrations = None


# This fixture enables loading custom integrations in all tests.
# Remove to enable selective use of this fixture
if enable_custom_integrations is not None:

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations):
        """Enable custom integration loading."""
        yield


@pytest.fixture(name="bypass_api_fixture")
def bypass_api_fixture():
    """Skip calls to the API."""
    with  patch(
        "roborock.cloud_api.mqtt"
    ), patch(
            "roborock.cloud_api.RoborockMqttClient.async_connect"
    ), patch(
        "roborock.cloud_api.RoborockMqttClient.async_disconnect", return_value=PROP
    ), patch(
        "roborock.cloud_api.RoborockMqttClient.sync_disconnect", return_value=PROP
    ), patch(
        "roborock.cloud_api.RoborockMqttClient.send_command"
    ), patch(
        "roborock.cloud_api.RoborockMqttClient.get_prop", return_value=PROP
    ), patch(
        "roborock.local_api.RoborockLocalClient.async_connect"
    ), patch(
        "roborock.local_api.RoborockLocalClient.async_disconnect"
    ), patch(
        "roborock.local_api.RoborockLocalClient.sync_disconnect"
    ), patch(
        "roborock.local_api.RoborockLocalClient.send_command"
    ), patch(
        "roborock.local_api.RoborockLocalClient.get_prop", return_value=PROP
    ):
        yield
