#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pathlib

import pytest

from conftest import CHECK_NAMES, CUSTOM, GENERATED, IMAGE_ENV

EXPECTED = pathlib.Path(__file__).parent / "expected"

# What the instance already has: a working site and the files of the user
OLD_GENERATED = {name: f"old {name}\n" for name in GENERATED}
USER_CUSTOM = {name: f"user {name}\n" for name in CUSTOM}


def populate(root, files):
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def tree(root):
    return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def instance(tmp_path):
    populate(tmp_path, {**OLD_GENERATED, **USER_CUSTOM})
    return tmp_path


@pytest.mark.parametrize("failing", CHECK_NAMES)
@pytest.mark.parametrize("args", [(), ("--check",)])
def test_failed_check_leaves_the_files(render, podman, instance, capsys, failing, args):
    podman.answer(failing, 1, f"{failing} says no")
    with pytest.raises(SystemExit) as stop:
        render(args=args)
    assert stop.value.code == 1
    assert tree(instance) == {**OLD_GENERATED, **USER_CUSTOM}
    assert not (instance / "config-staging").exists()
    assert f"{failing} configuration test failed:\n{failing} says no" in capsys.readouterr().err


@pytest.mark.parametrize("output", [
    "PHP Warning:  Unknown: Failed to parse ini line in Unknown on line 3",
    "PHP Parse error:  syntax error in /etc/lemp/php.d/50-ns8.ini",
    "Fatal: syntax error, unexpected end of file",
])
def test_php_warning_with_exit_code_zero_is_a_failure(render, podman, instance, output):
    podman.answer("PHP", 0, output)
    with pytest.raises(SystemExit) as stop:
        render()
    assert stop.value.code == 1
    assert tree(instance) == {**OLD_GENERATED, **USER_CUSTOM}


@pytest.mark.parametrize("name", ["nginx", "PHP-FPM", "MariaDB"])
def test_the_php_words_only_count_for_the_php_check(render, podman, instance, name):
    # Only the PHP check reads its output, the others go by the exit code
    podman.answer(name, 0, "PHP Warning: seen on a good run")
    render()
    assert tree(instance)["nginx/default.conf"] != OLD_GENERATED["nginx/default.conf"]


def test_good_checks_replace_the_files(render, podman, instance):
    render()
    now = tree(instance)
    for name in GENERATED:
        assert now[name] == (EXPECTED / "default" / name).read_text(), name
    for name in CUSTOM:
        assert now[name] == USER_CUSTOM[name], name
    assert not (instance / "config-staging").exists()


def test_the_four_checks_run(render, podman, instance):
    render()
    assert podman.names() == sorted(CHECK_NAMES)
    assert len(podman.calls) == 4


def test_check_commands(render, podman, instance):
    render()
    sp = f"{instance}/config-staging"
    expected = {
        "nginx": [
            f"--volume={sp}/nginx/default.conf:/etc/nginx/conf.d/default.conf:ro,z",
            f"--volume={sp}/nginx/custom.d:/etc/nginx/lemp-custom.d:ro,z",
            "--entrypoint=nginx", IMAGE_ENV["NGINX_IMAGE"], "-t", "-q",
        ],
        "PHP-FPM": [
            f"--volume={sp}/php/php.d:/etc/lemp/php.d:ro,z",
            f"--volume={sp}/php/fpm.d:/etc/lemp/fpm.d:ro,z",
            "--entrypoint=php-fpm", IMAGE_ENV["PHP_IMAGE"], "--test",
        ],
        "PHP": [
            f"--volume={sp}/php/php.d:/etc/lemp/php.d:ro,z",
            "--entrypoint=php", IMAGE_ENV["PHP_IMAGE"], "-r", "exit(0);",
        ],
        "MariaDB": [
            f"--volume={sp}/mariadb:/etc/mysql/conf.d:ro,z",
            "--entrypoint=mariadbd", IMAGE_ENV["MARIADB_IMAGE"], "--help", "--verbose",
        ],
    }
    base = ["podman", "run", "--rm", "--network=none", "--log-driver=none"]
    assert {c["name"]: c["args"] for c in podman.calls} == {n: base + a for n, a in expected.items()}


