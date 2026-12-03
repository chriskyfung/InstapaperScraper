import logging
from importlib import import_module
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from instapaper_scraper import cli
from instapaper_scraper.cli.main import EXIT_KEYBOARD_INTERRUPTED
from instapaper_scraper.exceptions import SessionLogoutError

cli_main_module = import_module("instapaper_scraper.cli.main")


@pytest.fixture
def mock_auth(monkeypatch):
    """Fixture to mock the InstapaperAuthenticator.

    Patches all modules that instantiate InstapaperAuthenticator:
    scrape_command (scrape flow), auth_commands (--logout/--reauth),
    and ui (--dump-session).
    """
    mock = MagicMock()
    monkeypatch.setattr(
        "instapaper_scraper.cli.commands.scrape_command.InstapaperAuthenticator", mock
    )
    monkeypatch.setattr(
        "instapaper_scraper.cli.commands.auth_commands.InstapaperAuthenticator", mock
    )
    monkeypatch.setattr("instapaper_scraper.cli.ui.InstapaperAuthenticator", mock)
    return mock


@pytest.fixture
def mock_client(monkeypatch):
    """Fixture to mock the InstapaperClient."""
    mock = MagicMock()
    monkeypatch.setattr(
        "instapaper_scraper.cli.commands.scrape_command.InstapaperClient", mock
    )
    return mock


@pytest.fixture
def mock_save(monkeypatch):
    """Fixture to mock the save_articles function."""
    mock = MagicMock()
    monkeypatch.setattr(
        "instapaper_scraper.cli.commands.scrape_command.save_articles", mock
    )
    return mock


def test_cli_successful_run(mock_auth, mock_client, mock_save, monkeypatch, caplog):
    """Test a successful run of the CLI with default arguments."""
    mock_auth.return_value.login.return_value = True
    mock_articles = [{"id": "1", "title": "Test", "url": "http://test.com"}]
    mock_client.return_value.get_all_articles.return_value = mock_articles
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])
    # Mock CONFIG_DIR and CONFIG_FILENAME to ensure no config file is found
    monkeypatch.setattr(
        "instapaper_scraper.cli.config.CONFIG_DIR", Path("/non/existent/dir")
    )
    monkeypatch.setattr(
        "instapaper_scraper.cli.config.CONFIG_FILENAME", "non_existent_config.toml"
    )

    with caplog.at_level(logging.INFO), patch("builtins.input", return_value="0"):
        cli.main()

    mock_auth.assert_called_once()
    mock_auth.return_value.login.assert_called_once()
    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )
    mock_save.assert_called_once_with(
        mock_articles,
        "csv",
        "output/bookmarks.csv",
        add_instapaper_url=False,
        add_article_preview=False,
    )
    assert "No configuration file found at any default location." in caplog.text
    assert "Articles scraped and saved successfully." in caplog.text


def test_cli_login_failure(mock_auth, mock_client, mock_save, monkeypatch, capsys):
    """Test that the CLI exits if login fails."""
    mock_auth.return_value.login.return_value = False
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with pytest.raises(SystemExit) as e:
            with patch("builtins.input", return_value="0"):
                cli.main()

    assert e.value.code == 1
    mock_client.return_value.get_all_articles.assert_not_called()
    mock_save.assert_not_called()


@pytest.mark.parametrize("format, expected_ext", [("json", "json"), ("sqlite", "db")])
def test_cli_custom_format(
    mock_auth,
    mock_client,
    mock_save,
    monkeypatch,
    format,
    expected_ext,
):
    """Test the CLI with custom format arguments."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--format", format])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    expected_filename = f"output/bookmarks.{expected_ext}"
    mock_save.assert_called_once_with(
        [],
        format,
        expected_filename,
        add_instapaper_url=False,
        add_article_preview=False,
    )


def test_cli_custom_output_file(mock_auth, mock_client, mock_save, monkeypatch):
    """Test the CLI with a custom output file argument."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    custom_file = "my_special_bookmarks.json"
    monkeypatch.setattr(
        "sys.argv", ["instapaper-scraper", "--format", "json", "-o", custom_file]
    )

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    mock_save.assert_called_once_with(
        [], "json", custom_file, add_instapaper_url=False, add_article_preview=False
    )


