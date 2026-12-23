#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pathlib

import pytest

from conftest import CUSTOM, GENERATED

EXPECTED = pathlib.Path(__file__).parent / "expected"
FPM = "php/fpm.d/50-ns8.conf"
NGINX = "nginx/default.conf"
PHP_INI = "php/php.d/50-ns8.ini"
MARIADB = "mariadb/50-ns8.cnf"

LDAP_LINES = """env[LEMP_LDAP_HOST] = $LEMP_LDAP_HOST
env[LEMP_LDAP_PORT] = $LEMP_LDAP_PORT
env[LEMP_LDAP_SCHEMA] = $LEMP_LDAP_SCHEMA
env[LEMP_LDAP_BASE] = $LEMP_LDAP_BASE
env[LEMP_LDAP_USER] = $LEMP_LDAP_USER
env[LEMP_LDAP_PASS] = $LEMP_LDAP_PASS
"""


def written(tmp_path, name):
    return (tmp_path / name).read_text()


def test_files_of_the_default_settings(render, tmp_path):
    render(args=("--no-test",))
    for name in GENERATED:
        assert written(tmp_path, name) == (EXPECTED / "default" / name).read_text(), name


def split_site(conf):
    # Before the site locations, the site locations, the PHP location and the rest
    start = conf.index("    include /etc/nginx/lemp-custom.d/*.conf;\n\n") + len("    include /etc/nginx/lemp-custom.d/*.conf;\n\n")
    # From the line start: a nested location is not the end of the section
    end = conf.index("\n    location ~ \\.php(?:$|/) {") + 1
    return conf[:start], conf[start:end], conf[end:]


def test_wordpress_preset_file(render, tmp_path):
    render({"nginx_preset": "wordpress"}, args=("--no-test",))
    for name in GENERATED:
        if name != NGINX:
            assert written(tmp_path, name) == (EXPECTED / "default" / name).read_text(), name
    before, site, after = split_site(written(tmp_path, NGINX))
    default_before, default_site, default_after = split_site((EXPECTED / "default" / NGINX).read_text())
    assert (before, after) == (default_before, default_after)
    assert site != default_site
    assert """    location ~* \\.(?:css|js|gif|ico|jpe?g|png|svg|webp|woff2?)$ {
        try_files $uri =404;
        expires 30d;
        access_log off;
    }
""" in site
    assert """    location / {
        try_files $uri $uri/ /index.php$is_args$args;
    }
""" in site


def test_only_the_expected_files_are_written(render, tmp_path):
    render(args=("--no-test",))
    found = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file())
    assert found == sorted(GENERATED + [
        "php/php.d/90-custom.ini", "php/fpm.d/90-custom.conf", "mariadb/90-custom.cnf",
        "nginx/custom.d/90-custom.conf", "crontab",
    ])


def test_phpmyadmin_only_on_its_own_path(render, tmp_path):
    render({"phpmyadmin_enabled": True}, env={"PHPMYADMIN_PATH": "f00dbabe1234"}, args=("--no-test",))
    conf = written(tmp_path, NGINX)
    assert "location = /f00dbabe1234 { return 301 /f00dbabe1234/; }" in conf
    assert "location ^~ /f00dbabe1234/ {" in conf
    assert conf.count("fastcgi_pass 127.0.0.1:9001;") == 1
    assert conf.count("alias /srv/phpmyadmin/var/www/html/;") == 1
    # The old fixed path must not answer on an instance that has a random one
    assert "location ^~ /phpmyadmin/" not in conf
    assert "location = /phpmyadmin " not in conf
    assert "a1b2c3d4e5f6" not in conf


def test_phpmyadmin_off(render, tmp_path):
    render({"phpmyadmin_enabled": False}, args=("--no-test",))
    conf = written(tmp_path, NGINX)
    assert "9001" not in conf
    assert "/srv/phpmyadmin" not in conf
    assert "a1b2c3d4e5f6" not in conf
    assert "phpmyadmin" not in conf.lower()


def test_phpmyadmin_off_keeps_the_rest_of_the_file(render, tmp_path):
    render(args=("--no-test",))
    on = written(tmp_path, NGINX)
    render({"phpmyadmin_enabled": False}, args=("--no-test",))
    off = written(tmp_path, NGINX)
    start = on.index("\n    location = /a1b2c3d4e5f6")
    end = on.index("\n    include /etc/nginx")
    assert off == on[:start] + on[end:]


def test_phpmyadmin_default_path_of_an_old_instance(render, tmp_path):
    render(env={"PHPMYADMIN_PATH": None}, args=("--no-test",))
    conf = written(tmp_path, NGINX)
    assert "location = /phpmyadmin { return 301 /phpmyadmin/; }" in conf
    assert "location ^~ /phpmyadmin/ {" in conf


