# ns8-lemp

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

Hosten Sie eine PHP-Website auf [NethServer 8](https://github.com/NethServer/ns8-core), mit
nginx, PHP-FPM, MariaDB und phpMyAdmin. Jede Instanz bedient einen Hostnamen und besitzt eine
Datenbank für die Website. Wählen Sie eine PHP-Version und eine Vorlage für WordPress oder für
ein PHP-Framework, und behalten Sie Ihre eigenen Einstellungen für nginx, PHP und MariaDB über
Updates hinweg.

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

Die Website liegt im Volume `app`. PHP liest seine Datenbankeinstellungen aus den Variablen
`LEMP_DB_*`. phpMyAdmin verbirgt sich unter einem zufälligen Pfad. Cronjobs laufen in einem
eigenen Container mit dem PHP-Image der Website. PHP `mail()` sendet über den Smarthost des
Clusters.

## Dokumentation

- [Administrationshandbuch](docs/de/admin-guide.md): für den NS8-Administrator. Installation,
  Einstellungen, Passwörter, PHP-Grenzwerte, phpMyAdmin, E-Mail, LDAP, Backup, Update,
  Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für die Person, die die Website aufbaut. Dateien
  hochladen, Berechtigungen, Datenbank, WordPress, Cron, eigene Regeln für nginx und PHP.
- [Architektur](docs/de/architecture.md): Container, Images, erzeugte Dateien,
  Konfigurationstests, Backup und Aktionen.

## Schnellstart

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `lemp1`. Füllen Sie dann
die Seite Einstellungen aus, oder senden Sie das JSON über stdin, damit die Passwörter nicht in
der Shell-History landen:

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

Let's Encrypt benötigt für `host` einen gültigen öffentlichen Domainnamen, der auf den Knoten
zeigt. Setzen Sie `lets_encrypt` nur dann auf `true`. Öffnen Sie `https://www.example.org/`:
eine frische Instanz zeigt eine Seite `index.php` und eine Seite `phpinfo.php`. Folgen Sie dann
dem [Benutzerhandbuch](docs/de/user-guide.md), um die Website hochzuladen.

## Bekannte Einschränkungen

- Eine Website und ein Hostname pro Instanz.
- Kein FTP- oder SFTP-Konto für die Website. Dateien gelangen über eine Shell auf dem Knoten
  hinein.
- Kein `.htaccess`: Regeln gehören in nginx-Dateien, siehe das Benutzerhandbuch.
- Das Speichern der Einstellungen startet alle Container neu: die Website ist für einige
  Sekunden nicht erreichbar.
- `db_name` und `db_user` können nach der ersten Konfiguration nicht mehr geändert werden.

## Tests

Die Robot-Framework-Tests in [tests/](tests/) installieren das Modul und prüfen die
Einstellungen, die Passwörter, phpMyAdmin und seinen zufälligen Pfad, die WordPress-Vorlage, die
eigenen Dateien, das Zurücksetzen der Berechtigungen, Cron, den Backup-Dump, die
PHP-Grenzwerte, die fünf PHP-Versionen und das Entfernen.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/lemp:latest
```

Die Unit-Tests in [tests/unit/](tests/unit/) prüfen die Regeln der Einstellungen, das Muster des
Dokumentenstamms, die erzeugten Dateien für nginx, PHP und MariaDB und den Schritt für die
PHP-Grenzwerte. Sie benötigen nur podman und laufen mit Python 3.11 und 3.13.

```sh
tests/unit/run.sh
```

Die CI führt sie vor jedem Image-Build aus, und ein Fehler bricht den Build ab. Nach dem
Image-Build führt sie dann das Szenario `install` auf einem QEMU-Knoten aus.

## Übersetzungen

Die Oberfläche ist ins Englische, Französische, Italienische, Deutsche, Spanische,
Portugiesische, brasilianische Portugiesisch, Baskische, Niederländische und Arabische
übersetzt, in `ui/public/i18n/<lang>/translation.json`. Diese README und die Seiten in `docs/`
sind ins Französische, Spanische, Italienische und Deutsche übersetzt, in `README.<lang>.md`
und `docs/<lang>/`.
