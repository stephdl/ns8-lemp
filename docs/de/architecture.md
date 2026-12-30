# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-lemp intern funktioniert. Zur täglichen Nutzung des Moduls siehe das
[Administrationshandbuch](admin-guide.md).

## Netzwerk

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

Der Core vergibt einen TCP-Port. Der Pod veröffentlicht nginx damit auf `127.0.0.1` des Knotens,
hinter Traefik. Sonst ist nichts offen.

Der Pod verwendet slirp4netns mit `allow_host_loopback`: das Loopback des Knotens ist im Pod
`10.0.2.2`. Der Name `accountprovider` und der Hostname der Website zeigen darauf. So erreicht
PHP den LDAP-Proxy, und die Website erreicht sich selbst über Traefik, für WP-Cron und
Loopback-Tests. Der Hostname des Pods ist der Hostname der Website und dient als
SMTP-EHLO-Name.

nginx vertraut `X-Forwarded-For` von `10.0.2.0/24` und `127.0.0.1`, sodass es anhand der echten
Client-Adresse protokolliert und filtert. PHP erhält von nginx `HTTPS on` und den Port 443.

## Komponenten

| Container | Image | Rolle |
| --- | --- | --- |
| `nginx-app` | `docker.io/nginx`, Stable-Zweig | Webserver, liest nur `/app` |
| `php-fpm-app` | `ghcr.io/stephdl/lemp-php8.x` | PHP-FPM der ausgewählten Version |
| `cron-app` | dasselbe Image wie `php-fpm-app` | Cronjobs der Website |
| `mariadb-app` | `docker.io/mariadb`, LTS-Zweig | Datenbanken |
| `phpmyadmin-app` | `docker.io/phpmyadmin`, fpm-Variante | phpMyAdmin FPM, seine Dateien sind nur lesend in `nginx-app` eingehängt |

`phpmyadmin-app` läuft nur, wenn `phpmyadmin_enabled` eingeschaltet ist.

### PHP-Images

Das Modul baut ein Image pro PHP-Minor-Version, aus `docker.io/php:8.x-fpm-trixie`, getaggt wie
das Modul: `ghcr.io/stephdl/lemp-php8.4:<module version>`. Es fügt die PHP-Erweiterungen von
ns8-lamp, composer, msmtp, cron und die Admin-Werkzeuge hinzu: git, curl, wget, rsync, ssh,
ftp, zip, unzip, vim, nano, tree, pwgen und den mariadb-Client. Der Build schlägt fehl, wenn
eine Erweiterung fehlt oder ihr eine gemeinsam genutzte Bibliothek fehlt.

Noch unterstützt kein stabiles Release von igbinary, imagick, imap, memcached und msgpack PHP
8.6. Ihre Commits sind in `php86_extension_pins` in `build-images.sh` festgelegt und werden nur
an den 8.6-Build übergeben. Der 8.6-Build hat außerdem ein eigenes Installationsprogramm,
`php86_extension_installer_image`, weil das alte pecl benötigt, das das 8.6-Image nicht mehr
hat. Löschen Sie das Array und sein `--build-arg`, wenn stabile Releases existieren.

`configure-module` und das Update laden nur die ausgewählte Version. `lemp-clean-php-images`
entfernt nach dem Neustart die anderen PHP-Images.

Der Entrypoint kopiert `index.php` und `phpinfo.php` in ein leeres Volume `app`, niemals in eine
bestehende Website. Für `cron-app` schreibt er die Variablen `LEMP_*` in eine private Datei, die
jeder Job liest, und leitet die Ausgabe der Jobs über eine Pipe ins Log des Containers.

### Systemd-Units

`lemp.service` erstellt den Pod. Er benötigt `mariadb-app`, `php-fpm-app`, `nginx-app` und
`cron-app` und zieht `phpmyadmin-app` als optionale Abhängigkeit mit.
MariaDB startet zuerst und wartet auf seinen Health-Check. Bevor PHP-FPM startet, schreiben `discover-smarthost` und `discover-ldap` die
Smarthost- und LDAP-Einstellungen in private env-Dateien.

## Konfigurationsdateien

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

`lemp-render-config` schreibt die Dateien des Moduls aus seinen Einstellungen. Es erstellt jede
eigene Datei einmal und überschreibt sie niemals. Die eigenen Dateien werden nach den erzeugten
geladen und haben daher Vorrang.

| Erzeugte Datei | Eigene Datei | Eingehängt in |
| --- | --- | --- |
| `php/php.d/50-ns8.ini` | `php/php.d/90-custom.ini` | `/etc/lemp/php.d`, PHP-FPM und cron |
| `php/fpm.d/50-ns8.conf` | `php/fpm.d/90-custom.conf` | `/etc/lemp/fpm.d`, PHP-FPM |
| `mariadb/50-ns8.cnf` | `mariadb/90-custom.cnf` | `/etc/mysql/conf.d` |
| `nginx/default.conf` | `nginx/custom.d/*.conf` | `/etc/nginx/conf.d`, `/etc/nginx/lemp-custom.d` |
| `phpmyadmin/zz-docker.conf` | keine | phpMyAdmin-FPM-Pool auf Port 9001 |
| keine | `crontab` | `/etc/lemp/crontab`, cron |