def test_cli_custom_auth_files(mock_auth, mock_client, mock_save, monkeypatch):
    """Test that custom session and key files are passed to the authenticator."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    session_file = "my_session.file"
    key_file = "my_key.file"
    monkeypatch.setattr(
        "sys.argv",
        [
            "instapaper-scraper",
            "--session-file",
            session_file,
            "--key-file",
            key_file,
        ],
    )

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    # The authenticator should be called with Path objects
    called_kwargs = mock_auth.call_args[1]
    assert called_kwargs.get("session_file") == Path(session_file)
    assert called_kwargs.get("key_file") == Path(key_file)


def test_cli_custom_credentials(mock_auth, mock_client, mock_save, monkeypatch):
    """Test that custom username and password are passed to the authenticator."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    username = "cli_user"
    password = "cli_password"
    monkeypatch.setattr(
        "sys.argv",
        ["instapaper-scraper", "--username", username, "--password", password],
    )

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    called_kwargs = mock_auth.call_args.kwargs
    assert called_kwargs.get("username") == username
    assert called_kwargs.get("password") == password


def test_cli_password_deprecation_warning(
    mock_auth, mock_client, mock_save, monkeypatch, caplog
):
    """Test that --password produces a deprecation warning."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr(
        "sys.argv",
        ["instapaper-scraper", "--username", "user", "--password", "pass"],
    )

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    assert "--password is deprecated" in caplog.text
    assert "INSTAPAPER_PASSWORD" in caplog.text


def test_cli_with_add_instapaper_url(mock_auth, mock_client, mock_save, monkeypatch):
    """Test that the --add-instapaper-url argument triggers the read URL prefix."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--add-instapaper-url"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    mock_save.assert_called_once_with(
        [],
        "csv",
        "output/bookmarks.csv",
        add_instapaper_url=True,
        add_article_preview=False,
    )


