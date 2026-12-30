# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module. The person who builds the site has
its own [user guide](user-guide.md). How the module works inside is in
[architecture](architecture.md).

The examples use the instance `lemp1`.

## Install

From the Software center, or on the leader node:

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

The output of the command returns the instance name, for example `lemp1`. The volumes `app` and
`mariadb-data` can go on an additional disk at install. Several instances can run on one node,
each with its own host name.

## Pages of the module

**Status** shows the services, the images, the volumes, the link to the site and the link to
phpMyAdmin. It also shows the running versions of nginx, PHP, MariaDB and phpMyAdmin.

**Settings** holds the host name, Let's Encrypt, the document root, the nginx preset, the PHP
version and limits, the database, the passwords, phpMyAdmin, the user domain, the mail sender and
**Reset permissions**. A refused certificate stops the save: no setting changes.

**About** shows the module version.

## Settings

Fill in the Settings page, or send the JSON on stdin, so the passwords stay out of the shell
history:

```sh
api-cli run module/lemp1/configure-module --data - <<'EOF'
{
  "host": "www.example.org",
  "lets_encrypt": false,
  "php_version": "8.4",
  "document_root": "",
  "nginx_preset": "generic",
  "php_memory_limit": "512M",
  "php_upload_max_filesize": "100M",
  "php_max_execution_time": 600,
  "php_timezone": "Europe/Paris",
  "fpm_pm_max_children": 10,
  "phpmyadmin_enabled": true,
  "db_name": "app",
  "db_user": "app",
  "db_password": "<site database password>",
  "admin_password": "<MariaDB admin password>",
  "user_domain": "",
  "mail_from": ""
}
EOF
```

Read the settings with `api-cli run module/lemp1/get-configuration`. It never returns a password,
only whether one is set.

Every field is required, except `db_password` and `admin_password`.

Saving the settings restarts every container of the module, so the site is down for a few
seconds. Before that, the module tests the new nginx, PHP and MariaDB files in throwaway
containers. A refused file stops the action and the running site keeps its configuration.

### Fields

- `host`: host name of the site, with at least one dot. It must not be used by another route of
  Traefik. HTTP is always redirected to HTTPS.
- `lets_encrypt`: request a Let's Encrypt certificate (true/false).
- `php_version`: one of the PHP versions the Settings page offers, like `8.4`. The node pulls only the selected version, and
  removes the others.
- `document_root`: subdirectory of `/app` served by nginx, like `public` for Laravel or Symfony.
  Empty for `/app`. It cannot leave `/app`.
- `nginx_preset`: `generic` or `wordpress`, see below.
- `php_memory_limit`, `php_upload_max_filesize`, `php_max_execution_time`, `fpm_pm_max_children`:
  the PHP limits, see below.
- `php_timezone`: PHP time zone, like `Europe/Paris`.
- `phpmyadmin_enabled`: serve phpMyAdmin on its random path (true/false).
- `db_name`, `db_user`: site database and user. Letters, digits and `_`, up to 64 and 32
  characters. `root`, `admin`, `mysql`, `mariadb.sys` and `healthcheck` are refused as user. They
  cannot change after the first configuration.
- `db_password`, `admin_password`: passwords of the site user and of the MariaDB `admin` account.
  Required at the first configuration. Leave them out later to keep the current ones. At least 8
  characters, with a lowercase letter, an uppercase letter, a digit and a symbol.
- `user_domain`: user domain whose bind credentials go to PHP. Empty for none.
- `mail_from`: sender of PHP `mail()`. Empty means `noreply@<host>`.

### PHP 8.6

PHP 8.6 is experimental: five extensions come from unreleased commits and the image is thread-safe.

PHP 8.6 uses stricter session cookies by default. `session.cookie_httponly` is On,
`session.cookie_samesite` is Lax and `session.use_strict_mode` is On. On PHP 8.5 they are Off,
empty and Off. A login that comes back by a POST from another site, like SSO or a payment
page, can lose its session. Change the values in `php/php.d/90-custom.ini`.

The 8.6 image is thread-safe (ZTS), the other images are not. A custom extension must be
rebuilt for it. Five extensions come from unreleased commits: igbinary, imagick, imap,
memcached and msgpack.

### PHP limits

The Settings page shows sliders for these values.

| Setting | Range | Default |
| --- | --- | --- |
| `php_memory_limit` | 128M to 4096M, larger than the upload limit | 512M |
| `php_upload_max_filesize` | 2M to 2048M | 100M |
| `php_max_execution_time` | 0 to 3600 seconds, 0 for no limit | 600 |
| `fpm_pm_max_children` | 1 to 100 | 10 |

