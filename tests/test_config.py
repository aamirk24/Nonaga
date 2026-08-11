import pytest

from server.config import load_settings


def test_server_settings_use_safe_local_defaults():
    settings = load_settings({})

    assert settings.host == "127.0.0.1"
    assert settings.port == 5000
    assert settings.debug is False
    assert settings.cors_allowed_origins == (
        "http://127.0.0.1:5000",
        "http://localhost:5000",
    )


def test_server_settings_accept_explicit_overrides():
    settings = load_settings(
        {
            "NONAGA_HOST": "0.0.0.0",
            "NONAGA_PORT": "8000",
            "NONAGA_DEBUG": "true",
            "NONAGA_CORS_ALLOWED_ORIGINS": "https://game.example, https://admin.example",
        }
    )

    assert settings.host == "0.0.0.0"
    assert settings.port == 8000
    assert settings.debug is True
    assert settings.cors_allowed_origins == (
        "https://game.example",
        "https://admin.example",
    )


@pytest.mark.parametrize("value", ["0", "65536", "not-a-port"])
def test_server_settings_reject_invalid_ports(value):
    with pytest.raises(ValueError, match="NONAGA_PORT"):
        load_settings({"NONAGA_PORT": value})


def test_server_settings_reject_invalid_debug_value():
    with pytest.raises(ValueError, match="NONAGA_DEBUG"):
        load_settings({"NONAGA_DEBUG": "sometimes"})