def test_cli_with_limit(mock_auth, mock_client, mock_save, monkeypatch):
    """Test that the --limit argument is passed to the client."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--limit", "5"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=5, folder_info=None, add_article_preview=False
    )


def test_cli_scraper_exception(mock_auth, mock_client, monkeypatch, caplog):
    """Test that the CLI handles exceptions from the scraper client."""
    from instapaper_scraper.exceptions import ApiResponseError

    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.side_effect = ApiResponseError(
        "API error"
    )
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with pytest.raises(SystemExit) as e:
            with patch("builtins.input", return_value="0"):
                cli.main()

    assert e.value.code == 1
    assert "Stopping scraper due to an unrecoverable error: API error" in caplog.text


@pytest.mark.parametrize("version_flag", ["--version", "-v"])
def test_cli_version_flag(monkeypatch, capsys, version_flag):
    """Test that the CLI prints the version and exits."""
    monkeypatch.setattr("instapaper_scraper.cli.args.__version__", "1.0.0")
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", version_flag])

    with pytest.raises(SystemExit) as e:
        cli.main()

    assert e.value.code == 0
    captured = capsys.readouterr()
    assert "instapaper-scraper" in captured.out
    assert "1.0.0" in captured.out


def test_cli_with_config_interactive_selection(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test interactive folder selection with a config file."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    folder_config = {"key": "ml", "id": "12345", "slug": "machine-learning"}
    config = {"folders": [folder_config]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        with patch("builtins.input", return_value="3"):
            cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=folder_config, add_article_preview=False
    )


def test_cli_with_config_folder_argument(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test selecting a folder via the --folder argument."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    folder_config = {"key": "ml", "id": "12345", "slug": "machine-learning"}
    config = {"folders": [folder_config]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--folder", "ml"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=folder_config, add_article_preview=False
    )


def test_cli_with_config_folder_output_preset(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test using the output filename preset from the config."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {
        "folders": [
            {
                "key": "ml",
                "id": "12345",
                "slug": "machine-learning",
                "output_filename": "ml-articles.json",
            },
        ]
    }
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--folder", "ml"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        cli.main()

    mock_save.assert_called_once_with(
        [],
        "csv",
        "ml-articles.json",
        add_instapaper_url=False,
        add_article_preview=False,
    )


def test_cli_folder_none_with_config_output(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test --folder=none with a top-level output_filename in config."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"output_filename": "home.csv"}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--folder", "none"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )
    mock_save.assert_called_once_with(
        [], "csv", "home.csv", add_instapaper_url=False, add_article_preview=False
    )


def test_cli_no_folder_with_config_output(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test non-folder mode with a top-level output_filename in config."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"output_filename": "home.csv", "folders": []}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )
    mock_save.assert_called_once_with(
        [], "csv", "home.csv", add_instapaper_url=False, add_article_preview=False
    )


def test_cli_folder_argument_no_config_exits(
    mock_auth, mock_client, mock_save, monkeypatch, caplog
):
    """Test that CLI exits if --folder is used without a config file."""
    mock_auth.return_value.login.return_value = True
    # Simulate no config loaded
    mock_load_config = MagicMock(return_value=None)
    monkeypatch.setattr(
        "instapaper_scraper.cli.commands.scrape_command.load_config", mock_load_config
    )
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--folder", "some-folder"])

    with caplog.at_level(logging.ERROR), pytest.raises(SystemExit) as e:
        cli.main()

    assert e.value.code == 1
    assert (
        "Configuration file not found or failed to load. The --folder option requires a configuration file for custom folders."
        in caplog.text
    )
    mock_auth.assert_called_once()
    mock_auth.return_value.login.assert_called_once()
    mock_client.assert_not_called()
    mock_save.assert_not_called()


def test_resolve_path_with_arg():
    """Test _resolve_path when an argument path is provided."""
    arg_path = "/tmp/custom_path"
    result = cli.config._resolve_path(
        arg_path, "working.file", Path("/home/user/config.file")
    )
    assert result == Path(arg_path)


def test_resolve_path_working_dir_exists(tmp_path, monkeypatch):
    """Test _resolve_path when working directory file exists."""
    working_file = tmp_path / "working.file"
    working_file.write_text("content")

    # Change current working directory to tmp_path
    monkeypatch.chdir(tmp_path)

    result = cli.config._resolve_path(
        None, "working.file", Path("/home/user/config.file")
    )
    assert result == Path("working.file")


def test_resolve_path_default_to_user_dir():
    """Test _resolve_path when no arg and no working dir file exists."""
    user_dir_file = Path("/home/user/config.file")
    result = cli.config._resolve_path(None, "non_existent.file", user_dir_file)
    assert result == user_dir_file


def test_resolve_path_user_dir_path_is_none():
    """Test _resolve_path when user_config_dir_path is None and no other path is found."""
    result = cli.config._resolve_path(None, "non_existent.file", None)
    assert result is None


def test_resolve_path_working_dir_file_does_not_exist(tmp_path, monkeypatch):
    """Test _resolve_path when working directory file does not exist, and it falls back."""
    # Ensure current working directory is tmp_path
    monkeypatch.chdir(tmp_path)
    user_dir_file = Path("/home/user/config.file")
    result = cli.config._resolve_path(None, "non_existent.file", user_dir_file)
    assert result == user_dir_file


def test_load_config_invalid_toml(tmp_path, caplog):
    """Test load_config with an invalid TOML file."""
    invalid_toml = tmp_path / "invalid.toml"
    invalid_toml.write_text("invalid = {")

    with caplog.at_level(logging.ERROR):
        result = cli.config.load_config(str(invalid_toml))

    assert result is None
    assert f"Error decoding TOML file at {invalid_toml}" in caplog.text


def test_load_config_not_found(caplog, monkeypatch):
    """Test load_config when no config file is found."""
    # Mock CONFIG_DIR to point to a non-existent directory to avoid loading ~/.config/...
    monkeypatch.setattr(
        "instapaper_scraper.cli.config.CONFIG_DIR", Path("/non/existent/dir")
    )
    # Also ensure current directory config doesn't exist or isn't used
    monkeypatch.setattr(
        "instapaper_scraper.cli.config.CONFIG_FILENAME", "non_existent_config.toml"
    )

    with caplog.at_level(logging.INFO):
        # Use a path that definitely doesn't exist
        result = cli.config.load_config("/non/existent/path/to/config.toml")

    assert result is None
    assert "No configuration file found at any default location." in caplog.text


def test_load_config_from_args_config_file(tmp_path):
    """Test load_config when a config file is provided via args.config_file."""
    config_content = "[folders]\nkey = 'test'"
    config_file = tmp_path / "custom_config.toml"
    config_file.write_text(config_content)

    result = cli.config.load_config(str(config_file))
    assert result == {"folders": {"key": "test"}}


def test_load_config_empty_toml(tmp_path):
    """Test load_config with an empty but valid TOML file."""
    empty_toml = tmp_path / "empty.toml"
    empty_toml.write_text("")

    result = cli.config.load_config(str(empty_toml))
    assert result == {}


def test_cli_folder_id_not_in_config(mock_auth, mock_client, mock_save, monkeypatch):
    """Test providing a folder ID that is not in the config."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"folders": [{"key": "other", "id": "999"}]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--folder", "12345"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info={"id": "12345"}, add_article_preview=False
    )


