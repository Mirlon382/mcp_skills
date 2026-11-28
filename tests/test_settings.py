"""Settings: defaults, environment overrides, and the JSON-list parsing the docs promise."""

from mcpskills.settings import Settings


def test_defaults_are_safe_to_start_locally() -> None:
    settings = Settings(_env_file=None)

    assert settings.mcp_port == 8000
    assert settings.mcp_name == "Skills"
    assert settings.mcp_transport == "http"
    assert settings.rate_limit_max_requests == 100
    assert settings.allowed_origins == []
    assert settings.skills_dirs == ["skills"]
    assert settings.skills_reload is False
    assert settings.skill_file_max_bytes == 200_000


def test_the_transport_is_read_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("MCP_TRANSPORT", "stdio")

    assert Settings(_env_file=None).mcp_transport == "stdio"


def test_lists_are_read_from_json_environment_values(monkeypatch) -> None:
    monkeypatch.setenv("ALLOWED_HOSTS", '["mcp.example.com"]')
    monkeypatch.setenv("SKILLS_DIRS", '["/srv/skills", "/srv/team-skills"]')
    settings = Settings(_env_file=None)

    assert settings.allowed_hosts == ["mcp.example.com"]
    assert settings.skills_dirs == ["/srv/skills", "/srv/team-skills"]


def test_reload_and_the_file_limit_are_read_from_the_environment(monkeypatch) -> None:
    monkeypatch.setenv("SKILLS_RELOAD", "true")
    monkeypatch.setenv("SKILL_FILE_MAX_BYTES", "1024")

    settings = Settings(_env_file=None)

    assert settings.skills_reload is True
    assert settings.skill_file_max_bytes == 1024


def test_unknown_variables_are_ignored() -> None:
    settings = Settings(_env_file=None, SOMETHING_ELSE="1")

    assert settings.mcp_port == 8000
