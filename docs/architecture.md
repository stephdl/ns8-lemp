# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-lemp works inside. For the daily use of the module, see the
[admin guide](admin-guide.md).

## Network

```mermaid
flowchart LR
    B[Browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443"]
        L["LDAP proxy"]
        SH["smarthost"]
        subgraph Pod["rootless pod lemp, slirp4netns"]
            N["nginx-app :8080"]
            P["php-fpm-app 127.0.0.1:9000"]
            A["phpmyadmin-app 127.0.0.1:9001"]
            M["mariadb-app 127.0.0.1:3306"]
            C["cron-app"]
        end
    end
    B -- "https://host/" --> T -- "127.0.0.1:TCP_PORT" --> N
    N --> P
    N --> A
    P --> M
    A --> M
    C --> M
    P -. "accountprovider = 10.0.2.2" .-> L
    P -. "msmtp" .-> SH
    P -. "host name = 10.0.2.2" .-> T
```

The core gives one TCP port. The pod publishes nginx on `127.0.0.1` of the node with it, behind
Traefik. Nothing else is open.

The pod uses slirp4netns with `allow_host_loopback`: the node loopback is `10.0.2.2` inside the
pod. The name `accountprovider` and the host name of the site point to it. So PHP reaches the
LDAP proxy, and the site reaches itself through Traefik, for WP-Cron and loopback tests. The pod
host name is the site host name, used as SMTP EHLO name.

nginx trusts `X-Forwarded-For` from `10.0.2.0/24` and `127.0.0.1`, so it logs and filters on the
real client address. PHP gets `HTTPS on` and port 443 from nginx.

## Components

| Container | Image | Role |
| --- | --- | --- |
| `nginx-app` | `docker.io/nginx`, stable branch | web server, reads `/app` only |
| `php-fpm-app` | `ghcr.io/stephdl/lemp-php8.x` | PHP-FPM of the selected version |
| `cron-app` | same image as `php-fpm-app` | cron jobs of the site |
| `mariadb-app` | `docker.io/mariadb`, LTS branch | databases |
| `phpmyadmin-app` | `docker.io/phpmyadmin`, fpm variant | phpMyAdmin FPM, its files are mounted read only in `nginx-app` |

`phpmyadmin-app` runs only when `phpmyadmin_enabled` is on.

### PHP images

The module builds one image per PHP minor, from `docker.io/php:8.x-fpm-trixie`, tagged like the
module: `ghcr.io/stephdl/lemp-php8.4:<module version>`. It adds the PHP extensions of ns8-lamp,
composer, msmtp, cron and the admin tools: git, curl, wget, rsync, ssh, ftp, zip, unzip, vim,
nano, tree, pwgen and the mariadb client. The build fails if an extension is missing or lacks a
shared library.

No stable release of igbinary, imagick, imap, memcached and msgpack supports PHP 8.6 yet. Their
commits are pinned in `php86_extension_pins` in `build-images.sh` and passed to the 8.6 build
only. The 8.6 build also has its own installer, `php86_extension_installer_image`, because the
old one needs pecl, which the 8.6 image no longer has. Delete the array and its `--build-arg`
when stable releases exist.

`configure-module` and the update pull only the selected version. `lemp-clean-php-images`
removes the other PHP images after the restart.

The entrypoint copies `index.php` and `phpinfo.php` into an empty `app` volume, never into an
existing site. For `cron-app`, it writes the `LEMP_*` variables to a private file read by each
job, and sends the job output to the container log through a pipe.

### Systemd units

`lemp.service` creates the pod. It requires `mariadb-app`, `php-fpm-app`, `nginx-app` and
`cron-app`, and wants `phpmyadmin-app`. MariaDB starts first and waits for its health check.
Before PHP-FPM starts, `discover-smarthost` and `discover-ldap` write the smarthost and LDAP
settings to private env files.

## Configuration files

```mermaid
flowchart TD
    S["module settings"] --> R["lemp-render-config"]
    R --> G["generated files<br/>50-ns8.*, default.conf"]
    U["custom files<br/>90-custom.*, custom.d, crontab"] --> X
    G --> X["staging copy"]
    X --> K{"tests in throwaway containers<br/>nginx -t, php-fpm --test,<br/>php, mariadbd --help"}
    K -- "fail" --> E["action stops,<br/>running site unchanged"]
    K -- "ok" --> W["files written,<br/>containers restarted"]
```