`configure-module` führt die Tests aus, bevor es eine Einstellung speichert. Der PHP-Test
schlägt bei jeder PHP-Warnung fehl, weil PHP eine fehlerhafte ini-Zeile nur mit einer Warnung
akzeptiert. Die vier Tests laufen nebeneinander.

Der PHP-FPM-Pool gibt die Variablen `LEMP_DB_*` an PHP weiter, und die Variablen `LEMP_LDAP_*`
nur, wenn eine Benutzerdomäne gebunden ist.

## Datenbankkonten

`create-module` schreibt ein zufälliges `root`-Passwort. `lemp-apply-db` erstellt die Datenbank
der Website in `utf8mb4`, den Website-Benutzer mit allen Rechten darauf und den Benutzer `admin`
mit allen Rechten und der Grant-Option. Das SQL läuft über stdin, sodass Passwörter niemals auf
einer Befehlszeile erscheinen. Es läuft bei jeder Konfiguration und setzt `DB_PASSWORD_SET` und
`ADMIN_PASSWORD_SET`, sobald MariaDB die Passwörter hat.

Ein Passwort wird nach `secrets/` geschrieben, bevor MariaDB es anwendet: ein fehlgeschlagener
Lauf versucht es erneut mit demselben Wert.

## Backup und Wiederherstellung

```mermaid
flowchart LR
    M[("mariadb-app")] -- "mariadb-dump --all-databases" --> D["state/lemp.sql"]
    D --> R["Restic backup"]
    V[("app volume")] --> R
    S["secrets, custom files, crontab"] --> R
```

Vor dem Backup erstellt `module-dump-state` einen Dump aller Datenbanken, mit Routinen, Events
und den Konten. `module-cleanup-state` löscht den Dump danach. Das Backup enthält außerdem das
Volume `app`, die Geheimnisse und die eigenen Dateien. Das Volume `mariadb-data` und die
erzeugten Dateien werden nicht gesichert: sie werden neu aufgebaut.

`restore-module` kopiert die Einstellungen und den phpMyAdmin-Pfad zurück und lädt dann den Dump
in einem temporären MariaDB-Container ohne Netzwerk. Es setzt die Health-Check-Konten neu, weil
der Dump die Konten der Quelle mitbringt. Danach führt es `configure-module` mit den
Einstellungen der Quelle aus, ohne Passwörter: die wiederhergestellten Geheimnisse behalten
sie. `clone-module` tut dasselbe, für das Klonen und für das Verschieben. Die Anfrage stammt von
`lemp_copy.py`, immer mit ausgeschaltetem Let's Encrypt.

`configure-module` akzeptiert den bereits gespeicherten Host und die bereits gespeicherte
Benutzerdomäne ohne Prüfung: eine Kopie kann sich den Host ihrer Quelle teilen, und ihre Domäne
kann fehlen. Ein anderswo verwendeter neuer Host oder eine neue Domäne, die nicht im Cluster
ist, wird abgelehnt.

## Events und Update

`smarthost-changed` startet `php-fpm-app` und `cron-app` neu, die ihre env-Dateien beim Start
lesen.

`lemp-domain-changed` behandelt `user-domain-changed` und `service-ldap-changed`. Eine interne
Domäne, die zurückkommt, sendet nur das zweite. Das Skript bindet die Domäne, weil der Core es
ablehnt, eine fehlende zu binden, und wartet darauf, dass der LDAP-Proxy ihr einen Port gibt.
Dann startet es dieselben Container neu, aber nur, wenn sich die Zugangsdaten geändert haben. Es
bindet nur bei Bedarf: eine Bindung veranlasst die Account-Provider, erneut
`service-ldap-changed` zu senden.

`update-module.d` läuft in dieser Reihenfolge:

| Schritt | Funktion |
| --- | --- |
| `10normalize_settings` | gibt alten Instanzen einen zufälligen phpMyAdmin-Pfad, verschiebt eine alte InnoDB-Größe in die eigene Datei, bringt Einstellungen wieder in den Bereich |
| `20restart` | lädt das PHP-Image, schreibt die Dateien, startet die Container neu, entfernt alte PHP-Images |

## Aktionen

| Aktion | Funktion |
| --- | --- |
| `create-module` | zufälliges root-Passwort, leere Dateien für Geheimnisse |
| `configure-module` | validiert, testet die Dateien, setzt die Route, die Umgebung, die Passwörter und die Benutzerdomäne, lädt PHP, startet neu, wendet die Datenbank an |
| `get-configuration` | liest die Einstellungen, die Benutzerdomänen, den Zustand des Smarthosts und die Versionen, niemals ein Passwort |
| `reset-permissions` | gibt `/app` an `www-data` zurück, `755` für Ordner und `644` für Dateien |
| `clone-module`, `restore-module` | Kopie und Wiederherstellung |
| `destroy-module` | gibt die Benutzerdomäne frei |
