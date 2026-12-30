# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the person who builds and runs the web site: upload the files, connect the
database, set up WordPress, add cron jobs and nginx rules. The module has no FTP account: you work
from a shell on the NS8 node, so you need SSH access to it. Your administrator gives you the
instance name, like `lemp1`, and the host name of the site.

The settings of the module, PHP limits and passwords, are in the [admin guide](admin-guide.md).

## Where the files go

```mermaid
flowchart LR
    Y["You, SSH on the node"] -- "runagent ... podman exec<br/>-u www-data" --> P["php-fpm-app<br/>git, curl, composer, rsync"]
    P -- "write" --> V[("app volume<br/>/app")]
    C["cron-app"] -- "write" --> V
    N["nginx-app"] -- "read only" --> V
    W[Visitors] --> N
```

The site lives in the `app` volume, on `/app`. `php-fpm-app` and `cron-app` can write to it.
`nginx-app` only reads it, and has no git, curl or composer. So always add files through
`php-fpm-app`, even for a static site. nginx then serves the static files itself.

With a `document_root`, like `public` for Laravel or Symfony, nginx serves `/app/public`. The
rest of `/app` stays out of the web.

## Upload the site

Open a shell as `www-data`:

```sh
runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
```

Then download the site with git, wget, curl, rsync, sftp, ftp or composer:

```sh
git clone https://example.org/my/site.git .
```

The PHP image also has zip, unzip, nano, vim, tree and the mariadb client.

A fresh instance has an `index.php` and a `phpinfo.php` page. Delete them once the site is in.
`phpinfo.php` hides the Environment and Variables sections, which would show the database
password. Never call `phpinfo()` without arguments on a public page.

## Owner and modes

| What | Value | Why |
| --- | --- | --- |
| Owner | `www-data:www-data` (uid and gid 33) | PHP-FPM and cron run as this user, and write uploads, cache and updates |
| Files | `644` | nginx runs as `nginx` (uid 101) and needs to read them |
| Folders | `755` | same reason |
| Secrets read by PHP only | `600` | like `wp-config.php`, nginx never serves them |

A static file at `600` answers 403: nginx cannot read it.

A shell opened without `-u www-data` runs as root, and the files it creates belong to root. To fix
the owner and the modes of the whole site, ask for **Reset permissions** in Settings, under
Site files, or run:

```sh
api-cli run module/lemp1/reset-permissions
```

It sets the owner, `755` on folders and `644` on files, for all of `/app`. A file that was
executable, like a script run by cron, gets `755`. It works even when the site is stopped. Run
`chmod 600` again on the secrets you keep at `600`.

## Database

The module creates the site database and its user. PHP reads them in these variables:

```text
LEMP_DB_HOST  LEMP_DB_PORT  LEMP_DB_NAME  LEMP_DB_USER  LEMP_DB_PASSWORD
```

The host is `127.0.0.1` and the port `3306`. In an installer that asks for them, use these values.

For a web interface, open phpMyAdmin. Its link is on the Status page of the module, on a random
path like `https://www.example.org/07e1b87c3fa2/`. Log in with the `admin` account to create other
databases or users, or with the site user to see the site database only.

From the shell of the site:

```sh
mariadb -h "$LEMP_DB_HOST" -u "$LEMP_DB_USER" -p"$LEMP_DB_PASSWORD" "$LEMP_DB_NAME"
```

## WordPress

1. Ask your administrator to set the nginx preset to **WordPress**, in Settings under Web server.

2. Open a shell as `www-data` and download WordPress:

   ```sh
   runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
   rm -f index.php phpinfo.php
   curl -sL https://wordpress.org/latest.tar.gz | tar xz --strip-components=1
   ```

