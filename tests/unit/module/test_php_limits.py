#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import json
import runpy
import sys

import pytest

import agent
from conftest import ROOT

STEP = ROOT / "imageroot/actions/configure-module/04validate_php_limits"


@pytest.fixture
def step(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(agent, "set_weight", lambda *a: calls.append(("set_weight", *a)))
    monkeypatch.setattr(agent, "set_status", lambda *a: calls.append(("set_status", *a)))

    def run(memory, upload):
        data = {"php_memory_limit": memory, "php_upload_max_filesize": upload}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
        try:
            runpy.run_path(str(STEP), run_name="__main__")
        except SystemExit as stop:
            return stop.code, json.loads(capsys.readouterr().out), calls
        out = capsys.readouterr().out
        return None, out, calls

    return run


def error(field, value, kind):
    return {"field": field, "parameter": field, "value": value, "error": kind}


@pytest.mark.parametrize("memory, upload", [
    ("512M", "100M"),
    ("128M", "2M"),
    ("129M", "128M"),
    ("4096M", "2048M"),
    ("4G", "2G"),
    ("256M", "2048K"),
])
def test_valid_request_prints_nothing(step, memory, upload):
    code, out, calls = step(memory, upload)
    assert code is None
    assert out == ""
    assert calls == [("set_weight", "04validate_php_limits", 0)]


@pytest.mark.parametrize("memory, kind", [
    ("127M", "out_of_range"),
    ("64M", "out_of_range"),
    ("4097M", "out_of_range"),
    ("5G", "out_of_range"),
    ("1K", "out_of_range"),
])
def test_memory_limit_out_of_range(step, memory, kind):
    code, out, calls = step(memory, "2M")
    assert code == 2
    assert out == [error("php_memory_limit", memory, "php_memory_limit_" + kind)]
    assert calls == [("set_weight", "04validate_php_limits", 0), ("set_status", "validation-failed")]


@pytest.mark.parametrize("upload", ["1M", "1536K", "2049M", "3G", "1K"])
def test_upload_size_out_of_range(step, upload):
    code, out, calls = step("4096M", upload)
    assert code == 2
    assert out == [error("php_upload_max_filesize", upload, "php_upload_max_filesize_out_of_range")]
    assert calls[-1] == ("set_status", "validation-failed")


def test_both_fields_out_of_range_give_two_errors(step):
    code, out, _ = step("64M", "3G")
    assert code == 2
    assert out == [
        error("php_memory_limit", "64M", "php_memory_limit_out_of_range"),
        error("php_upload_max_filesize", "3G", "php_upload_max_filesize_out_of_range"),
    ]


@pytest.mark.parametrize("memory, upload", [("128M", "128M"), ("256M", "300M"), ("1G", "1024M"), ("2048M", "2048M")])
def test_memory_limit_too_low_for_the_upload(step, memory, upload):
    code, out, calls = step(memory, upload)
    assert code == 2
    assert out == [error("php_memory_limit", memory, "php_memory_limit_too_low")]
    assert calls == [("set_weight", "04validate_php_limits", 0), ("set_status", "validation-failed")]


def test_too_low_is_not_reported_next_to_a_range_error(step):
    # Only the range error comes back, the size comparison runs when the ranges are fine
    code, out, _ = step("128M", "3G")
    assert code == 2
    assert out == [error("php_upload_max_filesize", "3G", "php_upload_max_filesize_out_of_range")]
