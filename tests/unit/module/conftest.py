#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/unit/stubs"), str(ROOT / "imageroot/pypkg")]

import agent  # noqa: E402,F401  the stub, so a real core library is never found
import lemp  # noqa: E402

VALIDATE_INPUT = ROOT / "imageroot/actions/configure-module/validate-input.json"


def _not_faked(*args, **kwargs):
    pytest.fail(f"command or connection not faked by this test: {args}")


@pytest.fixture(autouse=True)
def no_real_command(monkeypatch):
    for name in ("run", "Popen", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, _not_faked)
    monkeypatch.setattr(os, "system", _not_faked)
    import socket
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", _not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, _not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", _not_faked)


@pytest.fixture
def lemp_lib(tmp_path, monkeypatch):
    """The module library, run in an empty directory."""
    monkeypatch.chdir(tmp_path)
    return lemp


@pytest.fixture(scope="session")
def schema():
    with open(VALIDATE_INPUT) as fp:
        return json.load(fp)
