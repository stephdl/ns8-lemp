#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the module catches every Exception."""

import os
import socket
import subprocess
import urllib.request

import pytest


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked():
    import agent

    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_weight("x", 0))


def test_unknown_agent_names_not_faked():
    import agent

    # A plain AttributeError would be swallowed
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_status("validation-failed"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.run("module/x", "action"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.other())


def test_dunder_names_stay_attribute_errors():
    import agent

    assert not hasattr(agent, "__wrapped__")
    assert not hasattr(agent.tasks, "__wrapped__")


@pytest.mark.parametrize("call", [
    lambda: subprocess.run(["true"]),
    lambda: subprocess.Popen(["true"]),
    lambda: subprocess.call(["true"]),
    lambda: subprocess.check_call(["true"]),
    lambda: subprocess.check_output(["true"]),
    lambda: os.system("true"),
    lambda: urllib.request.urlopen("http://127.0.0.1:1/"),
    lambda: socket.socket().connect(("127.0.0.1", 1)),
    lambda: socket.socket().connect_ex(("127.0.0.1", 1)),
    lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", 1)),
    lambda: socket.getaddrinfo("localhost", 80),
], ids=["run", "Popen", "call", "check_call", "check_output", "system", "urlopen",
        "connect", "connect_ex", "sendto", "getaddrinfo"])
def test_command_or_connection_not_faked(call):
    with pytest.raises(pytest.fail.Exception, match="not faked"):
        swallow(call)
