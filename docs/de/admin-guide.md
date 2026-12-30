# Administrationshandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt. Die Person, die die
Website aufbaut, hat ein eigenes [Benutzerhandbuch](user-guide.md). Wie das Modul intern
funktioniert, steht in der [Architektur](architecture.md).

Die Beispiele verwenden die Instanz `lemp1`.

## Installation

Aus dem SoftwareCenter, oder auf dem Leader-Knoten:

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `lemp1`. Die Volumes `app`
und `mariadb-data` können bei der Installation auf eine zusätzliche Festplatte gelegt werden.
Mehrere Instanzen können auf einem Knoten laufen, jede mit eigenem Hostnamen.

## Seiten des Moduls

**Status** zeigt die Dienste, die Images, die Volumes, den Link zur Website und den Link zu
phpMyAdmin. Außerdem zeigt die Seite die laufenden Versionen von nginx, PHP, MariaDB und
phpMyAdmin.

**Einstellungen** enthält den Hostnamen, Let's Encrypt, den Dokumentenstamm, die nginx-Vorlage,
die PHP-Version und die Grenzwerte, die Datenbank, die Passwörter, phpMyAdmin, die
Benutzerdomäne, den E-Mail-Absender und **Berechtigungen zurücksetzen**. Ein abgelehntes
Zertifikat bricht das Speichern ab: keine Einstellung ändert sich.

**Über** zeigt die Modulversion.

## Einstellungen

Füllen Sie die Seite Einstellungen aus, oder senden Sie das JSON über stdin, damit die
Passwörter nicht in der Shell-History landen:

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

Lesen Sie die Einstellungen mit `api-cli run module/lemp1/get-configuration`. Der Befehl gibt
niemals ein Passwort zurück, sondern nur, ob eines gesetzt ist.

Jedes Feld ist erforderlich, außer `db_password` und `admin_password`.

Das Speichern der Einstellungen startet alle Container des Moduls neu, die Website ist daher für
einige Sekunden nicht erreichbar. Vorher testet das Modul die neuen Dateien für nginx, PHP und
MariaDB in Wegwerf-Containern. Eine abgelehnte Datei bricht die Aktion ab, und die laufende
Website behält ihre Konfiguration.

### Felder

- `host`: Hostname der Website, mit mindestens einem Punkt. Er darf nicht von einer anderen
  Route in Traefik verwendet werden. HTTP wird immer auf HTTPS umgeleitet.
- `lets_encrypt`: ein Let's-Encrypt-Zertifikat anfordern (true/false).
- `php_version`: eine der PHP-Versionen, die die Seite Einstellungen anbietet, wie `8.4`. Der
  Knoten lädt nur die ausgewählte Version und entfernt die anderen.
- `document_root`: Unterverzeichnis von `/app`, das nginx ausliefert, wie `public` bei Laravel
  oder Symfony. Leer für `/app`. Es kann `/app` nicht verlassen.
- `nginx_preset`: `generic` oder `wordpress`, siehe unten.
- `php_memory_limit`, `php_upload_max_filesize`, `php_max_execution_time`,
  `fpm_pm_max_children`: die PHP-Grenzwerte, siehe unten.
- `php_timezone`: Zeitzone von PHP, wie `Europe/Paris`.
- `phpmyadmin_enabled`: phpMyAdmin unter seinem zufälligen Pfad bereitstellen (true/false).
- `db_name`, `db_user`: Datenbank und Benutzer der Website. Buchstaben, Ziffern und `_`, bis zu
  64 und 32 Zeichen. `root`, `admin`, `mysql`, `mariadb.sys` und `healthcheck` werden als
  Benutzer abgelehnt. Sie können nach der ersten Konfiguration nicht mehr geändert werden.
- `db_password`, `admin_password`: Passwörter des Website-Benutzers und des MariaDB-Kontos
  `admin`. Bei der ersten Konfiguration erforderlich. Lassen Sie sie später weg, um die
  aktuellen zu behalten. Mindestens 8 Zeichen, mit einem Kleinbuchstaben, einem
  Großbuchstaben, einer Ziffer und einem Symbol.
- `user_domain`: Benutzerdomäne, deren Bind-Zugangsdaten an PHP gehen. Leer für keine.
- `mail_from`: Absender von PHP `mail()`. Leer bedeutet `noreply@<host>`.

### PHP 8.6

PHP 8.6 ist experimentell: fünf Erweiterungen stammen aus unveröffentlichten Commits, und das
Image ist thread-safe.