`lemp-render-config` writes the files of the module from its settings. It creates each custom file
once and never overwrites it. The custom files load after the generated ones, so they win.

| Generated file | Custom file | Mounted in |
| --- | --- | --- |
| `php/php.d/50-ns8.ini` | `php/php.d/90-custom.ini` | `/etc/lemp/php.d`, PHP-FPM and cron |
| `php/fpm.d/50-ns8.conf` | `php/fpm.d/90-custom.conf` | `/etc/lemp/fpm.d`, PHP-FPM |
| `mariadb/50-ns8.cnf` | `mariadb/90-custom.cnf` | `/etc/mysql/conf.d` |
| `nginx/default.conf` | `nginx/custom.d/*.conf` | `/etc/nginx/conf.d`, `/etc/nginx/lemp-custom.d` |
| `phpmyadmin/zz-docker.conf` | none | phpMyAdmin FPM pool on port 9001 |
| none | `crontab` | `/etc/lemp/crontab`, cron |

`configure-module` runs the tests before it saves any setting. The PHP test fails on any PHP
warning, since PHP accepts a bad ini line with a warning only. The four tests run side by side.

The PHP-FPM pool passes the `LEMP_DB_*` variables to PHP, and the `LEMP_LDAP_*` ones only when a
user domain is bound.

## Database accounts

`create-module` writes a random `root` password. `lemp-apply-db` creates the site database in
`utf8mb4`, the site user with all rights on it, and the `admin` user with all rights and the
grant option. The SQL goes through stdin, so passwords never show on a command line. It runs at
each configuration and sets `DB_PASSWORD_SET` and `ADMIN_PASSWORD_SET` once MariaDB has the
passwords.

A password is written to `secrets/` before MariaDB applies it: a failed run retries with the
same value.

## Backup and restore

```mermaid
flowchart LR
    M[("mariadb-app")] -- "mariadb-dump --all-databases" --> D["state/lemp.sql"]
    D --> R["Restic backup"]
    V[("app volume")] --> R
    S["secrets, custom files, crontab"] --> R
```

Before the backup, `module-dump-state` dumps every database, with routines, events and the
accounts. `module-cleanup-state` deletes the dump after. The backup also holds the `app` volume,
the secrets and the custom files. The `mariadb-data` volume and the generated files are not
backed up: they are rebuilt.

`restore-module` copies the settings and the phpMyAdmin path back, then loads the dump in a
temporary MariaDB container with no network. It sets the health check accounts again, since the
dump brings those of the source. Then it runs `configure-module` with the settings of the source,
without passwords: the restored secrets keep them. `clone-module` does the same, for a clone and for
a move. The request comes from `lemp_copy.py`, always with Let's Encrypt off.

`configure-module` accepts the host and the user domain already saved, without a check: a copy may
share the host of its source, and its domain may be missing. A new host used elsewhere, or a new
domain that is not in the cluster, is refused.

## Events and update

`smarthost-changed` restarts `php-fpm-app` and `cron-app`, which read their env files at start.

`lemp-domain-changed` handles `user-domain-changed` and `service-ldap-changed`. An internal domain
that comes back sends only the second one. The script binds the domain, because the core refuses to
bind a missing one, and waits for the LDAP proxy to give it a port. Then it restarts the same
containers, only if the credentials are not the same. It binds only when needed: a bind makes the
account providers send `service-ldap-changed` again.

`update-module.d` runs in order:

| Step | Does |
| --- | --- |
| `10normalize_settings` | gives a random phpMyAdmin path to old instances, moves an old InnoDB size to the custom file, brings settings back in range |
| `20restart` | pulls the PHP image, writes the files, restarts the containers, removes old PHP images |

## Actions

| Action | Does |
| --- | --- |
| `create-module` | random root password, empty secrets files |
| `configure-module` | validates, tests the files, sets the route, the environment, the passwords, the user domain, pulls PHP, restarts, applies the database |
| `get-configuration` | reads the settings, the user domains, the smarthost state and the versions, never a password |
| `reset-permissions` | gives `/app` back to `www-data`, `755` folders and `644` files |
| `clone-module`, `restore-module` | copy and restore |
| `destroy-module` | releases the user domain |