def test_checks_see_the_new_files_and_the_custom_ones(render, podman, instance):
    render()
    seen = {c["name"]: c["seen"] for c in podman.calls}
    new = {name: (EXPECTED / "default" / name).read_text() for name in GENERATED}
    assert seen["nginx"]["/etc/nginx/conf.d/default.conf"] == new["nginx/default.conf"]
    assert seen["nginx"]["/etc/nginx/lemp-custom.d"] == {"90-custom.conf": USER_CUSTOM["nginx/custom.d/90-custom.conf"]}
    assert seen["PHP-FPM"]["/etc/lemp/fpm.d"] == {
        "50-ns8.conf": new["php/fpm.d/50-ns8.conf"],
        "90-custom.conf": USER_CUSTOM["php/fpm.d/90-custom.conf"],
    }
    assert seen["PHP"]["/etc/lemp/php.d"] == {
        "50-ns8.ini": new["php/php.d/50-ns8.ini"],
        "90-custom.ini": USER_CUSTOM["php/php.d/90-custom.ini"],
    }
    assert seen["MariaDB"]["/etc/mysql/conf.d"] == {
        "50-ns8.cnf": new["mariadb/50-ns8.cnf"],
        "90-custom.cnf": USER_CUSTOM["mariadb/90-custom.cnf"],
    }


def test_check_mode_writes_nothing(render, podman, instance):
    with pytest.raises(SystemExit) as stop:
        render(args=("--check",))
    assert stop.value.code == 0
    assert podman.names() == sorted(CHECK_NAMES)
    assert tree(instance) == {**OLD_GENERATED, **USER_CUSTOM}
    assert not (instance / "config-staging").exists()


def test_check_mode_does_not_create_the_generated_files(render, podman, tmp_path):
    with pytest.raises(SystemExit):
        render(args=("--check",))
    for name in GENERATED:
        assert not (tmp_path / name).exists(), name


def test_no_test_runs_no_podman(render, podman, instance):
    render(args=("--no-test",))
    assert podman.calls == []
    now = tree(instance)
    for name in GENERATED:
        assert now[name] == (EXPECTED / "default" / name).read_text(), name
    assert not (instance / "config-staging").exists()


def test_no_test_replaces_the_files_even_when_podman_would_fail(render, podman, instance):
    # configure-module already ran --check: the later render must not test again
    for name in CHECK_NAMES:
        podman.answer(name, 1, "bad")
    render(args=("--no-test",))
    assert tree(instance)["nginx/default.conf"] == (EXPECTED / "default/nginx/default.conf").read_text()


def test_custom_files_are_created_once(render, tmp_path):
    render(args=("--no-test",))
    first = {name: (tmp_path / name).read_text() for name in CUSTOM}
    for name, start in [
        ("php/php.d/90-custom.ini", "; Custom PHP settings"),
        ("php/fpm.d/90-custom.conf", "; Custom PHP-FPM pool settings"),
        ("mariadb/90-custom.cnf", "# Custom MariaDB settings"),
        ("nginx/custom.d/90-custom.conf", "# Custom nginx directives"),
        ("crontab", "# Cron jobs of the site"),
    ]:
        assert first[name].startswith(start), name
    # The user edits them, and a second run keeps every byte
    for name in CUSTOM:
        (tmp_path / name).write_text(f"user {name}\n")
    render(args=("--no-test",))
    assert {name: (tmp_path / name).read_text() for name in CUSTOM} == USER_CUSTOM


def test_an_emptied_custom_file_stays_empty(render, tmp_path):
    render(args=("--no-test",))
    for name in CUSTOM:
        (tmp_path / name).write_text("")
    render(args=("--no-test",))
    assert {name: (tmp_path / name).read_text() for name in CUSTOM} == {name: "" for name in CUSTOM}


def test_custom_files_survive_a_run_with_checks(render, podman, instance):
    render()
    render()
    assert {n: (instance / n).read_text() for n in CUSTOM} == USER_CUSTOM


def test_a_leftover_staging_folder_is_not_used(render, podman, instance):
    populate(instance, {"config-staging/nginx/custom.d/junk.conf": "junk\n", "config-staging/php/php.d/99-junk.ini": "x\n"})
    render()
    seen = {c["name"]: c["seen"] for c in podman.calls}
    assert "junk.conf" not in seen["nginx"]["/etc/nginx/lemp-custom.d"]
    assert "99-junk.ini" not in seen["PHP"]["/etc/lemp/php.d"]
    assert not (instance / "config-staging").exists()
