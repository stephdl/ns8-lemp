#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""lemp-apply-db: the SQL it sends to MariaDB, written by hand, and the flags it sets."""

import os
import pathlib
import runpy
import subprocess
import types

import pytest

import agent

APPLY_DB = pathlib.Path(__file__).resolve().parents[3] / "imageroot/bin/lemp-apply-db"

# Both names have a _, so the escape in the grant and its absence elsewhere are both seen
DB_NAME = "my_site"
DB_USER = "my_user"

PODMAN_ARGS = ["podman", "exec", "-i", "mariadb-app", "sh", "-c",
               'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -uroot']

CREATE_DB = "CREATE DATABASE IF NOT EXISTS `my_site` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"


def user_sql(password):
    return [
        f"CREATE USER IF NOT EXISTS 'my_user'@'%' IDENTIFIED BY {password};",
        f"ALTER USER 'my_user'@'%' IDENTIFIED BY {password};",
        "GRANT ALL PRIVILEGES ON `my\\_site`.* TO 'my_user'@'%';",
    ]


def admin_sql(password):
    return [
        f"CREATE USER IF NOT EXISTS 'admin'@'%' IDENTIFIED BY {password};",
        f"ALTER USER 'admin'@'%' IDENTIFIED BY {password};",
        "GRANT ALL PRIVILEGES ON *.* TO 'admin'@'%' WITH GRANT OPTION;",
    ]


class FakeMariadb:
    """Stands in for subprocess.run and agent.set_env. Records what the script asks for."""

    def __init__(self):
        self.calls = []
        self.returncode = 0
        self.flags = []

    def run(self, args, **kwargs):
        self.calls.append((args, kwargs))
        return types.SimpleNamespace(returncode=self.returncode)

    def set_env(self, name, value):
        self.flags.append((name, value))

    @property
    def sql(self):
        assert len(self.calls) == 1
        return self.calls[0][1]["input"]


