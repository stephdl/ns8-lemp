#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import builtins
import io
import json
import os
import pathlib
import runpy
import subprocess
import sys
import types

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


RENDER = ROOT / "imageroot/bin/lemp-render-config"
GENERATED = ["php/php.d/50-ns8.ini", "php/fpm.d/50-ns8.conf", "mariadb/50-ns8.cnf",
             "phpmyadmin/zz-docker.conf", "nginx/default.conf"]
CUSTOM = ["php/php.d/90-custom.ini", "php/fpm.d/90-custom.conf", "mariadb/90-custom.cnf",
          "nginx/custom.d/90-custom.conf", "crontab"]

# The settings a new instance gets, written here on purpose: a change of a default must show up
DEFAULT_SETTINGS = {
    "host": "",
    "lets_encrypt": False,
    "php_version": "8.4",
    "document_root": "",
    "nginx_preset": "generic",
    "php_memory_limit": "512M",
    "php_upload_max_filesize": "100M",
    "php_max_execution_time": 600,
    "php_timezone": "UTC",
    "fpm_pm_max_children": 10,
    "phpmyadmin_enabled": True,
    "db_name": "app",
    "db_user": "app",
    "user_domain": "",
    "mail_from": "",
}

IMAGE_ENV = {
    "PHP_IMAGE": "ghcr.io/stephdl/lemp-php8.4:1.2.3",
    "NGINX_IMAGE": "docker.io/library/nginx:1.27.5",
    "MARIADB_IMAGE": "docker.io/library/mariadb:11.4.12",
    "PHPMYADMIN_PATH": "a1b2c3d4e5f6",
}

CHECK_NAMES = ["nginx", "PHP-FPM", "PHP", "MariaDB"]
# The entry point of each throwaway container tells which check runs
ENTRYPOINTS = {"nginx": "nginx", "php-fpm": "PHP-FPM", "php": "PHP", "mariadbd": "MariaDB"}


def _snapshot(path):
    if os.path.isdir(path):
        found = {}
        for base, _, names in os.walk(path):
            for name in names:
                full = os.path.join(base, name)
                with open(full) as fp:
                    found[os.path.relpath(full, path)] = fp.read()
        return found
    with open(path) as fp:
        return fp.read()


class FakePodman:
    """Stands in for subprocess.run. Records each check and the files that it was given."""

    def __init__(self):
        self.calls = []
        self.results = {}

    def answer(self, name, returncode, output=""):
        self.results[name] = (returncode, output)

    def run(self, args, **kwargs):
        if kwargs != {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "text": True}:
            pytest.fail(f"unexpected arguments of the check: {kwargs}")
        if args[0] != "podman" or args[1] != "run":
            pytest.fail(f"only podman run is faked: {args}")
        entry = [a for a in args if a.startswith("--entrypoint=")]
        name = ENTRYPOINTS[entry[0].split("=", 1)[1]]
        seen = {}
        for arg in args:
            if arg.startswith("--volume="):
                source, target, _ = arg[len("--volume="):].split(":")
                seen[target] = _snapshot(source)
        self.calls.append({"name": name, "args": args, "seen": seen})
        code, output = self.results.get(name, (0, ""))
        return types.SimpleNamespace(returncode=code, stdout=output)

    def names(self):
        return sorted(call["name"] for call in self.calls)


@pytest.fixture
def podman(monkeypatch):
    fake = FakePodman()
    monkeypatch.setattr(subprocess, "run", fake.run)
    return fake


@pytest.fixture
def render(tmp_path, monkeypatch, podman, request):
    """Run lemp-render-config whole, in the empty directory tmp_path, with fake podman and memory."""
    monkeypatch.chdir(tmp_path)
    # Stricter than the umask the script sets: a test sees if the script sets it
    old_umask = os.umask(0o077)
    request.addfinalizer(lambda: os.umask(old_umask))
    real_open = builtins.open

    def run(settings=None, env=None, args=(), memory_mib=16384):
        full = lemp.env_from_request({**DEFAULT_SETTINGS, **(settings or {})})
        full.update(IMAGE_ENV)
        for name, value in (env or {}).items():
            if value is None:
                full.pop(name, None)
            else:
                full[name] = value
        meminfo = f"MemTotal:       {memory_mib * 1024} kB\nMemFree:         1024 kB\nMemAvailable:    1024 kB\n"

        def fake_open(file, *a, **kw):
            if file == "/proc/meminfo":
                return io.StringIO(meminfo)
            return real_open(file, *a, **kw)

        monkeypatch.setattr(os, "environ", full)
        monkeypatch.setattr(sys, "argv", ["lemp-render-config", *args])
        monkeypatch.setattr(builtins, "open", fake_open)
        try:
            runpy.run_path(str(RENDER), run_name="__main__")
        finally:
            monkeypatch.setattr(builtins, "open", real_open)

    return run