def test_phpmyadmin_on_when_the_variable_is_missing(render, tmp_path):
    # A restored environment may lack the variable: the setting default is on
    render(env={"PHPMYADMIN_ENABLED": None}, args=("--no-test",))
    assert "location ^~ /a1b2c3d4e5f6/ {" in written(tmp_path, NGINX)


def test_ldap_variables_with_a_user_domain(render, tmp_path):
    render({"user_domain": "example.org"}, args=("--no-test",))
    default = (EXPECTED / "default" / FPM).read_text()
    assert written(tmp_path, FPM) == default + LDAP_LINES


@pytest.mark.parametrize("env", [{}, {"USER_DOMAIN": None}], ids=["empty", "missing"])
def test_no_ldap_variable_without_a_user_domain(render, tmp_path, env):
    render(env=env, args=("--no-test",))
    for name in GENERATED:
        assert "LDAP" not in written(tmp_path, name), name
    assert written(tmp_path, FPM) == (EXPECTED / "default" / FPM).read_text()


@pytest.mark.parametrize("seconds, php, fpm, nginx", [
    (0, "0", "0", "86400s"),
    (1, "1", "31", "1s"),
    (600, "600", "630", "600s"),
    (3600, "3600", "3630", "3600s"),
])
def test_execution_time(render, tmp_path, seconds, php, fpm, nginx):
    render({"php_max_execution_time": seconds}, args=("--no-test",))
    assert f"\nmax_execution_time = {php}\n" in written(tmp_path, PHP_INI)
    assert f"\nrequest_terminate_timeout = {fpm}\n" in written(tmp_path, FPM)
    assert f"\n        fastcgi_read_timeout {nginx};\n" in written(tmp_path, NGINX)


def test_execution_time_zero_leaves_the_phpmyadmin_timeout(render, tmp_path):
    render({"php_max_execution_time": 0}, args=("--no-test",))
    assert "fastcgi_read_timeout 600s;" in written(tmp_path, NGINX)


@pytest.mark.parametrize("root, served", [
    ("", "/app"),
    ("public", "/app/public"),
    ("sites/example.org/htdocs", "/app/sites/example.org/htdocs"),
    ("/public/", "/app/public"),
    ("//", "/app"),
])
def test_document_root(render, tmp_path, root, served):
    render(env={"DOCUMENT_ROOT": root}, args=("--no-test",))
    assert f"\n    root {served};\n" in written(tmp_path, NGINX)


def test_document_root_missing(render, tmp_path):
    render(env={"DOCUMENT_ROOT": None}, args=("--no-test",))
    assert "\n    root /app;\n" in written(tmp_path, NGINX)


def test_upload_size(render, tmp_path):
    render({"php_upload_max_filesize": "64M", "php_memory_limit": "256M"}, args=("--no-test",))
    ini = written(tmp_path, PHP_INI)
    assert "\nupload_max_filesize = 64M\n" in ini
    assert "\npost_max_size = 64M\n" in ini
    assert "\nmemory_limit = 256M\n" in ini
    assert "\n    client_max_body_size 64M;\n" in written(tmp_path, NGINX)


def test_other_php_settings(render, tmp_path):
    render({"php_timezone": "Europe/Rome", "fpm_pm_max_children": 25}, args=("--no-test",))
    assert "\ndate.timezone = Europe/Rome\n" in written(tmp_path, PHP_INI)
    assert "\npm.max_children = 25\n" in written(tmp_path, FPM)


@pytest.mark.parametrize("memory_mib, size", [
    (1024, "128M"),
    (2559, "128M"),
    (2560, "128M"),
    (4096, "192M"),
    (8192, "384M"),
    (20479, "960M"),
    (20480, "1024M"),
    (102400, "1024M"),
])
def test_buffer_pool_follows_the_memory(render, tmp_path, memory_mib, size):
    render(memory_mib=memory_mib, args=("--no-test",))
    assert f"\ninnodb_buffer_pool_size = {size}\n" in written(tmp_path, MARIADB)


def modes(root):
    found = {}
    for path in sorted(root.rglob("*")):
        found[str(path.relative_to(root))] = path.stat().st_mode & 0o777
    return found


@pytest.mark.parametrize("args", [("--no-test",), ()])
def test_files_and_folders_are_readable_by_the_services(render, tmp_path, args):
    # The fixture starts the script with a umask of 077
    render(args=args)
    expected = {name: 0o644 for name in GENERATED + CUSTOM}
    for folder in ("php", "php/php.d", "php/fpm.d", "mariadb", "nginx", "nginx/custom.d", "phpmyadmin"):
        expected[folder] = 0o755
    assert modes(tmp_path) == expected
