# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für die Person, die die Website aufbaut und betreibt: Dateien hochladen, die
Datenbank anbinden, WordPress einrichten, Cronjobs und nginx-Regeln hinzufügen. Das Modul hat
kein FTP-Konto: Sie arbeiten in einer Shell auf dem NS8-Knoten, daher benötigen Sie SSH-Zugriff
darauf. Ihr Administrator gibt Ihnen den Namen der Instanz, etwa `lemp1`, und den Hostnamen der
Website.

Die Einstellungen des Moduls, PHP-Grenzwerte und Passwörter, stehen im
[Administrationshandbuch](admin-guide.md).

## Wohin die Dateien gehören

```mermaid
flowchart LR
    Y["You, SSH on the node"] -- "runagent ... podman exec<br/>-u www-data" --> P["php-fpm-app<br/>git, curl, composer, rsync"]
    P -- "write" --> V[("app volume<br/>/app")]
    C["cron-app"] -- "write" --> V
    N["nginx-app"] -- "read only" --> V
    W[Visitors] --> N
```

Die Website liegt im Volume `app`, unter `/app`. `php-fpm-app` und `cron-app` können darin
schreiben. `nginx-app` liest es nur und hat weder git, curl noch composer. Fügen Sie Dateien
daher immer über `php-fpm-app` hinzu, auch bei einer statischen Website. nginx liefert die
statischen Dateien dann selbst aus.

Mit einem `document_root` wie `public` bei Laravel oder Symfony liefert nginx `/app/public` aus.
Der Rest von `/app` ist nicht über das Web erreichbar.

## Die Website hochladen

Öffnen Sie eine Shell als `www-data`:

```sh
runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
```

Laden Sie dann die Website mit git, wget, curl, rsync, sftp, ftp oder composer herunter:

```sh
git clone https://example.org/my/site.git .
```

Das PHP-Image enthält außerdem zip, unzip, nano, vim, tree und den mariadb-Client.

Eine frische Instanz hat eine Seite `index.php` und eine Seite `phpinfo.php`. Löschen Sie sie,
sobald die Website vorhanden ist. `phpinfo.php` blendet die Abschnitte Environment und Variables
aus, die das Datenbankpasswort anzeigen würden. Rufen Sie `phpinfo()` niemals ohne Argumente auf
einer öffentlichen Seite auf.

## Eigentümer und Rechte

| Was | Wert | Warum |
| --- | --- | --- |
| Eigentümer | `www-data:www-data` (uid und gid 33) | PHP-FPM und cron laufen als dieser Benutzer und schreiben Uploads, Cache und Updates |
| Dateien | `644` | nginx läuft als `nginx` (uid 101) und muss sie lesen können |
| Ordner | `755` | aus demselben Grund |
| Geheimnisse, die nur PHP liest | `600` | wie `wp-config.php`, nginx liefert sie niemals aus |

Eine statische Datei mit `600` antwortet mit 403: nginx kann sie nicht lesen.

Eine Shell, die ohne `-u www-data` geöffnet wird, läuft als root, und die darin erstellten
Dateien gehören root. Um Eigentümer und Rechte der gesamten Website zu korrigieren, lösen Sie
in den Einstellungen unter Dateien der Website **Berechtigungen zurücksetzen** aus, oder führen
Sie aus:

```sh
api-cli run module/lemp1/reset-permissions
```

Der Befehl setzt den Eigentümer, `755` für Ordner und `644` für Dateien, für ganz `/app`. Eine
Datei, die ausführbar war, etwa ein von cron ausgeführtes Skript, erhält `755`. Er
funktioniert auch, wenn die Website gestoppt ist. Führen Sie `chmod 600` erneut für die
Geheimnisse aus, die Sie auf `600` halten.

## Datenbank

Das Modul erstellt die Datenbank der Website und ihren Benutzer. PHP liest sie aus diesen
Variablen:

```text
LEMP_DB_HOST  LEMP_DB_PORT  LEMP_DB_NAME  LEMP_DB_USER  LEMP_DB_PASSWORD
```

Der Host ist `127.0.0.1` und der Port `3306`. Verwenden Sie diese Werte in einem
Installationsprogramm, das danach fragt.

Als Weboberfläche öffnen Sie phpMyAdmin. Der Link steht auf der Seite Status des Moduls, unter
einem zufälligen Pfad wie `https://www.example.org/07e1b87c3fa2/`. Melden Sie sich mit dem Konto
`admin` an, um weitere Datenbanken oder Benutzer anzulegen, oder mit dem Website-Benutzer, um
nur die Datenbank der Website zu sehen.

