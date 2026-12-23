#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import re

import pytest

import lemp

# The agent checks the schema with Go regexp. The pattern has no construct that differs
# between Python re and Go regexp: groups, classes and alternation only, no lookahead.
# fullmatch because $ in Go means the end of the text, while Python also allows a final newline.

ACCEPTED = [
    "", "public", "web", "a", "_x", "-x", "a-b_c", "a.b", "public_html", "html5",
    "a/b", "a/b/c", "public/web", "sites/example.org/htdocs",
    ".hidden", ".git", ".well-known", ".a/b", "a/.b", "..x", "...", "a/..x", "a/...",
    "..a/b", "a..b", "a..", "a.", "1.2",
]
REFUSED = [
    ".", "..", "./", "../", "/", "/a", "a/", "./a", "../a", "a/.", "a/..", "a/./b", "a/../b",
    "a//b", "//", "a b", "a\n", "\na", "a\nb", "a;b", "a\\b", "a:b", "a*", "é", "a/é",
    "..\n", ".\n", "a/.\n", "a%2e", "~", "a/ ",
]


@pytest.fixture(scope="module")
def schema_pattern(schema):
    return re.compile(schema["properties"]["document_root"]["pattern"])


@pytest.mark.parametrize("root", ACCEPTED)
def test_module_pattern_accepts(root):
    assert lemp.DOCUMENT_ROOT_PATTERN.fullmatch(root)


@pytest.mark.parametrize("root", REFUSED)
def test_module_pattern_refuses(root):
    assert not lemp.DOCUMENT_ROOT_PATTERN.fullmatch(root)


@pytest.mark.parametrize("root", ACCEPTED)
def test_schema_pattern_accepts(schema_pattern, root):
    assert schema_pattern.fullmatch(root)


@pytest.mark.parametrize("root", REFUSED)
def test_schema_pattern_refuses(schema_pattern, root):
    assert not schema_pattern.fullmatch(root)


def test_schema_and_module_pattern_are_the_same(schema):
    assert schema["properties"]["document_root"]["pattern"] == lemp.DOCUMENT_ROOT_PATTERN.pattern
