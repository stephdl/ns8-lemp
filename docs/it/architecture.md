# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-lemp al suo interno. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md).

## Rete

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

Il core assegna una porta TCP. Con essa il pod pubblica nginx su `127.0.0.1` del nodo, dietro
Traefik. Non è aperto nient'altro.

Il pod usa slirp4netns con `allow_host_loopback`: il loopback del nodo è `10.0.2.2` dentro il
pod. Il nome `accountprovider` e il nome host del sito puntano a questo indirizzo. Così PHP
raggiunge il proxy LDAP, e il sito raggiunge se stesso tramite Traefik, per WP-Cron e i test di
loopback. Il nome host del pod è il nome host del sito, usato come nome nel comando SMTP EHLO.

nginx si fida di `X-Forwarded-For` proveniente da `10.0.2.0/24` e `127.0.0.1`, quindi registra
nei log e filtra in base all'indirizzo reale del client. PHP riceve da nginx `HTTPS on` e la
porta 443.

## Componenti

| Container | Immagine | Ruolo |
| --- | --- | --- |
| `nginx-app` | `docker.io/nginx`, ramo stable | server web, legge solo `/app` |
| `php-fpm-app` | `ghcr.io/stephdl/lemp-php8.x` | PHP-FPM della versione selezionata |
| `cron-app` | stessa immagine di `php-fpm-app` | job di cron del sito |
| `mariadb-app` | `docker.io/mariadb`, ramo LTS | database |
| `phpmyadmin-app` | `docker.io/phpmyadmin`, variante fpm | FPM di phpMyAdmin, i suoi file sono montati in sola lettura in `nginx-app` |

`phpmyadmin-app` è in esecuzione solo quando `phpmyadmin_enabled` è attivo.

### Immagini PHP

Il modulo compila un'immagine per ogni versione minor di PHP, a partire da
`docker.io/php:8.x-fpm-trixie`, con lo stesso tag del modulo:
`ghcr.io/stephdl/lemp-php8.4:<module version>`. Aggiunge le estensioni PHP di ns8-lamp,
composer, msmtp, cron e gli strumenti di amministrazione: git, curl, wget, rsync, ssh, ftp,
zip, unzip, vim, nano, tree, pwgen e il client mariadb. La compilazione fallisce se
un'estensione manca o se le manca una libreria condivisa.

Nessuna release stabile di igbinary, imagick, imap, memcached e msgpack supporta ancora PHP
8.6. I loro commit sono fissati in `php86_extension_pins` in `build-images.sh` e passati solo
alla compilazione della 8.6. La compilazione della 8.6 ha anche un proprio programma di
installazione, `php86_extension_installer_image`, perché quello vecchio richiede pecl, che
l'immagine 8.6 non ha più. Eliminare l'array e il relativo `--build-arg` quando esisteranno
release stabili.

`configure-module` e l'aggiornamento scaricano solo la versione selezionata.
`lemp-clean-php-images` rimuove le altre immagini PHP dopo il riavvio.

L'entrypoint copia `index.php` e `phpinfo.php` in un volume `app` vuoto, mai in un sito
esistente. Per `cron-app`, scrive le variabili `LEMP_*` in un file privato letto da ogni job, e
invia l'output dei job al log del container tramite una pipe.

### Unità systemd

`lemp.service` crea il pod. Richiede `mariadb-app`, `php-fpm-app`, `nginx-app` e `cron-app`, e
ha `phpmyadmin-app` come dipendenza debole (wants). MariaDB si avvia per prima e attende il suo
health check. Prima dell'avvio di PHP-FPM, `discover-smarthost` e `discover-ldap` scrivono le
impostazioni dello smarthost e di LDAP in file env privati.

## File di configurazione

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

`lemp-render-config` scrive i file del modulo a partire dalle sue impostazioni. Crea ogni file
personalizzato una sola volta e non lo sovrascrive mai. I file personalizzati vengono caricati
dopo quelli generati, quindi prevalgono.

| File generato | File personalizzato | Montato in |
| --- | --- | --- |
| `php/php.d/50-ns8.ini` | `php/php.d/90-custom.ini` | `/etc/lemp/php.d`, PHP-FPM e cron |
| `php/fpm.d/50-ns8.conf` | `php/fpm.d/90-custom.conf` | `/etc/lemp/fpm.d`, PHP-FPM |
| `mariadb/50-ns8.cnf` | `mariadb/90-custom.cnf` | `/etc/mysql/conf.d` |
| `nginx/default.conf` | `nginx/custom.d/*.conf` | `/etc/nginx/conf.d`, `/etc/nginx/lemp-custom.d` |
| `phpmyadmin/zz-docker.conf` | nessuno | pool FPM di phpMyAdmin sulla porta 9001 |
| nessuno | `crontab` | `/etc/lemp/crontab`, cron |

