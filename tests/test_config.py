import pytest

import config


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr(config, "ENV_FILE", path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    return path


def test_file_load_ignores_cwd_and_legacy_disable_flag(env_file, tmp_path, monkeypatch):
    env_file.write_text("GEMINI_API_KEY=synthetic-first\n", encoding="utf-8-sig")
    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    assert config.gemini_api_key() == "synthetic-first"
    # A subsequent Ask picks up the edited file without an environment cache.
    env_file.write_text("GEMINI_API_KEY=synthetic-second\n", encoding="utf-8")
    assert config.gemini_api_key() == "synthetic-second"


def test_nonempty_process_value_takes_precedence(env_file, monkeypatch):
    env_file.write_text("GEMINI_API_KEY=synthetic-file\n")
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-process")
    assert config.gemini_api_key() == "synthetic-process"
    monkeypatch.setenv("GEMINI_API_KEY", " ")
    assert config.gemini_api_key() == "synthetic-file"


@pytest.mark.parametrize("content", [None, "", "GEMINI_API_KEY=\n", "OTHER=value\n"])
def test_missing_or_empty_key_reports_configuration_error(env_file, content):
    if content is not None:
        env_file.write_text(content)
    with pytest.raises(ValueError, match="missing or empty"):
        config.gemini_api_key()


def test_other_provider_does_not_authenticate_gemini(env_file):
    env_file.write_text("GOOGLE_GENAI_API_KEY=synthetic-other-provider\n")
    with pytest.raises(ValueError, match="GEMINI_API_KEY is missing"):
        config.gemini_api_key()


def test_model_default_and_overrides(env_file, monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert config.gemini_model() == config.DEFAULT_GEMINI_MODEL
    env_file.write_text("GEMINI_MODEL=synthetic-model\n")
    assert config.gemini_model() == "synthetic-model"
    monkeypatch.setenv("GEMINI_MODEL", "synthetic-process-model")
    assert config.gemini_model() == "synthetic-process-model"