The upload limit also sets `post_max_size`, the nginx body size and the phpMyAdmin upload limit.
With no execution limit, PHP never stops the script. nginx still waits one day at most, and
phpMyAdmin keeps its own 600 seconds.

An update brings values of an older release back inside these ranges, and logs each change.

### nginx presets

- `generic`: every unknown path goes to `index.php`. It fits most PHP frameworks.
- `wordpress`: the same, plus WordPress hardening. `xmlrpc.php` and `wp-config.php` are denied,
  PHP files under `wp-content/uploads/` never run, and the browser caches static files for 30
  days.

In both presets, hidden files like `.htaccess`, `.git` and `.env` are never served.
`.well-known/` stays served, for Let's Encrypt and other tools.

## Database

The module creates the site database and its user, with all rights on that database only. The
`admin` account has all rights on every database. Give it to whoever needs to create other
databases or users in phpMyAdmin.

The MariaDB `root` account works only inside `mariadb-app`, with a random password. The module
uses it for dumps and account changes.

The InnoDB buffer pool takes 5% of the node memory, between 128 MiB and 1 GiB. To change it, set
`innodb_buffer_pool_size` in `mariadb/90-custom.cnf`. An update moves a size set in an older
release to that file.

## phpMyAdmin

```mermaid
flowchart LR
    B[Browser] -- "https://host/07e1b87c3fa2/" --> N["nginx-app"]
    N -- "FastCGI :9001" --> A["phpmyadmin-app"]
    A --> M[("mariadb-app")]
    X["Bots scanning<br/>/phpmyadmin/"] -. "reach the site,<br/>not phpMyAdmin" .-> N
```

phpMyAdmin is served on a random path of the site, like `https://www.example.org/07e1b87c3fa2/`.
The Status page shows the link. Bots that scan `/phpmyadmin/` do not find it.

The path changes each time phpMyAdmin is turned on in Settings, so a path that leaked stops
working. Other changes, a clone, a move or a restore keep it.

```sh
api-cli run module/lemp1/get-configuration | jq -r .phpmyadmin_path
```

To protect it more, install [CrowdSec](https://github.com/NethServer/ns8-crowdsec) on the node:
it bans the clients that scan the site. Turn phpMyAdmin off when nobody uses it. A failed
phpMyAdmin login answers 200, so CrowdSec does not see a password guess on the login page. The
random path and a strong `admin` password are the real protection.

## Mail

PHP `mail()` and the cron jobs send through the cluster smarthost, with msmtp, when the smarthost
is enabled. The SMTP EHLO name is the host name. A change of smarthost restarts PHP-FPM and cron,
so they read it again.

## LDAP

Set `user_domain` to give the bind credentials of a user domain to PHP, in the `LEMP_LDAP_*`
variables. The site must handle the LDAP login itself. When the bind password of the domain
changes, PHP-FPM and cron restart to get it.

If the user domain is removed from the cluster, PHP gets no LDAP credentials. Settings keeps the
domain and shows a warning. When the domain comes back, PHP gets them again with nothing to do.

## Backup, restore and clone

The backup holds a dump of all databases with the MariaDB accounts, so the passwords stay the
same. It also holds the `app` volume, the secrets and the custom files.

A restore, a clone and a move give an identical copy: same host name, settings, data and
passwords. A user domain that is not in the cluster is kept too.

A clone, or a restore next to a running original, shares the host name with it, and either one may
answer. Remove one of them, or set a new host name on one of them in Settings.

A restore, a clone and a move turn Let's Encrypt off, because the DNS may still point to the old
node. Turn it on again in Settings when the host name points to the new one.

## Update

An update pulls the PHP image of the new module release, writes the configuration files again
and restarts the containers. It removes the PHP images that are no longer used.

MariaDB upgrades its own tables when its version changes. Renovate tracks every image of
`build-images.sh`: MariaDB stays on its LTS branch, nginx on its stable branch, and each PHP image on
its own minor version. A new PHP minor version is added by hand.

## Uninstall

```sh
remove-module --no-preserve lemp1
```

The module releases the user domain. The core removes the Traefik route.

## Troubleshooting

Read the logs of the module in the NS8 interface, or on the node:

```sh
journalctl _UID=$(id -u lemp1) -f
```

The Settings save fails with a configuration error: a custom file is broken. The task log names
the service and the line. Fix the file, then save again.

The site answers 403 on a static file: nginx cannot read it. Run **Reset permissions**.

`db_password_required` or `admin_password_required`: the first configuration needs both
passwords.

`php_memory_limit_too_low`: the memory limit must be larger than the upload limit.
