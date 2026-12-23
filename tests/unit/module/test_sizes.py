#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pytest

import lemp

MEM = lemp.MEMORY_LIMIT_MIB
UP = lemp.UPLOAD_MAX_FILESIZE_MIB


@pytest.mark.parametrize("size, mib", [
    ("512M", 512), ("1G", 1024), ("2g", 2048), ("2048K", 2), ("1536K", 1.5), ("1K", 1 / 1024), ("512m", 512),
])
def test_size_mib(size, mib):
    assert lemp.size_mib(size) == mib


@pytest.mark.parametrize("size, bounds, expected", [
    # under the lower limit
    ("1M", MEM, "128M"),
    ("1K", MEM, "128M"),
    ("1M", UP, "2M"),
    # inside
    ("512M", MEM, "512M"),
    ("1G", MEM, "1024M"),
    ("128M", MEM, "128M"),
    ("2M", UP, "2M"),
    # exactly on the upper limit, in each unit
    ("4096M", MEM, "4096M"),
    ("4G", MEM, "4096M"),
    ("4194304K", MEM, "4096M"),
    ("2048M", UP, "2048M"),
    ("2G", UP, "2048M"),
    # over the upper limit
    ("4097M", MEM, "4096M"),
    ("5G", MEM, "4096M"),
    ("9999999K", MEM, "4096M"),
    ("3G", UP, "2048M"),
    # K rounded up, never down
    ("131073K", MEM, "129M"),
    ("3072K", UP, "3M"),
    ("3073K", UP, "4M"),
    ("2049K", UP, "3M"),
    # lower case unit
    ("1g", MEM, "1024M"),
    ("200m", MEM, "200M"),
    ("262144k", MEM, "256M"),
])
def test_clamp_size(size, bounds, expected):
    assert lemp.clamp_size(size, bounds) == expected


@pytest.mark.parametrize("memory, upload, fits", [
    ("512M", "100M", True),
    ("512M", "511M", True),
    ("512M", "512M", False),
    ("512M", "513M", False),
    ("1G", "1024M", False),
    ("1G", "1023M", True),
    ("1G", "2G", False),
    ("2048K", "1M", True),
    ("2048K", "2M", False),
    ("128M", "2M", True),
])
def test_memory_fits_upload(memory, upload, fits):
    data = {"php_memory_limit": memory, "php_upload_max_filesize": upload}
    assert lemp.memory_fits_upload(data) is fits
