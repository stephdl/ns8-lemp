# ns8-lemp

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Host one PHP web site on [NethServer 8](https://github.com/NethServer/ns8-core), with nginx,
PHP-FPM, MariaDB and phpMyAdmin. Each instance serves one host name and owns one site database.
Pick a PHP version, a preset for WordPress or for a PHP framework, and keep your own
nginx, PHP and MariaDB settings across updates.

```mermaid
flowchart LR
    B[Browser] -- "https://host/" --> T["Traefik :443"]
    subgraph NS8["NS8 node"]
        T --> N
        subgraph Pod["rootless pod lemp"]
            N["nginx-app"] -- "FastCGI" --> P["php-fpm-app"]
            N -- "/random-path/" --> A["phpmyadmin-app"]
            P --> M[("mariadb-app")]
            A --> M
            C["cron-app"] --> M
        end
        P --- V[("app volume<br/>/app")]
        C --- V
        N -. "read only" .- V
    end
    P -- "mail()" --> S["cluster smarthost"]
```

The site lives in the `app` volume. PHP reads its database settings from `LEMP_DB_*` variables.
phpMyAdmin hides on a random path. Cron jobs run in their own container with the PHP image of the
site. PHP `mail()` sends through the cluster smarthost.

## Documentation

- [Admin guide](docs/admin-guide.md): for the NS8 administrator. Install, settings, passwords,
  PHP limits, phpMyAdmin, mail, LDAP, backup, update, troubleshooting.
- [User guide](docs/user-guide.md): for the person who builds the site. Upload the files,
  permissions, database, WordPress, cron, custom nginx and PHP rules.
- [Architecture](docs/architecture.md): containers, images, generated files, configuration tests,
  backup and actions.

## Quick start

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

The output of the command returns the instance name, for example `lemp1`. Then fill in the
Settings page, or send the JSON on stdin, so the passwords stay out of the shell history:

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

Let's Encrypt needs a valid public domain name for `host`, pointing to the node. Set
`lets_encrypt` to `true` only then. Open `https://www.example.org/`: a fresh instance shows an
`index.php` and a `phpinfo.php` page. Then follow the [user guide](docs/user-guide.md) to upload
the site.

## Known limits

- One site and one host name per instance.
- No FTP or SFTP account for the site. Files go in through a shell on the node.
- No `.htaccess`: rules go in nginx files, see the user guide.
- Saving the settings restarts every container: the site is down for a few seconds.
- `db_name` and `db_user` cannot change after the first configuration.

## Testing

The Robot Framework tests in [tests/](tests/) install the module and check the settings, the
passwords, phpMyAdmin and its random path, the WordPress preset, the custom files, the
permissions reset, cron, the backup dump, the PHP limits, the five PHP versions and the removal.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/lemp:latest
```

The unit tests in [tests/unit/](tests/unit/) check the settings rules, the document root pattern, the
generated nginx, PHP and MariaDB files, and the PHP limits step.
They need only podman and run on Python 3.11 and 3.13.

```sh
tests/unit/run.sh
```

The CI runs them before each image build, and a failure stops the build. It then runs the `install`
scenario on a QEMU node after the image build.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese, Basque, Dutch and Arabic, in `ui/public/i18n/<lang>/translation.json`. This README
and the pages of `docs/` are translated into French, Spanish, Italian and German, in
`README.<lang>.md` and `docs/<lang>/`.
