#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A restore, a clone and a move are identical copies without a certificate, and a refused one is not saved."""

import io
import json
import os
import runpy
import sys
import types

import agent
import pytest
from conftest import DEFAULT_SETTINGS, ROOT

ACTIONS = ROOT / "imageroot/actions"
SITE = {"TRAEFIK_HOST": "www.example.org", "TRAEFIK_LETS_ENCRYPT": "True", "PHP_VERSION": "8.3",
        "USER_DOMAIN": "gone.example.org"}


@pytest.fixture
def step(tmp_path, monkeypatch):
    """Run one action step with a fake agent, and give back what it saved and called."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "secrets").mkdir()
    done = types.SimpleNamespace(env={}, tasks=[], routes=[])

    def run_task(**kwargs):
        done.tasks.append(kwargs)
        return {"exit_code": 0}

    def assert_exp(condition, message=""):
        assert condition, message

    monkeypatch.setattr(agent, "set_env", done.env.__setitem__, raising=False)
    monkeypatch.setattr(agent, "unset_env", lambda name: done.env.pop(name, None), raising=False)
    monkeypatch.setattr(agent, "set_route", done.routes.append, raising=False)
    monkeypatch.setattr(agent, "assert_exp", assert_exp, raising=False)
    monkeypatch.setattr(agent.tasks, "run", run_task, raising=False)

    def run(name, request, env=None):
        full = {"AGENT_ID": "module/lemp1", "MODULE_ID": "lemp1", "TCP_PORT": "20001", **(env or {})}
        monkeypatch.setattr(os, "environ", full)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        runpy.run_path(str(ACTIONS / name), run_name="__main__")
        return done

    run.done = done
    return run


def assert_identical_copy(done):
    assert len(done.tasks) == 1
    data = done.tasks[0]["data"]
    assert data["lets_encrypt"] is False
    assert (data["host"], data["php_version"]) == ("www.example.org", "8.3")
    # Kept even when the domain is not in the cluster
    assert data["user_domain"] == "gone.example.org"


def test_restore_is_an_identical_copy(step):
    assert_identical_copy(step("restore-module/50configure", {"environment": SITE}))


@pytest.mark.parametrize("replace", [False, True])
def test_clone_and_move_are_identical_copies(step, replace):
    assert_identical_copy(step("clone-module/50configure", {"replace": replace}, SITE))


@pytest.mark.parametrize("name", ["restore-module/50configure", "clone-module/50configure"])
def test_a_never_configured_instance_is_not_configured(step, name):
    assert step(name, {"environment": {}}).tasks == []


def save(step, request):
    """Run the steps that save something, in the order of the agent."""
    names = sorted(path.name for path in (ACTIONS / "configure-module").iterdir())
    for name in names:
        if name.endswith(("configure_traefik", "configure_environment_vars")):
            step("configure-module/" + name, request)


@pytest.mark.parametrize("wanted", [True, False])
def test_an_accepted_route_saves_the_settings(step, wanted):
    save(step, {**DEFAULT_SETTINGS, "host": "www.example.org", "lets_encrypt": wanted})
    assert step.done.routes[0]["lets_encrypt"] is wanted
    assert step.done.env["TRAEFIK_LETS_ENCRYPT"] == str(wanted)
    assert step.done.env["TRAEFIK_HOST"] == "www.example.org"


def test_a_refused_certificate_saves_nothing(step, monkeypatch, tmp_path):
    def refuse(route):
        sys.exit(3)

    monkeypatch.setattr(agent, "set_route", refuse, raising=False)
    with pytest.raises(SystemExit):
        save(step, {**DEFAULT_SETTINGS, "host": "www.example.org", "lets_encrypt": True,
                    "db_password": "Nethesis,1234", "admin_password": "Nethesis,1234"})
    assert step.done.env == {}
    assert list((tmp_path / "secrets").iterdir()) == []