def test_cli_interactive_invalid_input(mock_auth, mock_client, mock_save, monkeypatch):
    """Test interactive selection with invalid input (non-integer)."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"folders": [{"key": "ml", "id": "12345"}]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        with patch("builtins.input", return_value="invalid"):
            cli.main()

    # Should default to non-folder mode
    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )


def test_cli_interactive_out_of_range(mock_auth, mock_client, mock_save, monkeypatch):
    """Test interactive selection with out of range integer."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"folders": [{"key": "ml", "id": "12345"}]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        with patch("builtins.input", return_value="5"):
            cli.main()

    # Should default to non-folder mode
    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )


def test_cli_interactive_empty_folder_list(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test interactive selection when the config's folders list is empty."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    config = {"folders": []}  # Empty folders list
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        # input() should not be called as there are no folders to choose from
        cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )
    mock_save.assert_called_once_with(
        [],
        "csv",
        "output/bookmarks.csv",
        add_instapaper_url=False,
        add_article_preview=False,
    )


def test_cli_interactive_select_no_folder(
    mock_auth, mock_client, mock_save, monkeypatch
):
    """Test interactive selection where user chooses '0' for no folder."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    folder_config = {"key": "ml", "id": "12345", "slug": "machine-learning"}
    config = {"folders": [folder_config]}
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value=config,
    ):
        with patch("builtins.input", return_value="0"):  # User selects '0'
            cli.main()

    mock_client.return_value.get_all_articles.assert_called_once_with(
        limit=None, folder_info=None, add_article_preview=False
    )
    mock_save.assert_called_once_with(
        [],
        "csv",
        "output/bookmarks.csv",
        add_instapaper_url=False,
        add_article_preview=False,
    )


def test_cli_with_add_article_preview(mock_auth, mock_client, mock_save, monkeypatch):
    """Test that the --add-article-preview argument is passed to the save function."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--add-article-preview"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            cli.main()

    mock_save.assert_called_once_with(
        [],
        "csv",
        "output/bookmarks.csv",
        add_instapaper_url=False,
        add_article_preview=True,
    )


def test_cli_http_error(mock_auth, mock_client, monkeypatch, caplog):
    """Test that the CLI handles requests.exceptions.RequestException."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.side_effect = (
        requests.exceptions.RequestException("Connection error")
    )
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with pytest.raises(SystemExit) as e:
            cli.main()

    assert e.value.code == 1
    assert (
        "Stopping scraper due to an unrecoverable error: Connection error"
        in caplog.text
    )


def test_cli_unexpected_error(mock_auth, mock_client, monkeypatch, caplog):
    """Test that the CLI handles unexpected exceptions."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.side_effect = Exception("Boom!")
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with pytest.raises(SystemExit) as e:
            cli.main()

    assert e.value.code == 1
    assert "Stopping scraper due to an unrecoverable error: Boom!" in caplog.text


def test_cli_save_articles_exception(
    mock_auth, mock_client, mock_save, monkeypatch, caplog
):
    """Test that a generic exception in save_articles is caught."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = [{"id": "1"}]
    mock_save.side_effect = Exception("Something broke")
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with pytest.raises(SystemExit) as e:
            cli.main()

    assert e.value.code == 1
    assert "An unexpected error occurred during saving: Something broke" in caplog.text


def test_cli_keyboard_interrupt_during_scrape(
    mock_auth, mock_client, mock_save, monkeypatch, caplog, capsys
):
    """Test that Ctrl+C during scraping exits gracefully without a traceback."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.side_effect = KeyboardInterrupt()
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config", return_value={}
    ):
        with patch("builtins.input", return_value="0"):
            with pytest.raises(SystemExit) as excinfo:
                cli.main()

    assert excinfo.value.code == EXIT_KEYBOARD_INTERRUPTED
    captured = capsys.readouterr()
    assert "Interrupted by user" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in caplog.text
    mock_save.assert_not_called()


