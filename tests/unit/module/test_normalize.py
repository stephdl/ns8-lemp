#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import copy

import pytest

import lemp

BASE = {
    "php_memory_limit": "512M",
    "php_upload_max_filesize": "100M",
    "document_root": "",
    "php_max_execution_time": 600,
    "fpm_pm_max_children": 10,
}


def norm(**changes):
    return lemp.normalize({**copy.deepcopy(BASE), **changes})


def test_valid_settings_unchanged():
    assert norm() == BASE


@pytest.mark.parametrize("value, expected", [
    ("1M", "128M"), ("127M", "128M"), ("128M", "128M"), ("2G", "2048M"),
    ("4096M", "4096M"), ("4G", "4096M"), ("4097M", "4096M"), ("8G", "4096M"),
])
def test_memory_limit(value, expected):
    # A small upload keeps the memory check out of the way
    assert norm(php_memory_limit=value, php_upload_max_filesize="2M")["php_memory_limit"] == expected


@pytest.mark.parametrize("value, expected", [
    ("1M", "2M"), ("1K", "2M"), ("2M", "2M"), ("100M", "100M"), ("1G", "1024M"),
    ("2048M", "2048M"), ("2G", "2048M"), ("2049M", "2048M"), ("5G", "2048M"),
])
def test_upload_max_filesize(value, expected):
    # The memory limit is high enough, so only the upload limits apply
    assert norm(php_memory_limit="4096M", php_upload_max_filesize=value)["php_upload_max_filesize"] == expected


@pytest.mark.parametrize("value, expected", [
    (0, 0), (1, 1), (600, 600), (3600, 3600), (3601, 3600), (99999, 3600), (-5, 1),
])
def test_execution_time(value, expected):
    assert norm(php_max_execution_time=value)["php_max_execution_time"] == expected


def test_execution_time_zero_stays_zero():
    assert norm(php_max_execution_time=0)["php_max_execution_time"] == 0


@pytest.mark.parametrize("value, expected", [
    (0, 1), (-3, 1), (1, 1), (10, 10), (100, 100), (101, 100), (5000, 100),
])
def test_fpm_children(value, expected):
    assert norm(fpm_pm_max_children=value)["fpm_pm_max_children"] == expected


@pytest.mark.parametrize("memory, upload, expected", [
    # Equal to the upload does not fit: twice the upload
    ("200M", "200M", "400M"),
    ("512M", "512M", "1024M"),
    ("512M", "600M", "1200M"),
    ("1G", "1G", "2048M"),
    # Twice the upload below the lower limit
    ("2M", "2M", "128M"),
    # Over the upper limit of the memory
    ("2048M", "2048M", "4096M"),
])
def test_memory_raised_when_it_does_not_fit_the_upload(memory, upload, expected):
    result = norm(php_memory_limit=memory, php_upload_max_filesize=upload)
    assert result["php_memory_limit"] == expected
    assert lemp.memory_fits_upload(result) or expected == "4096M"


def test_memory_raised_at_the_highest_upload():
    # Twice 2048M is over the limit, so it stops at the memory limit
    result = norm(php_memory_limit="1G", php_upload_max_filesize="2G")
    assert result["php_upload_max_filesize"] == "2048M"
    assert result["php_memory_limit"] == "4096M"


def test_memory_kept_when_it_fits():
    assert norm(php_memory_limit="513M", php_upload_max_filesize="512M")["php_memory_limit"] == "513M"


@pytest.mark.parametrize("root, expected", [
    ("", ""),
    ("public", "public"),
    ("./public", "public"),
    ("public/", "public"),
    ("/public/", "public"),
    ("a/./b", "a/b"),
    (".", ""),
    ("./.", ""),
    ("..", ""),
    ("../x", ""),
    ("a/../b", ""),
    ("a/..", ""),
    (".hidden", ".hidden"),
    ("a b", ""),
    ("a//b", ""),
])
def test_document_root(root, expected):
    assert norm(document_root=root)["document_root"] == expected


@pytest.mark.parametrize("changes", [
    {},
    {"php_memory_limit": "1K", "php_upload_max_filesize": "9G", "php_max_execution_time": 99999,
     "fpm_pm_max_children": 0, "document_root": "./a/./b/"},
    {"php_memory_limit": "100M", "php_upload_max_filesize": "100M", "document_root": ".."},
])
def test_second_call_changes_nothing(changes):
    once = norm(**changes)
    assert lemp.normalize(copy.deepcopy(once)) == once
