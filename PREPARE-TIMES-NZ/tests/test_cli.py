"""Tests for the preparation CLI."""

import sys
from subprocess import CompletedProcess
from unittest.mock import Mock

import pytest

from prepare_times_nz import cli
from prepare_times_nz.utilities.filepaths import PREP_LOCATION


def test_build_local_docs_from_another_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["prepare-times-nz", "build-local-docs"])
    monkeypatch.setattr(cli, "find_spec", lambda _: object())
    run = Mock(return_value=CompletedProcess([], 1))
    monkeypatch.setattr(cli.subprocess, "run", run)

    assert cli.main() == 1
    run.assert_called_once_with(
        [sys.executable, "-m", "sphinx_autobuild", "-E", "source", "build/html"],
        cwd=PREP_LOCATION / "docs",
        check=False,
    )


def test_build_local_docs_requires_docs_group(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["prepare-times-nz", "build-local-docs"])
    monkeypatch.setattr(cli, "find_spec", lambda _: None)

    with pytest.raises(SystemExit) as error:
        cli.main()

    assert error.value.code == 2
    assert "uv sync --group docs" in capsys.readouterr().err