PHP 8.6 verwendet standardmäßig strengere Sitzungs-Cookies. `session.cookie_httponly` steht auf
On, `session.cookie_samesite` auf Lax und `session.use_strict_mode` auf On. Bei PHP 8.5 sind sie
Off, leer und Off. Eine Anmeldung, die per POST von einer anderen Website zurückkommt, etwa bei
SSO oder einer Zahlungsseite, kann ihre Sitzung verlieren. Ändern Sie die Werte in
`php/php.d/90-custom.ini`.

Das 8.6-Image ist thread-safe (ZTS), die anderen Images sind es nicht. Eine eigene Erweiterung
muss dafür neu gebaut werden. Fünf Erweiterungen stammen aus unveröffentlichten Commits:
igbinary, imagick, imap, memcached und msgpack.

### PHP-Grenzwerte

Die Seite Einstellungen zeigt für diese Werte Schieberegler.

| Einstellung | Bereich | Standard |
| --- | --- | --- |
| `php_memory_limit` | 128M bis 4096M, größer als das Upload-Limit | 512M |
| `php_upload_max_filesize` | 2M bis 2048M | 100M |
| `php_max_execution_time` | 0 bis 3600 Sekunden, 0 für unbegrenzt | 600 |
| `fpm_pm_max_children` | 1 bis 100 | 10 |

Das Upload-Limit setzt auch `post_max_size`, die Body-Größe von nginx und das Upload-Limit von
phpMyAdmin. Ohne Begrenzung der Ausführungszeit stoppt PHP das Skript nie. nginx wartet
trotzdem höchstens einen Tag, und phpMyAdmin behält seine eigenen 600 Sekunden.

Ein Update bringt Werte einer älteren Version wieder in diese Bereiche und protokolliert jede
Änderung.

### nginx-Vorlagen

- `generic`: jeder unbekannte Pfad geht an `index.php`. Das passt zu den meisten
  PHP-Frameworks.
- `wordpress`: dasselbe, zusätzlich mit WordPress-Härtung. `xmlrpc.php` und `wp-config.php`
  werden verweigert, PHP-Dateien unter `wp-content/uploads/` werden niemals ausgeführt, und der
  Browser speichert statische Dateien 30 Tage lang im Cache.

In beiden Vorlagen werden versteckte Dateien wie `.htaccess`, `.git` und `.env` niemals
ausgeliefert. `.well-known/` wird weiterhin ausgeliefert, für Let's Encrypt und andere
Werkzeuge.

## Datenbank

Das Modul erstellt die Datenbank der Website und ihren Benutzer, mit allen Rechten nur auf
dieser Datenbank. Das Konto `admin` hat alle Rechte auf allen Datenbanken. Geben Sie es jedem,
der in phpMyAdmin weitere Datenbanken oder Benutzer anlegen muss.

Das MariaDB-Konto `root` funktioniert nur innerhalb von `mariadb-app`, mit einem zufälligen
Passwort. Das Modul verwendet es für Dumps und Kontoänderungen.

Der InnoDB-Buffer-Pool belegt 5% des Arbeitsspeichers des Knotens, zwischen 128 MiB und 1 GiB.
Um ihn zu ändern, setzen Sie `innodb_buffer_pool_size` in `mariadb/90-custom.cnf`. Ein Update
verschiebt eine in einer älteren Version gesetzte Größe in diese Datei.

## phpMyAdmin

```mermaid
flowchart LR
    B[Browser] -- "https://host/07e1b87c3fa2/" --> N["nginx-app"]
    N -- "FastCGI :9001" --> A["phpmyadmin-app"]
    A --> M[("mariadb-app")]
    X["Bots scanning<br/>/phpmyadmin/"] -. "reach the site,<br/>not phpMyAdmin" .-> N
```

phpMyAdmin wird unter einem zufälligen Pfad der Website bereitgestellt, etwa
`https://www.example.org/07e1b87c3fa2/`. Die Seite Status zeigt den Link. Bots, die
`/phpmyadmin/` scannen, finden es nicht.

Der Pfad ändert sich jedes Mal, wenn phpMyAdmin in den Einstellungen eingeschaltet wird, sodass
ein bekannt gewordener Pfad nicht mehr funktioniert. Andere Änderungen, ein Klon, ein
Verschieben oder eine Wiederherstellung behalten ihn.

