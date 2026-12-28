#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import agent
import lemp


def configure(env):
    """Configure a clone, a moved or a restored instance with the settings of its source."""
    # A never configured instance stays so: no service starts and no route is added
    if not env.get("TRAEFIK_HOST"):
        return
    # Passwords are omitted: the copied secrets and flags keep them
    result = agent.tasks.run(agent_id=os.environ["AGENT_ID"], action="configure-module",
                             data=lemp.request_without_certificate(env))
    agent.assert_exp(result["exit_code"] == 0, "The configure-module subtask failed!")