def test_cli_keyboard_interrupt_during_prompt(
    mock_auth, mock_client, monkeypatch, caplog, capsys
):
    """Test that Ctrl+C during the interactive folder prompt exits gracefully."""
    mock_auth.return_value.login.return_value = True
    mock_client.return_value.get_all_articles.return_value = []
    monkeypatch.setattr("sys.argv", ["instapaper-scraper"])

    with patch(
        "instapaper_scraper.cli.commands.scrape_command.load_config",
        return_value={"folders": [{"key": "my-folder", "id": "123"}]},
    ):
        with patch("builtins.input", side_effect=KeyboardInterrupt()):
            with pytest.raises(SystemExit) as excinfo:
                cli.main()

    assert excinfo.value.code == EXIT_KEYBOARD_INTERRUPTED
    captured = capsys.readouterr()
    assert "Interrupted by user" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in caplog.text
    mock_client.return_value.get_all_articles.assert_not_called()


def test_cli_keyboard_interrupt_during_arg_parsing(
    mock_auth, mock_client, caplog, capsys
):
    """Test that Ctrl+C while parsing CLI arguments exits gracefully."""
    mock_parser = MagicMock()
    mock_parser.parse_args.side_effect = KeyboardInterrupt()
    with patch.object(cli_main_module, "build_parser", return_value=mock_parser):
        with pytest.raises(SystemExit) as excinfo:
            cli.main()

    assert excinfo.value.code == EXIT_KEYBOARD_INTERRUPTED
    captured = capsys.readouterr()
    assert "Interrupted by user" in captured.err
    assert "Traceback" not in captured.err
    assert "Traceback" not in caplog.text
    mock_auth.return_value.login.assert_not_called()
    mock_client.return_value.get_all_articles.assert_not_called()


def test_cli_main_block_execution():
    """Test the 'if __name__ == "__main__":' block exists."""
    import pathlib
    import sys

    main_module = sys.modules.get("instapaper_scraper.cli.main")
    if main_module is None:
        import importlib

        main_module = importlib.import_module("instapaper_scraper.cli.main")

    content = pathlib.Path(main_module.__file__).read_text()
    assert 'if __name__ == "__main__":' in content
    assert "main()" in content


def test_cli_dump_session(mock_auth, monkeypatch, capsys, caplog):
    """--dump-session prints a masked cookie summary and skips scraping."""
    mock_auth.return_value.dump_session.return_value = [
        "pfus=abcd...wxyz (.instapaper.com)"
    ]
    monkeypatch.setattr(
        "sys.argv",
        [
            "instapaper-scraper",
            "--dump-session",
            "--session-file",
            "my_session.file",
            "--key-file",
            "my_key.file",
        ],
    )

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 0  # explicit successful termination

    out = capsys.readouterr().out
    assert "Session file: my_session.file" in out
    assert "pfus=abcd...wxyz (.instapaper.com)" in out
    # The authenticator was constructed with the resolved paths.
    called_kwargs = mock_auth.call_args[1]
    assert called_kwargs.get("session_file") == Path("my_session.file")
    assert called_kwargs.get("key_file") == Path("my_key.file")
    # dump_session was called and no scraping happened (no save_articles).
    mock_auth.return_value.dump_session.assert_called_once()


def test_cli_logout(mock_auth, monkeypatch, capsys):
    """--logout deletes the stored session file and exits without scraping."""
    monkeypatch.setattr(
        "sys.argv",
        [
            "instapaper-scraper",
            "--logout",
            "--session-file",
            "my_session.file",
            "--key-file",
            "my_key.file",
        ],
    )

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 0

    called_kwargs = mock_auth.call_args[1]
    assert called_kwargs.get("session_file") == Path("my_session.file")
    assert called_kwargs.get("key_file") == Path("my_key.file")
    mock_auth.return_value.logout.assert_called_once_with(purge_key=False)
    mock_auth.return_value.login.assert_not_called()
    mock_auth.return_value.dump_session.assert_not_called()