@pytest.fixture
def apply_db(tmp_path, monkeypatch):
    """Run lemp-apply-db whole, in an empty directory, with fake podman and fake agent calls."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "secrets").mkdir()

    def run(db_password=None, admin_password=None, db_env=None, admin_env=None, returncode=0, fake=None):
        fake = fake or FakeMariadb()
        fake.returncode = returncode
        monkeypatch.setattr(subprocess, "run", fake.run)
        monkeypatch.setattr(agent, "set_env", fake.set_env)
        if db_env is None:
            db_env = "" if db_password is None else f"LEMP_DB_PASSWORD={db_password}\n"
        if admin_env is None:
            admin_env = "" if admin_password is None else f"MARIADB_ADMIN_PASSWORD={admin_password}\n"
        (tmp_path / "secrets/db.env").write_text(db_env, encoding="utf-8")
        (tmp_path / "secrets/admin.env").write_text(admin_env, encoding="utf-8")
        monkeypatch.setitem(os.environ, "DB_NAME", DB_NAME)
        monkeypatch.setitem(os.environ, "DB_USER", DB_USER)
        runpy.run_path(str(APPLY_DB), run_name="__main__")
        return fake

    return run


def test_sql_with_both_passwords(apply_db):
    fake = apply_db("dbpass", "adminpass")
    expected = [CREATE_DB, *user_sql("'dbpass'"), *admin_sql("'adminpass'")]
    assert fake.sql == "\n".join(expected) + "\n"


def test_sql_with_user_only(apply_db):
    fake = apply_db(db_password="dbpass")
    assert fake.sql == "\n".join([CREATE_DB, *user_sql("'dbpass'")]) + "\n"


def test_sql_with_admin_only(apply_db):
    fake = apply_db(admin_password="adminpass")
    assert fake.sql == "\n".join([CREATE_DB, *admin_sql("'adminpass'")]) + "\n"


def test_sql_with_no_password(apply_db):
    fake = apply_db()
    assert fake.sql == CREATE_DB + "\n"


def test_underscore_escaped_in_grant_only(apply_db):
    sql = apply_db("dbpass", "adminpass").sql
    assert "ON `my\\_site`.*" in sql
    assert "`my_site`" in sql.splitlines()[0]
    assert sql.count("my\\_site") == 1
    assert "'my_user'@'%'" in sql
    assert "my\\_user" not in sql


@pytest.mark.parametrize("password, quoted", [
    ("it's", "'it\\'s'"),
    ("a\\b", "'a\\\\b'"),
    ("a\\'b", "'a\\\\\\'b'"),
    ("\\", "'\\\\'"),
    ("'", "'\\''"),
    ("p=ss=w", "'p=ss=w'"),
    ("=", "'='"),
    ("  padded  ", "'  padded  '"),
    ("p\u00e4ss\u00f6\u20ac", "'p\u00e4ss\u00f6\u20ac'"),
    ("a`b\"c;--", "'a`b\"c;--'"),
])
def test_db_password_quoted(apply_db, password, quoted):
    fake = apply_db(db_password=password)
    assert fake.sql == "\n".join([CREATE_DB, *user_sql(quoted)]) + "\n"


@pytest.mark.parametrize("password, quoted", [
    ("it's", "'it\\'s'"),
    ("a\\b", "'a\\\\b'"),
    ("a\\'b", "'a\\\\\\'b'"),
    ("p=ss=w", "'p=ss=w'"),
    ("  padded  ", "'  padded  '"),
    ("p\u00e4ss\u00f6\u20ac", "'p\u00e4ss\u00f6\u20ac'"),
])
def test_admin_password_quoted(apply_db, password, quoted):
    fake = apply_db(admin_password=password)
    assert fake.sql == "\n".join([CREATE_DB, *admin_sql(quoted)]) + "\n"


def test_passwords_read_from_their_own_file(apply_db):
    fake = apply_db(db_env="OTHER=x\nLEMP_DB_PASSWORD=dbpass\n", admin_env="MARIADB_ADMIN_PASSWORD=adminpass\nOTHER=y\n")
    assert fake.sql == "\n".join([CREATE_DB, *user_sql("'dbpass'"), *admin_sql("'adminpass'")]) + "\n"


@pytest.mark.parametrize("env", ["", "LEMP_DB_PASSWORD=\n", "OTHER=x\n"])
def test_no_user_without_db_password(apply_db, env):
    fake = apply_db(db_env=env, admin_password="adminpass")
    assert fake.sql == "\n".join([CREATE_DB, *admin_sql("'adminpass'")]) + "\n"
    assert fake.flags == [("ADMIN_PASSWORD_SET", "True")]


@pytest.mark.parametrize("env", ["", "MARIADB_ADMIN_PASSWORD=\n", "OTHER=x\n"])
def test_no_admin_without_admin_password(apply_db, env):
    fake = apply_db(db_password="dbpass", admin_env=env)
    assert fake.sql == "\n".join([CREATE_DB, *user_sql("'dbpass'")]) + "\n"
    assert fake.flags == [("DB_PASSWORD_SET", "True")]


def test_no_flag_without_password(apply_db):
    assert apply_db().flags == []


def test_flags_with_both_passwords(apply_db):
    fake = apply_db("dbpass", "adminpass")
    assert fake.flags == [("DB_PASSWORD_SET", "True"), ("ADMIN_PASSWORD_SET", "True")]


def test_podman_call_exact(apply_db):
    fake = apply_db("dbpass", "adminpass")
    args, kwargs = fake.calls[0]
    assert args == PODMAN_ARGS
    assert set(kwargs) == {"input", "text"}
    assert kwargs["text"] is True


def test_passwords_never_on_the_command_line(apply_db):
    fake = apply_db("Zq9-dbpass", "Zq9-adminpass")
    assert len(fake.calls) == 1
    args, kwargs = fake.calls[0]
    assert not any("Zq9" in arg for arg in args)
    assert not any("Zq9" in str(value) for key, value in kwargs.items() if key != "input")
    assert "Zq9-dbpass" in kwargs["input"]
    assert "Zq9-adminpass" in kwargs["input"]


@pytest.mark.parametrize("code", [1, 2, 137])
def test_mariadb_refuses_the_sql(apply_db, capsys, code):
    with pytest.raises(SystemExit) as exc:
        apply_db("dbpass", "adminpass", returncode=code)
    assert exc.value.code == 1
    assert capsys.readouterr().err == "<3>Cannot apply the MariaDB database and accounts\n"


def test_mariadb_refuses_the_sql_sets_no_flag(apply_db):
    fake = FakeMariadb()
    with pytest.raises(SystemExit):
        apply_db("dbpass", "adminpass", returncode=1, fake=fake)
    assert len(fake.calls) == 1
    assert fake.flags == []