3. In the same shell, create `wp-config.php` with [WP-CLI](https://wp-cli.org/):

   ```sh
   curl -sLo /tmp/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
   php /tmp/wp config create --dbname="$LEMP_DB_NAME" --dbuser="$LEMP_DB_USER" \
       --dbpass="$LEMP_DB_PASSWORD" --dbhost="$LEMP_DB_HOST:$LEMP_DB_PORT" --skip-check
   ```

   This step is optional. Without it, the browser installer asks for the database name, user and
   password, with `127.0.0.1` as the host.

4. Open `https://www.example.org/` and finish the install: site title, admin user and password.
   Without Let's Encrypt, the certificate is self-signed and the browser shows a warning first.

With the preset, pretty permalinks work. WP-Cron and the Site Health loopback test work, because
the site reaches itself through Traefik. Mail goes through the cluster smarthost.

WP-CLI lives in `/tmp`, so it goes away when the container restarts. Download it again to use it.

## Cron

```mermaid
flowchart LR
    F["crontab file<br/>in the module state"] --> C["cron-app<br/>PHP image of the site"]
    C -- "runs as www-data" --> J["/app/cron.php"]
    C -- "output" --> L["journal"]
```

The cron jobs are in the `crontab` file of the module state directory. `cron-app` runs them with
the PHP image of the site. Backup, restore and clone keep the file.

```sh
runagent -m lemp1
vi crontab
```

Use the `/etc/cron.d` format, with a user field. Run PHP jobs as `www-data`:

```text
*/5 * * * * www-data php /app/cron.php
```

Apply it by saving the Settings page, or:

```sh
runagent -m lemp1 systemctl --user restart cron-app.service
```

Do not use `crontab -e` in a container: that crontab is lost at the next restart.

The jobs see the `LEMP_*` variables, and `mail()` works from them. Their output goes to the
journal:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=cron-app
```

## Mail

PHP `mail()` sends through the cluster smarthost, when your administrator enabled it. The sender
is the address set in Settings, or `noreply@<host>`.

## LDAP

When the administrator selects a user domain, PHP gets the bind credentials of that domain:

```text
LEMP_LDAP_HOST  LEMP_LDAP_PORT  LEMP_LDAP_SCHEMA  LEMP_LDAP_BASE  LEMP_LDAP_USER  LEMP_LDAP_PASS
```

The site must handle the LDAP login itself.

## Custom rules

Each service has a custom file in the module state directory. The module creates it once, with a
commented example, and never overwrites it. It loads after the module settings, so it wins.
Backup, restore and clone keep it.

| File | Service | Example |
| --- | --- | --- |
| `nginx/custom.d/*.conf` | nginx, inside the `server` block | `location /private/ { deny all; }` |
| `php/php.d/90-custom.ini` | PHP | `max_input_vars = 5000` |
| `php/fpm.d/90-custom.conf` | PHP-FPM pool, start with `[www]` | `pm.max_requests = 500` |
| `mariadb/90-custom.cnf` | MariaDB, start with `[mysqld]` | `max_connections = 300` |
| `crontab` | cron jobs | `*/5 * * * * www-data php /app/cron.php` |

Edit the files from the module environment:

```sh
runagent -m lemp1
vi php/php.d/90-custom.ini
```

Then save the Settings page, or run `configure-module` again. The module tests nginx, PHP-FPM,
PHP and MariaDB with the new files before the restart. A broken file stops the action, with the
error in the task log, and the running site keeps its configuration.

Check the applied values:

```sh
runagent -m lemp1 podman exec nginx-app nginx -T
runagent -m lemp1 podman exec php-fpm-app php -i
runagent -m lemp1 podman exec php-fpm-app php-fpm -tt
runagent -m lemp1 podman exec mariadb-app mariadbd --print-defaults
```

### From .htaccess to nginx

nginx never reads a `.htaccess` file, and never serves it. It can stay in the site. WordPress and
the frameworks that send every request to `index.php` need no rule: the preset does it.

Other rules go in a file of `nginx/custom.d/`, like `50-app.conf`:

| Apache `.htaccess` | nginx `custom.d` |
| --- | --- |
| `RewriteRule ^old/(.*)$ /new/$1 [R=301,L]` | `rewrite ^/old/(.*)$ /new/$1 permanent;` |
| `Require all denied` in `private/` | `location ^~ /private/ { deny all; }` |
| `RewriteRule ^article/([0-9]+)$ index.php?id=$1 [L]` | `location ~ ^/article/([0-9]+)$ { try_files $uri /index.php?id=$1; }` |

A `php_value` line is not for nginx. Put it in `php/php.d/90-custom.ini`, without the prefix:
`php_value max_input_vars 5000` becomes `max_input_vars = 5000`.

### nginx examples

Each block goes in a file of `nginx/custom.d/`.

**Password on a folder.** Create the password file first, `editor` being the user name:

```sh
runagent -m lemp1
printf 'editor:%s\n' "$(podman exec -i php-fpm-app openssl passwd -apr1 -stdin <<<'<password>')" > nginx/custom.d/htpasswd
```

Then the rule:

```nginx
location ^~ /admin-area/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/lemp-custom.d/htpasswd;
}
```

**One network only.** nginx trusts the client address sent by Traefik, so the real address is
checked:

```nginx
location ^~ /intranet/ {
    allow 192.168.1.0/24;
    deny all;
}
```

**Browser cache for static files.** The `wordpress` preset already does it:

```nginx
location ~* \.(?:css|js|png|jpe?g|gif|svg|webp|woff2?)$ {
    expires 30d;
    access_log off;
}
```

**Compression and security headers:**

```nginx
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;
add_header X-Frame-Options SAMEORIGIN always;
add_header X-Content-Type-Options nosniff always;
```

A `location` with its own `add_header` loses the headers set outside it: repeat them inside.

**Fixed answer for a monitoring probe:**

```nginx
location = /health { return 200 "ok\n"; }
```

## Logs

nginx writes each request with the real client address, and PHP its errors, to the journal:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=nginx-app
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=php-fpm-app
```
