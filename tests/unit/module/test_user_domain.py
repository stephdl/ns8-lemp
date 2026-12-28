#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""The saved host and domain are kept, and a domain that comes back reaches PHP again."""

import io
import json
import os
import runpy
import sys
import types

import agent
import pytest
from conftest import ROOT

CONFIGURE = "actions/configure-module/"
DOMAIN = "ldap.example.org"
HOST = "www.example.org"
DISCOVER = ("runagent", "discover-ldap")
RESTART = ("systemctl", "--user", "try-restart", "php-fpm-app.service", "cron-app.service")


@pytest.fixture
def script(tmp_path, monkeypatch, capsys):
    """Run one script of imageroot with a fake cluster, and give back what it did."""
    monkeypatch.chdir(tmp_path)

    def run(name, data, env, domains=(), bound=(), host_in_use=False, route=None, credentials=""):
        done = types.SimpleNamespace(code=0, binds=[], helpers=[], output=None)

        def helper(*args):
            done.helpers.append(args)
            if args == DISCOVER:
                (tmp_path / "discovery.env").write_text(credentials)
            return types.SimpleNamespace(check_returncode=lambda: None)

        ldapproxy = types.ModuleType("agent.ldapproxy")
        ldapproxy.Ldapproxy = lambda: types.SimpleNamespace(
            get_domains_list=lambda: list(domains), get_domain=lambda name: {"port": 20000})
        monkeypatch.setitem(sys.modules, "agent.ldapproxy", ldapproxy)
        for key, value in {
            "set_weight": lambda *args: None,
            "set_status": lambda status: None,
            "redis_connect": lambda **kwargs: None,
            "get_bound_domain_list": lambda rdb: list(bound),
            "bind_user_domains": lambda names, check=False: done.binds.append(names),
            "http_route_in_use": lambda domain: host_in_use,
            "get_route": lambda module_id: route or {},
            "run_helper": helper,
        }.items():
            monkeypatch.setattr(agent, key, value, raising=False)
        monkeypatch.setattr(os, "environ", {"MODULE_ID": "lemp1", **env})
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data)))
        try:
            runpy.run_path(str(ROOT / "imageroot" / name), run_name="__main__")
        except SystemExit as stop:
            done.code = stop.code or 0
        out = capsys.readouterr().out
        done.output = json.loads(out) if out else None
        return done

    return run


def test_the_saved_host_is_accepted_even_when_used_elsewhere(script):
    assert script(CONFIGURE + "01validate_host", {"host": HOST}, {"TRAEFIK_HOST": HOST}, host_in_use=True).code == 0


def test_the_host_of_our_own_route_is_accepted(script):
    # Left by an older release, which saved the host of a refused certificate
    done = script(CONFIGURE + "01validate_host", {"host": HOST}, {"TRAEFIK_HOST": "refused.example.org"},
                  host_in_use=True, route={"host": HOST})
    assert done.code == 0


@pytest.mark.parametrize("env", [{}, {"TRAEFIK_HOST": "old.example.org"}])
def test_a_new_host_used_elsewhere_is_refused(script, env):
    done = script(CONFIGURE + "01validate_host", {"host": HOST}, env, host_in_use=True)
    assert done.code == 2
    assert done.output[0]["error"] == "domain_already_used_in_traefik"


@pytest.mark.parametrize("saved, domains, code", [
    ("", [DOMAIN], 0), (DOMAIN, [], 0), ("", [], 2), ("other.example.org", [], 2)])
def test_only_a_new_unknown_domain_is_refused(script, saved, domains, code):
    done = script(CONFIGURE + "04validate_user_domain", {"user_domain": DOMAIN}, {"USER_DOMAIN": saved}, domains)
    assert done.code == code


@pytest.mark.parametrize("domain, domains, binds", [
    (DOMAIN, [DOMAIN], [[DOMAIN]]), ("", [], [[]]), (DOMAIN, [], [])])
def test_a_missing_domain_is_not_bound(script, domain, domains, binds):
    done = script(CONFIGURE + "30bind_user_domain", None, {"USER_DOMAIN": domain}, domains)
    assert (done.code, done.binds) == (0, binds)


def event(script, data, saved=DOMAIN, **kwargs):
    return script("bin/lemp-domain-changed", data, {"USER_DOMAIN": saved}, **kwargs)


def test_a_domain_that_comes_back_is_bound_and_given_to_php(script):
    done = event(script, {"domain": DOMAIN}, domains=[DOMAIN], credentials="LEMP_LDAP_PORT=20000\n")
    assert done.binds == [[DOMAIN]]
    assert done.helpers == [DISCOVER, RESTART]


def test_the_same_credentials_restart_nothing(script, tmp_path):
    (tmp_path / "discovery.env").write_text("LEMP_LDAP_PORT=20000\n")
    # A bind makes the providers send the event again: it would never end
    done = event(script, {"domains": [DOMAIN]}, domains=[DOMAIN], bound=[DOMAIN], credentials="LEMP_LDAP_PORT=20000\n")
    assert (done.binds, done.helpers) == ([], [DISCOVER])


def test_a_domain_that_goes_away_is_taken_from_php(script, tmp_path):
    (tmp_path / "discovery.env").write_text("LEMP_LDAP_PORT=20000\n")
    done = event(script, {"domain": DOMAIN})
    assert (done.binds, done.helpers) == ([], [DISCOVER, RESTART])


@pytest.mark.parametrize("data, saved", [({"domain": "other.example.org"}, DOMAIN), ({"domain": ""}, "")])
def test_other_events_are_ignored(script, data, saved):
    done = event(script, data, saved, domains=[DOMAIN])
    assert (done.code, done.binds, done.helpers) == (0, [], [])
