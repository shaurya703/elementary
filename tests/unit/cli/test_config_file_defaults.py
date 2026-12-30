from unittest import mock

import pytest
from click.testing import CliRunner

from elementary.config.config import Config
from elementary.monitor.cli import monitor


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path))
    monkeypatch.setattr(Config, "DEFAULT_TARGET_PATH", str(tmp_path / "default"))
    with mock.patch("elementary.monitor.cli.AnonymousCommandLineTracking"):
        yield


def _monitor_config(tmp_path, config_yml: str, extra_args: list) -> Config:
    (tmp_path / "config.yml").write_text(config_yml)
    with mock.patch(
        "elementary.monitor.cli.DataMonitoringAlerts"
    ) as data_monitoring_alerts:
        result = CliRunner().invoke(
            monitor,
            [
                "--config-dir",
                str(tmp_path),
                "--slack-webhook",
                "mock",
                *extra_args,
            ],
            catch_exceptions=False,
        )
    assert result.exit_code == 0, result.output
    return data_monitoring_alerts.call_args.kwargs["config"]


@pytest.mark.parametrize(
    "config_yml,attribute,expected",
    [
        ("target-path: {tmp_path}/from_file\n", "target_dir", "{tmp_path}/from_file"),
        (
            "maximum_columns_in_alert_samples: 9\n",
            "maximum_columns_in_alert_samples",
            9,
        ),
        ("quiet_logs: true\n", "quiet_logs", True),
        ("slack:\n  group_alerts_threshold: 7\n", "group_alerts_threshold", 7),
    ],
)
def test_config_file_value_is_used_when_option_is_not_passed(
    tmp_path, config_yml, attribute, expected
):
    config = _monitor_config(tmp_path, config_yml.format(tmp_path=tmp_path), [])

    if isinstance(expected, str):
        expected = expected.format(tmp_path=tmp_path)
    assert getattr(config, attribute) == expected


def test_options_override_config_file_values(tmp_path):
    config = _monitor_config(
        tmp_path,
        f"target-path: {tmp_path / 'from_file'}\n"
        "maximum_columns_in_alert_samples: 9\n"
        "quiet_logs: false\n"
        "slack:\n"
        "  group_alerts_threshold: 7\n",
        [
            "--target-path",
            str(tmp_path / "from_cli"),
            "--maximum-columns-in-alert-samples",
            "2",
            "--quiet-logs",
            "--group-alerts-threshold",
            "3",
        ],
    )

    assert config.target_dir == str(tmp_path / "from_cli")
    assert config.maximum_columns_in_alert_samples == 2
    assert config.quiet_logs is True
    assert config.group_alerts_threshold == 3


def test_defaults_without_config_file_values(tmp_path):
    config = _monitor_config(tmp_path, "", [])

    assert config.maximum_columns_in_alert_samples == 4
    assert config.quiet_logs is False
    assert config.group_alerts_threshold == Config.DEFAULT_GROUP_ALERTS_THRESHOLD