def test_cli_logout_with_purge_key(mock_auth, monkeypatch):
    """--logout --purge-key also deletes the session key file."""
    monkeypatch.setattr(
        "sys.argv",
        [
            "instapaper-scraper",
            "--logout",
            "--purge-key",
            "--session-file",
            "my_session.file",
            "--key-file",
            "my_key.file",
        ],
    )

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 0
    mock_auth.return_value.logout.assert_called_once_with(purge_key=True)


def test_cli_reauth_success(mock_auth, monkeypatch):
    """--reauth force-logs in and exits 0 without a normal login or scrape."""
    mock_auth.return_value.force_login.return_value = True
    monkeypatch.setattr(
        "sys.argv",
        ["instapaper-scraper", "--reauth", "--username", "u", "--password", "p"],
    )

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 0
    mock_auth.return_value.force_login.assert_called_once()
    mock_auth.return_value.login.assert_not_called()


def test_cli_reauth_failure(mock_auth, monkeypatch, caplog):
    """--reauth exits with code 1 when the fresh login fails."""
    mock_auth.return_value.force_login.return_value = False
    monkeypatch.setattr(
        "sys.argv",
        ["instapaper-scraper", "--reauth", "--username", "u", "--password", "p"],
    )

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 1
    assert "Re-authentication failed" in caplog.text


def test_cli_reauth_with_purge_key_warns(mock_auth, monkeypatch, caplog):
    """--purge-key with --reauth warns it has no effect but still reauths."""
    mock_auth.return_value.force_login.return_value = True
    monkeypatch.setattr(
        "sys.argv",
        [
            "instapaper-scraper",
            "--reauth",
            "--purge-key",
            "--username",
            "u",
            "--password",
            "p",
        ],
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(SystemExit) as excinfo:
            cli.main()
    assert excinfo.value.code == 0
    assert "has no effect with --reauth" in caplog.text
    mock_auth.return_value.force_login.assert_called_once()


def test_cli_logout_failure_exits_nonzero(mock_auth, monkeypatch, caplog):
    """--logout exits with code 1 when the session file cannot be deleted."""
    mock_auth.return_value.logout.side_effect = SessionLogoutError(
        "Failed to remove stored session file /x: Permission denied"
    )
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--logout"])

    with caplog.at_level(logging.ERROR):
        with pytest.raises(SystemExit) as excinfo:
            cli.main()
    assert excinfo.value.code == 1
    assert "Failed to remove stored session file" in caplog.text


def test_cli_reauth_non_tty_without_credentials_fails_fast(
    mock_auth, monkeypatch, caplog
):
    """--reauth without credentials in a non-TTY context exits 1 instead of
    hanging on an interactive prompt."""
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--reauth"])

    with caplog.at_level(logging.ERROR):
        with pytest.raises(SystemExit) as excinfo:
            cli.main()
    assert excinfo.value.code == 1
    assert "requires credentials" in caplog.text
    mock_auth.return_value.force_login.assert_not_called()


def test_cli_reauth_non_tty_with_env_vars_succeeds(mock_auth, monkeypatch, caplog):
    """--reauth with INSTAPAPER_* env vars succeeds in a non-TTY context."""
    mock_auth.return_value.force_login.return_value = True
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setenv("INSTAPAPER_USERNAME", "env_user")
    monkeypatch.setenv("INSTAPAPER_PASSWORD", "env_pass")
    monkeypatch.setattr(
        "sys.argv",
        ["instapaper-scraper", "--reauth"],
    )

    with caplog.at_level(logging.INFO):
        with pytest.raises(SystemExit) as excinfo:
            cli.main()

    assert excinfo.value.code == 0
    mock_auth.return_value.force_login.assert_called_once()
    mock_auth.return_value.login.assert_not_called()


def test_cli_logout_and_reauth_mutually_exclusive(mock_auth, monkeypatch, caplog):
    """--logout and --reauth cannot be combined."""
    monkeypatch.setattr("sys.argv", ["instapaper-scraper", "--logout", "--reauth"])

    with pytest.raises(SystemExit) as excinfo:
        cli.main()
    assert excinfo.value.code == 1
    assert "mutually exclusive" in caplog.text
    mock_auth.assert_not_called()
