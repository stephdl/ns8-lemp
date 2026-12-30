# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi realizza e gestisce il sito web: caricare i file, collegare il database,
configurare WordPress, aggiungere job di cron e regole di nginx. Il modulo non ha account FTP:
si lavora da una shell sul nodo NS8, quindi occorre l'accesso SSH al nodo. L'amministratore
fornisce il nome dell'istanza, come `lemp1`, e il nome host del sito.

Le impostazioni del modulo, come i limiti di PHP e le password, sono descritte nella
[guida per l'amministratore](admin-guide.md).

## Dove vanno i file

```mermaid
flowchart LR
    Y["You, SSH on the node"] -- "runagent ... podman exec<br/>-u www-data" --> P["php-fpm-app<br/>git, curl, composer, rsync"]
    P -- "write" --> V[("app volume<br/>/app")]
    C["cron-app"] -- "write" --> V
    N["nginx-app"] -- "read only" --> V
    W[Visitors] --> N
```

Il sito risiede nel volume `app`, su `/app`. `php-fpm-app` e `cron-app` possono scriverci.
`nginx-app` può solo leggerlo, e non ha git, curl né composer. Quindi aggiungere sempre i file
tramite `php-fpm-app`, anche per un sito statico. I file statici vengono poi serviti
direttamente da nginx.

Con una `document_root`, come `public` per Laravel o Symfony, nginx serve `/app/public`. Il
resto di `/app` resta fuori dal web.

## Caricare il sito

Aprire una shell come `www-data`:

```sh
runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
```

Scaricare poi il sito con git, wget, curl, rsync, sftp, ftp o composer:

```sh
git clone https://example.org/my/site.git .
```

L'immagine PHP contiene anche zip, unzip, nano, vim, tree e il client mariadb.

Un'istanza nuova ha una pagina `index.php` e una `phpinfo.php`. Eliminarle quando il sito è
stato caricato. `phpinfo.php` nasconde le sezioni Environment e Variables, che mostrerebbero la
password del database. Non chiamare mai `phpinfo()` senza argomenti in una pagina pubblica.

## Proprietario e permessi

| Cosa | Valore | Motivo |
| --- | --- | --- |
| Proprietario | `www-data:www-data` (uid e gid 33) | PHP-FPM e cron girano con questo utente, e scrivono upload, cache e aggiornamenti |
| File | `644` | nginx gira come `nginx` (uid 101) e deve poterli leggere |
| Cartelle | `755` | stesso motivo |
| Segreti letti solo da PHP | `600` | come `wp-config.php`, nginx non li serve mai |

Un file statico con `600` risponde 403: nginx non può leggerlo.

Una shell aperta senza `-u www-data` gira come root, e i file che crea appartengono a root. Per
correggere il proprietario e i permessi dell'intero sito, usare **Ripristina i permessi** nelle
Impostazioni, sotto File del sito, oppure eseguire:

```sh
api-cli run module/lemp1/reset-permissions
```

Il comando imposta il proprietario, `755` sulle cartelle e `644` sui file, per tutto `/app`. Un
file che era eseguibile, come uno script eseguito da cron, riceve `755`. Funziona anche quando
il sito è fermo. Eseguire di nuovo `chmod 600` sui segreti che si tengono a `600`.

## Database

Il modulo crea il database del sito e il relativo utente. PHP li legge in queste variabili:

```text
LEMP_DB_HOST  LEMP_DB_PORT  LEMP_DB_NAME  LEMP_DB_USER  LEMP_DB_PASSWORD
```

L'host è `127.0.0.1` e la porta `3306`. In un programma di installazione che li richiede, usare
questi valori.

Per un'interfaccia web, aprire phpMyAdmin. Il suo link si trova nella pagina Stato del modulo,
su un percorso casuale come `https://www.example.org/07e1b87c3fa2/`. Accedere con l'account
`admin` per creare altri database o utenti, oppure con l'utente del sito per vedere solo il
database del sito.

Dalla shell del sito:

```sh
mariadb -h "$LEMP_DB_HOST" -u "$LEMP_DB_USER" -p"$LEMP_DB_PASSWORD" "$LEMP_DB_NAME"
```

## WordPress

1. Chiedere all'amministratore di impostare il preset nginx su **WordPress**, nelle
   Impostazioni sotto Server web.

2. Aprire una shell come `www-data` e scaricare WordPress:

   ```sh
   runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
   rm -f index.php phpinfo.php
   curl -sL https://wordpress.org/latest.tar.gz | tar xz --strip-components=1
   ```

3. Nella stessa shell, creare `wp-config.php` con [WP-CLI](https://wp-cli.org/):

   ```sh
   curl -sLo /tmp/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
   php /tmp/wp config create --dbname="$LEMP_DB_NAME" --dbuser="$LEMP_DB_USER" \
       --dbpass="$LEMP_DB_PASSWORD" --dbhost="$LEMP_DB_HOST:$LEMP_DB_PORT" --skip-check
   ```

   Questo passo è facoltativo. Senza di esso, il programma di installazione nel browser chiede
   il nome del database, l'utente e la password, con `127.0.0.1` come host.

4. Aprire `https://www.example.org/` e completare l'installazione: titolo del sito, utente
   amministratore e password. Senza Let's Encrypt, il certificato è autofirmato e il browser
   mostra prima un avviso.

Con il preset, i permalink leggibili funzionano. WP-Cron e il test di loopback di Site Health
funzionano, perché il sito raggiunge se stesso tramite Traefik. La posta passa dallo smarthost
del cluster.

WP-CLI si trova in `/tmp`, quindi scompare quando il container si riavvia. Per usarlo,
scaricarlo di nuovo.

## Cron

```mermaid
flowchart LR
    F["crontab file<br/>in the module state"] --> C["cron-app<br/>PHP image of the site"]
    C -- "runs as www-data" --> J["/app/cron.php"]
    C -- "output" --> L["journal"]
```

I job di cron si trovano nel file `crontab` della directory di stato del modulo. `cron-app` li
esegue con l'immagine PHP del sito. Backup, ripristino e clonazione mantengono il file.

```sh
runagent -m lemp1
vi crontab
```

Usare il formato di `/etc/cron.d`, con il campo dell'utente. Eseguire i job PHP come
`www-data`:

```text
*/5 * * * * www-data php /app/cron.php
```

Applicare le modifiche salvando la pagina Impostazioni, oppure con:

```sh
runagent -m lemp1 systemctl --user restart cron-app.service
```

Non usare `crontab -e` in un container: quella crontab va persa al riavvio successivo.

I job vedono le variabili `LEMP_*`, e `mail()` funziona al loro interno. Il loro output va nel
journal:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=cron-app
```

## Posta

La funzione `mail()` di PHP invia tramite lo smarthost del cluster, quando l'amministratore lo
ha abilitato. Il mittente è l'indirizzo impostato nelle Impostazioni, oppure `noreply@<host>`.

## LDAP

Quando l'amministratore seleziona un dominio utenti, PHP riceve le credenziali di bind di quel
dominio:

```text
LEMP_LDAP_HOST  LEMP_LDAP_PORT  LEMP_LDAP_SCHEMA  LEMP_LDAP_BASE  LEMP_LDAP_USER  LEMP_LDAP_PASS
```

Il sito deve gestire autonomamente l'accesso LDAP.

## Regole personalizzate

Ogni servizio ha un file personalizzato nella directory di stato del modulo. Il modulo lo crea
una volta, con un esempio commentato, e non lo sovrascrive mai. Viene caricato dopo le
impostazioni del modulo, quindi prevale su di esse. Backup, ripristino e clonazione lo
mantengono.

| File | Servizio | Esempio |
| --- | --- | --- |
| `nginx/custom.d/*.conf` | nginx, dentro il blocco `server` | `location /private/ { deny all; }` |
| `php/php.d/90-custom.ini` | PHP | `max_input_vars = 5000` |
| `php/fpm.d/90-custom.conf` | pool PHP-FPM, iniziare con `[www]` | `pm.max_requests = 500` |
| `mariadb/90-custom.cnf` | MariaDB, iniziare con `[mysqld]` | `max_connections = 300` |
| `crontab` | job di cron | `*/5 * * * * www-data php /app/cron.php` |

Modificare i file dall'ambiente del modulo:

```sh
runagent -m lemp1
vi php/php.d/90-custom.ini
```

Salvare poi la pagina Impostazioni, oppure eseguire di nuovo `configure-module`. Il modulo
verifica nginx, PHP-FPM, PHP e MariaDB con i nuovi file prima del riavvio. Un file errato
interrompe l'azione, con l'errore nel log del task, e il sito in esecuzione mantiene la sua
configurazione.

Controllare i valori applicati:

```sh
runagent -m lemp1 podman exec nginx-app nginx -T
runagent -m lemp1 podman exec php-fpm-app php -i
runagent -m lemp1 podman exec php-fpm-app php-fpm -tt
runagent -m lemp1 podman exec mariadb-app mariadbd --print-defaults
```

### Da .htaccess a nginx

nginx non legge mai un file `.htaccess`, e non lo serve mai. Il file può restare nel sito.
WordPress e i framework che inviano ogni richiesta a `index.php` non richiedono alcuna regola:
ci pensa il preset.

Le altre regole vanno in un file di `nginx/custom.d/`, come `50-app.conf`:

| Apache `.htaccess` | nginx `custom.d` |
| --- | --- |
| `RewriteRule ^old/(.*)$ /new/$1 [R=301,L]` | `rewrite ^/old/(.*)$ /new/$1 permanent;` |
| `Require all denied` in `private/` | `location ^~ /private/ { deny all; }` |
| `RewriteRule ^article/([0-9]+)$ index.php?id=$1 [L]` | `location ~ ^/article/([0-9]+)$ { try_files $uri /index.php?id=$1; }` |

Una riga `php_value` non è per nginx. Metterla in `php/php.d/90-custom.ini`, senza il prefisso:
`php_value max_input_vars 5000` diventa `max_input_vars = 5000`.

### Esempi per nginx

Ogni blocco va in un file di `nginx/custom.d/`.

**Password su una cartella.** Creare prima il file delle password, dove `editor` è il nome
utente:

```sh
runagent -m lemp1
printf 'editor:%s\n' "$(podman exec -i php-fpm-app openssl passwd -apr1 -stdin <<<'<password>')" > nginx/custom.d/htpasswd
```

Poi la regola:

```nginx
location ^~ /admin-area/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/lemp-custom.d/htpasswd;
}
```

**Una sola rete.** nginx si fida dell'indirizzo del client inviato da Traefik, quindi viene
controllato l'indirizzo reale:

```nginx
location ^~ /intranet/ {
    allow 192.168.1.0/24;
    deny all;
}
```

**Cache del browser per i file statici.** Il preset `wordpress` la applica già:

```nginx
location ~* \.(?:css|js|png|jpe?g|gif|svg|webp|woff2?)$ {
    expires 30d;
    access_log off;
}
```

**Compressione e header di sicurezza:**

```nginx
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;
add_header X-Frame-Options SAMEORIGIN always;
add_header X-Content-Type-Options nosniff always;
```

Una `location` con un proprio `add_header` perde gli header impostati al di fuori di essa:
ripeterli all'interno.

**Risposta fissa per una sonda di monitoraggio:**

```nginx
location = /health { return 200 "ok\n"; }
```

## Log

nginx scrive nel journal ogni richiesta con l'indirizzo reale del client, e PHP i suoi errori:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=nginx-app
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=php-fpm-app
```
