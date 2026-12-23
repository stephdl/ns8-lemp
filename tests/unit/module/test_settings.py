#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import json
import pathlib
import re

import pytest

import lemp

SCHEMA = json.loads(
    (pathlib.Path(__file__).resolve().parents[3] / "imageroot/actions/configure-module/validate-input.json").read_text()
)
PHP_VERSIONS = SCHEMA["properties"]["php_version"]["enum"]

REQUEST = {
    "host": "www.example.org",
    "lets_encrypt": True,
    "php_version": "8.3",
    "document_root": "public",
    "nginx_preset": "wordpress",
    "php_memory_limit": "1024M",
    "php_upload_max_filesize": "64M",
    "php_max_execution_time": 0,
    "php_timezone": "Europe/Rome",
    "fpm_pm_max_children": 25,
    "phpmyadmin_enabled": False,
    "db_name": "shop",
    "db_user": "shopper",
    "user_domain": "example.org",
    "mail_from": "noreply@www.example.org",
}

DEFAULTS = {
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


def test_round_trip():
    assert lemp.request_from_env(lemp.env_from_request(REQUEST)) == REQUEST


@pytest.mark.parametrize("lets_encrypt, pma", [(True, True), (True, False), (False, True), (False, False)])
def test_round_trip_booleans(lets_encrypt, pma):
    request = {**REQUEST, "lets_encrypt": lets_encrypt, "phpmyadmin_enabled": pma}
    result = lemp.request_from_env(lemp.env_from_request(request))
    assert result["lets_encrypt"] is lets_encrypt
    assert result["phpmyadmin_enabled"] is pma


def test_env_values_are_text():
    env = lemp.env_from_request(REQUEST)
    assert env["TRAEFIK_LETS_ENCRYPT"] == "True"
    assert env["PHPMYADMIN_ENABLED"] == "False"
    assert env["PHP_MAX_EXECUTION_TIME"] == "0"
    assert env["FPM_PM_MAX_CHILDREN"] == "25"
    assert env["PHP_VERSION"] == "8.3"


def test_env_document_root_without_slashes():
    assert lemp.env_from_request({**REQUEST, "document_root": "/public/"})["DOCUMENT_ROOT"] == "public"


def test_missing_variables_give_the_defaults():
    assert lemp.request_from_env({}) == DEFAULTS


def test_one_missing_variable_gives_its_default():
    env = lemp.env_from_request(REQUEST)
    del env["PHP_TIMEZONE"]
    del env["PHPMYADMIN_ENABLED"]
    result = lemp.request_from_env(env)
    assert result["php_timezone"] == "UTC"
    assert result["phpmyadmin_enabled"] is True
    assert result["host"] == "www.example.org"


def test_boolean_text():
    result = lemp.request_from_env({"TRAEFIK_LETS_ENCRYPT": "False", "PHPMYADMIN_ENABLED": "False"})
    assert result["lets_encrypt"] is False
    assert result["phpmyadmin_enabled"] is False
    result = lemp.request_from_env({"TRAEFIK_LETS_ENCRYPT": "True", "PHPMYADMIN_ENABLED": "True"})
    assert result["lets_encrypt"] is True
    assert result["phpmyadmin_enabled"] is True


def test_integers_are_read_as_numbers():
    result = lemp.request_from_env({"PHP_MAX_EXECUTION_TIME": "0", "FPM_PM_MAX_CHILDREN": "7"})
    assert result["php_max_execution_time"] == 0
    assert type(result["php_max_execution_time"]) is int
    assert result["fpm_pm_max_children"] == 7


def test_request_from_env_normalizes():
    result = lemp.request_from_env({"PHP_MEMORY_LIMIT": "300M", "PHP_UPLOAD_MAX_FILESIZE": "300M", "DOCUMENT_ROOT": "../x"})
    assert result["php_memory_limit"] == "600M"
    assert result["document_root"] == ""


def test_every_stored_field_of_the_schema_is_a_setting():
    # The passwords are never stored in the environment
    stored = set(SCHEMA["properties"]) - {"db_password", "admin_password"}
    assert stored == {field for field, _, _, _ in lemp.SETTINGS}


def test_required_fields_of_the_schema_are_settings():
    assert set(SCHEMA["required"]) == {field for field, _, _, _ in lemp.SETTINGS}


def test_env_names_are_unique():
    assert len(lemp.ENV_VARS) == len(set(lemp.ENV_VARS))
    assert set(lemp.env_from_request(REQUEST)) == set(lemp.ENV_VARS)


@pytest.mark.parametrize("version", PHP_VERSIONS)
def test_php_image(version):
    assert lemp.php_image("ghcr.io/stephdl/lemp:1.0.0", version) == f"ghcr.io/stephdl/lemp-php{version}:1.0.0"


def test_php_image_with_registry_port():
    assert lemp.php_image("localhost:5000/lemp:latest", "8.2") == "localhost:5000/lemp-php8.2:latest"
    assert lemp.php_image("registry.local:5000/org/lemp:1.2.3-rc1", "8.4") == "registry.local:5000/org/lemp-php8.4:1.2.3-rc1"


def test_php_versions_are_listed_by_the_schema():
    assert PHP_VERSIONS
    assert DEFAULTS["php_version"] in PHP_VERSIONS


def test_phpmyadmin_path_old_instance():
    assert lemp.phpmyadmin_path({}) == "phpmyadmin"
    assert lemp.phpmyadmin_path({"PHPMYADMIN_PATH": ""}) == "phpmyadmin"


def test_phpmyadmin_path_new_instance():
    assert lemp.phpmyadmin_path({"PHPMYADMIN_PATH": "a1b2c3d4e5f6"}) == "a1b2c3d4e5f6"


def test_new_phpmyadmin_path():
    path = lemp.new_phpmyadmin_path()
    assert re.fullmatch("[0-9a-f]{12}", path)
    assert lemp.new_phpmyadmin_path() != path
