import pytest

from marslink.__main__ import main


def test_cli_prints_summary_and_alarm_log(capsys):
    assert main(["--wariant", "nominalny", "--straty", "0", "--opoznienie", "4min", "--log"]) == 0
    output = capsys.readouterr().out
    assert "Ziemia odebrała alarm" in output
    assert "utracone ramki: 0" in output


def test_cli_rejects_unknown_variant():
    with pytest.raises(SystemExit):
        main(["--wariant", "wenus"])
