import pytest

from marslink.__main__ import main


def test_cli_prints_summary_and_alarm_log(capsys):
    assert main(["--preset", "nominal", "--loss", "0", "--delay", "4min", "--log"]) == 0
    output = capsys.readouterr().out
    assert "Earth received alarm" in output
    assert "lost frames: 0" in output


def test_cli_rejects_unknown_preset():
    with pytest.raises(SystemExit):
        main(["--preset", "venus"])