`configure-module` esegue i test prima di salvare qualsiasi impostazione. Il test di PHP
fallisce con qualsiasi warning di PHP, perché PHP accetta una riga ini errata emettendo solo un
warning. I quattro test vengono eseguiti in parallelo.

Il pool PHP-FPM passa a PHP le variabili `LEMP_DB_*`, e quelle `LEMP_LDAP_*` solo quando è
stato eseguito il bind di un dominio utenti.

## Account del database

`create-module` scrive una password `root` casuale. `lemp-apply-db` crea il database del sito
in `utf8mb4`, l'utente del sito con tutti i diritti su di esso, e l'utente `admin` con tutti i
diritti e la grant option. L'SQL passa da stdin, quindi le password non compaiono mai sulla
riga di comando. Viene eseguito a ogni configurazione e imposta `DB_PASSWORD_SET` e
`ADMIN_PASSWORD_SET` quando MariaDB ha le password.

Una password viene scritta in `secrets/` prima che MariaDB la applichi: un'esecuzione fallita
riprova con lo stesso valore.

## Backup e ripristino

```mermaid
flowchart LR
    M[("mariadb-app")] -- "mariadb-dump --all-databases" --> D["state/lemp.sql"]
    D --> R["Restic backup"]
    V[("app volume")] --> R
    S["secrets, custom files, crontab"] --> R
```

Prima del backup, `module-dump-state` esegue il dump di tutti i database, con routine, eventi e
account. `module-cleanup-state` elimina il dump al termine. Il backup contiene anche il volume
`app`, i segreti e i file personalizzati. Il volume `mariadb-data` e i file generati non sono
inclusi nel backup: vengono ricreati.

`restore-module` ricopia le impostazioni e il percorso di phpMyAdmin, poi carica il dump in un
container MariaDB temporaneo senza rete. Reimposta gli account di health check, perché il dump
porta con sé quelli della sorgente. Quindi esegue `configure-module` con le impostazioni della
sorgente, senza password: sono i segreti ripristinati a conservarle. `clone-module` fa lo
stesso, per una clonazione e per uno spostamento. La richiesta proviene da `lemp_copy.py`,
sempre con Let's Encrypt disattivato.

`configure-module` accetta senza controlli l'host e il dominio utenti già salvati: una copia
può condividere l'host della sua sorgente, e il suo dominio può mancare. Un nuovo host usato
altrove, o un nuovo dominio non presente nel cluster, viene rifiutato.

## Eventi e aggiornamento

`smarthost-changed` riavvia `php-fpm-app` e `cron-app`, che leggono i propri file env
all'avvio.

`lemp-domain-changed` gestisce `user-domain-changed` e `service-ldap-changed`. Un dominio
interno che ritorna invia solo il secondo. Lo script esegue il bind del dominio, perché il core
rifiuta il bind di un dominio mancante, e attende che il proxy LDAP gli assegni una porta. Poi
riavvia gli stessi container, solo se le credenziali non sono le stesse. Esegue il bind solo
quando serve: un bind fa sì che i provider di account inviino di nuovo `service-ldap-changed`.

`update-module.d` viene eseguito in quest'ordine:

| Passo | Cosa fa |
| --- | --- |
| `10normalize_settings` | assegna un percorso casuale di phpMyAdmin alle vecchie istanze, sposta una vecchia dimensione di InnoDB nel file personalizzato, riporta le impostazioni entro gli intervalli |
| `20restart` | scarica l'immagine PHP, scrive i file, riavvia i container, rimuove le vecchie immagini PHP |

## Azioni

| Azione | Cosa fa |
| --- | --- |
| `create-module` | password di root casuale, file dei segreti vuoti |
| `configure-module` | valida, verifica i file, imposta la route, l'ambiente, le password, il dominio utenti, scarica PHP, riavvia, applica il database |
| `get-configuration` | legge le impostazioni, i domini utenti, lo stato dello smarthost e le versioni, mai una password |
| `reset-permissions` | restituisce `/app` a `www-data`, `755` alle cartelle e `644` ai file |
| `clone-module`, `restore-module` | copia e ripristino |
| `destroy-module` | rilascia il dominio utenti |