```sh
api-cli run module/lemp1/get-configuration | jq -r .phpmyadmin_path
```

Um phpMyAdmin stärker zu schützen, installieren Sie
[CrowdSec](https://github.com/NethServer/ns8-crowdsec) auf dem Knoten: es sperrt die Clients,
die die Website scannen. Schalten Sie phpMyAdmin aus, wenn niemand es verwendet. Eine
fehlgeschlagene Anmeldung bei phpMyAdmin antwortet mit 200, daher bemerkt CrowdSec das Erraten
von Passwörtern auf der Anmeldeseite nicht. Der zufällige Pfad und ein starkes Passwort für
`admin` sind der eigentliche Schutz.

## E-Mail

PHP `mail()` und die Cronjobs senden mit msmtp über den Smarthost des Clusters, wenn der
Smarthost aktiviert ist. Der SMTP-EHLO-Name ist der Hostname. Eine Änderung des Smarthosts
startet PHP-FPM und cron neu, damit sie ihn erneut lesen.

## LDAP

Setzen Sie `user_domain`, um die Bind-Zugangsdaten einer Benutzerdomäne in den Variablen
`LEMP_LDAP_*` an PHP zu übergeben. Die Website muss die LDAP-Anmeldung selbst umsetzen. Wenn
sich das Bind-Passwort der Domäne ändert, werden PHP-FPM und cron neu gestartet, um es zu
erhalten.

Wenn die Benutzerdomäne aus dem Cluster entfernt wird, erhält PHP keine LDAP-Zugangsdaten. Die
Seite Einstellungen behält die Domäne und zeigt eine Warnung. Wenn die Domäne zurückkommt,
erhält PHP sie wieder, ohne dass etwas zu tun ist.

## Backup, Wiederherstellung und Klonen

Das Backup enthält einen Dump aller Datenbanken mit den MariaDB-Konten, sodass die Passwörter
gleich bleiben. Außerdem enthält es das Volume `app`, die Geheimnisse und die eigenen Dateien.

Eine Wiederherstellung, ein Klonen und ein Verschieben ergeben eine identische Kopie: derselbe
Hostname, dieselben Einstellungen, Daten und Passwörter. Auch eine Benutzerdomäne, die nicht im
Cluster ist, bleibt erhalten.

Ein Klon, oder eine Wiederherstellung neben einem laufenden Original, teilt sich den Hostnamen
mit diesem, und jede der beiden Instanzen kann antworten. Entfernen Sie eine davon, oder legen
Sie in den Einstellungen für eine davon einen neuen Hostnamen fest.

Eine Wiederherstellung, ein Klonen und ein Verschieben schalten Let's Encrypt aus, weil das DNS
möglicherweise noch auf den alten Knoten zeigt. Schalten Sie es in den Einstellungen wieder
ein, wenn der Hostname auf den neuen zeigt.

## Update

Ein Update lädt das PHP-Image der neuen Modulversion, schreibt die Konfigurationsdateien neu und
startet die Container neu. Es entfernt die PHP-Images, die nicht mehr verwendet werden.

MariaDB aktualisiert seine eigenen Tabellen, wenn sich seine Version ändert. Renovate verfolgt
jedes Image aus `build-images.sh`: MariaDB bleibt auf seinem LTS-Zweig, nginx auf seinem
Stable-Zweig und jedes PHP-Image auf seiner eigenen Minor-Version. Eine neue
PHP-Minor-Version wird von Hand hinzugefügt.

## Deinstallation

```sh
remove-module --no-preserve lemp1
```

Das Modul gibt die Benutzerdomäne frei. Der Core entfernt die Traefik-Route.

## Fehlerbehebung

Lesen Sie die Logs des Moduls in der NS8-Oberfläche, oder auf dem Knoten:

```sh
journalctl _UID=$(id -u lemp1) -f
```

Das Speichern der Einstellungen schlägt mit einem Konfigurationsfehler fehl: eine eigene Datei
ist fehlerhaft. Das Log der Aufgabe nennt den Dienst und die Zeile. Korrigieren Sie die Datei
und speichern Sie erneut.

Die Website antwortet bei einer statischen Datei mit 403: nginx kann sie nicht lesen. Führen Sie
**Berechtigungen zurücksetzen** aus.

`db_password_required` oder `admin_password_required`: die erste Konfiguration benötigt beide
Passwörter.

`php_memory_limit_too_low`: das Speicherlimit muss größer als das Upload-Limit sein.