Aus der Shell der Website:

```sh
mariadb -h "$LEMP_DB_HOST" -u "$LEMP_DB_USER" -p"$LEMP_DB_PASSWORD" "$LEMP_DB_NAME"
```

## WordPress

1. Bitten Sie Ihren Administrator, in den Einstellungen unter Webserver die nginx-Vorlage auf
   **WordPress** zu setzen.

2. Öffnen Sie eine Shell als `www-data` und laden Sie WordPress herunter:

   ```sh
   runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
   rm -f index.php phpinfo.php
   curl -sL https://wordpress.org/latest.tar.gz | tar xz --strip-components=1
   ```

3. Erstellen Sie in derselben Shell `wp-config.php` mit [WP-CLI](https://wp-cli.org/):

   ```sh
   curl -sLo /tmp/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
   php /tmp/wp config create --dbname="$LEMP_DB_NAME" --dbuser="$LEMP_DB_USER" \
       --dbpass="$LEMP_DB_PASSWORD" --dbhost="$LEMP_DB_HOST:$LEMP_DB_PORT" --skip-check
   ```

   Dieser Schritt ist optional. Ohne ihn fragt das Installationsprogramm im Browser nach dem
   Namen der Datenbank, dem Benutzer und dem Passwort, mit `127.0.0.1` als Host.

4. Öffnen Sie `https://www.example.org/` und schließen Sie die Installation ab: Titel der
   Website, Administratorbenutzer und Passwort. Ohne Let's Encrypt ist das Zertifikat
   selbstsigniert, und der Browser zeigt zuerst eine Warnung.

Mit der Vorlage funktionieren sprechende Permalinks. WP-Cron und der Loopback-Test von Site
Health (Website-Zustand) funktionieren, weil die Website sich selbst über Traefik erreicht.
E-Mails gehen über den Smarthost des Clusters.

WP-CLI liegt in `/tmp` und verschwindet daher, wenn der Container neu startet. Laden Sie es
erneut herunter, um es zu verwenden.

## Cron

```mermaid
flowchart LR
    F["crontab file<br/>in the module state"] --> C["cron-app<br/>PHP image of the site"]
    C -- "runs as www-data" --> J["/app/cron.php"]
    C -- "output" --> L["journal"]
```

Die Cronjobs stehen in der Datei `crontab` im State-Verzeichnis des Moduls. `cron-app` führt sie
mit dem PHP-Image der Website aus. Backup, Wiederherstellung und Klonen behalten die Datei.

```sh
runagent -m lemp1
vi crontab
```

Verwenden Sie das Format von `/etc/cron.d`, mit einem Benutzerfeld. Führen Sie PHP-Jobs als
`www-data` aus:

```text
*/5 * * * * www-data php /app/cron.php
```

Wenden Sie die Änderung an, indem Sie die Seite Einstellungen speichern, oder mit:

```sh
runagent -m lemp1 systemctl --user restart cron-app.service
```

Verwenden Sie in einem Container nicht `crontab -e`: diese Crontab geht beim nächsten Neustart
verloren.

Die Jobs sehen die Variablen `LEMP_*`, und `mail()` funktioniert aus ihnen heraus. Ihre Ausgabe
geht ins Journal:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=cron-app
```

## E-Mail

PHP `mail()` sendet über den Smarthost des Clusters, wenn Ihr Administrator ihn aktiviert hat.
Der Absender ist die in den Einstellungen festgelegte Adresse, oder `noreply@<host>`.

## LDAP

Wenn der Administrator eine Benutzerdomäne auswählt, erhält PHP die Bind-Zugangsdaten dieser
Domäne:

```text
LEMP_LDAP_HOST  LEMP_LDAP_PORT  LEMP_LDAP_SCHEMA  LEMP_LDAP_BASE  LEMP_LDAP_USER  LEMP_LDAP_PASS
```

Die Website muss die LDAP-Anmeldung selbst umsetzen.

## Eigene Regeln

Jeder Dienst hat eine eigene Datei im State-Verzeichnis des Moduls. Das Modul erstellt sie
einmal, mit einem auskommentierten Beispiel, und überschreibt sie niemals. Sie wird nach den
Moduleinstellungen geladen und hat daher Vorrang. Backup, Wiederherstellung und Klonen behalten
sie.

| Datei | Dienst | Beispiel |
| --- | --- | --- |
| `nginx/custom.d/*.conf` | nginx, innerhalb des Blocks `server` | `location /private/ { deny all; }` |
| `php/php.d/90-custom.ini` | PHP | `max_input_vars = 5000` |
| `php/fpm.d/90-custom.conf` | PHP-FPM-Pool, beginnt mit `[www]` | `pm.max_requests = 500` |
| `mariadb/90-custom.cnf` | MariaDB, beginnt mit `[mysqld]` | `max_connections = 300` |
| `crontab` | Cronjobs | `*/5 * * * * www-data php /app/cron.php` |

Bearbeiten Sie die Dateien aus der Umgebung des Moduls:

```sh
runagent -m lemp1
vi php/php.d/90-custom.ini
```

Speichern Sie dann die Seite Einstellungen, oder führen Sie `configure-module` erneut aus. Das
Modul testet nginx, PHP-FPM, PHP und MariaDB mit den neuen Dateien vor dem Neustart. Eine
fehlerhafte Datei bricht die Aktion ab, mit dem Fehler im Log der Aufgabe, und die laufende
Website behält ihre Konfiguration.

Die angewendeten Werte prüfen:

```sh
runagent -m lemp1 podman exec nginx-app nginx -T
runagent -m lemp1 podman exec php-fpm-app php -i
runagent -m lemp1 podman exec php-fpm-app php-fpm -tt
runagent -m lemp1 podman exec mariadb-app mariadbd --print-defaults
```

### Von .htaccess zu nginx

nginx liest niemals eine `.htaccess`-Datei und liefert sie niemals aus. Sie kann in der Website
bleiben. WordPress und die Frameworks, die jede Anfrage an `index.php` senden, benötigen keine
Regel: die Vorlage erledigt das.

Andere Regeln gehören in eine Datei in `nginx/custom.d/`, etwa `50-app.conf`:

| Apache `.htaccess` | nginx `custom.d` |
| --- | --- |
| `RewriteRule ^old/(.*)$ /new/$1 [R=301,L]` | `rewrite ^/old/(.*)$ /new/$1 permanent;` |
| `Require all denied` in `private/` | `location ^~ /private/ { deny all; }` |
| `RewriteRule ^article/([0-9]+)$ index.php?id=$1 [L]` | `location ~ ^/article/([0-9]+)$ { try_files $uri /index.php?id=$1; }` |

Eine Zeile mit `php_value` ist nicht für nginx. Setzen Sie sie ohne das Präfix in
`php/php.d/90-custom.ini`: `php_value max_input_vars 5000` wird zu `max_input_vars = 5000`.

### nginx-Beispiele

Jeder Block gehört in eine Datei in `nginx/custom.d/`.

**Passwort für einen Ordner.** Erstellen Sie zuerst die Passwortdatei, wobei `editor` der
Benutzername ist:

```sh
runagent -m lemp1
printf 'editor:%s\n' "$(podman exec -i php-fpm-app openssl passwd -apr1 -stdin <<<'<password>')" > nginx/custom.d/htpasswd
```

Dann die Regel:

```nginx
location ^~ /admin-area/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/lemp-custom.d/htpasswd;
}
```

**Nur ein Netzwerk.** nginx vertraut der von Traefik gesendeten Client-Adresse, daher wird die
echte Adresse geprüft:

```nginx
location ^~ /intranet/ {
    allow 192.168.1.0/24;
    deny all;
}
```

**Browser-Cache für statische Dateien.** Die Vorlage `wordpress` tut dies bereits:

```nginx
location ~* \.(?:css|js|png|jpe?g|gif|svg|webp|woff2?)$ {
    expires 30d;
    access_log off;
}
```

**Komprimierung und Sicherheits-Header:**

```nginx
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;
add_header X-Frame-Options SAMEORIGIN always;
add_header X-Content-Type-Options nosniff always;
```

Ein `location` mit eigenem `add_header` verliert die außerhalb gesetzten Header: wiederholen Sie
sie darin.

**Feste Antwort für eine Monitoring-Abfrage:**

```nginx
location = /health { return 200 "ok\n"; }
```

## Logs

nginx schreibt jede Anfrage mit der echten Client-Adresse ins Journal, und PHP seine Fehler:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=nginx-app
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=php-fpm-app
```
