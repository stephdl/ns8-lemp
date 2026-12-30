# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo. Chi realizza il sito ha la
propria [guida utente](user-guide.md). Il funzionamento interno del modulo è descritto in
[architettura](architecture.md).

Gli esempi usano l'istanza `lemp1`.

## Installazione

Dal Software center, oppure sul nodo leader:

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `lemp1`. Al momento
dell'installazione, i volumi `app` e `mariadb-data` possono essere collocati su un disco
aggiuntivo. Su un nodo possono girare più istanze, ciascuna con il proprio nome host.

## Pagine del modulo

**Stato** mostra i servizi, le immagini, i volumi, il link al sito e il link a phpMyAdmin.
Mostra inoltre le versioni in esecuzione di nginx, PHP, MariaDB e phpMyAdmin.

**Impostazioni** contiene il nome host, Let's Encrypt, la document root, il preset nginx, la
versione e i limiti di PHP, il database, le password, phpMyAdmin, il dominio utenti, il mittente
della posta e **Ripristina i permessi**. Un certificato rifiutato interrompe il salvataggio:
non cambia nessuna impostazione.

**Informazioni** mostra la versione del modulo.

## Impostazioni

Compilare la pagina Impostazioni, oppure inviare il JSON su stdin, così le password restano
fuori dalla cronologia della shell:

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

Leggere le impostazioni con `api-cli run module/lemp1/get-configuration`. Il comando non
restituisce mai una password, indica solo se è impostata.

Tutti i campi sono obbligatori, tranne `db_password` e `admin_password`.

Il salvataggio delle impostazioni riavvia tutti i container del modulo, quindi il sito non è
disponibile per qualche secondo. Prima di farlo, il modulo verifica i nuovi file di nginx, PHP
e MariaDB in container usa e getta. Un file rifiutato interrompe l'azione e il sito in
esecuzione mantiene la sua configurazione.

### Campi

- `host`: nome host del sito, con almeno un punto. Non deve essere usato da un'altra route di
  Traefik. HTTP viene sempre reindirizzato a HTTPS.
- `lets_encrypt`: richiede un certificato Let's Encrypt (true/false).
- `php_version`: una delle versioni di PHP offerte dalla pagina Impostazioni, come `8.4`. Il
  nodo scarica solo la versione selezionata, e rimuove le altre.
- `document_root`: sottocartella di `/app` servita da nginx, come `public` per Laravel o
  Symfony. Vuoto per `/app`. Non può uscire da `/app`.
- `nginx_preset`: `generic` o `wordpress`, vedere sotto.
- `php_memory_limit`, `php_upload_max_filesize`, `php_max_execution_time`,
  `fpm_pm_max_children`: i limiti di PHP, vedere sotto.
- `php_timezone`: fuso orario di PHP, come `Europe/Paris`.
- `phpmyadmin_enabled`: serve phpMyAdmin sul suo percorso casuale (true/false).
- `db_name`, `db_user`: database e utente del sito. Lettere, cifre e `_`, fino a 64 e 32
  caratteri. `root`, `admin`, `mysql`, `mariadb.sys` e `healthcheck` sono rifiutati come utente.
  Non possono cambiare dopo la prima configurazione.
- `db_password`, `admin_password`: password dell'utente del sito e dell'account `admin` di
  MariaDB. Obbligatorie alla prima configurazione. In seguito, ometterle per mantenere quelle
  attuali. Almeno 8 caratteri, con una lettera minuscola, una maiuscola, una cifra e un simbolo.
- `user_domain`: dominio utenti le cui credenziali di bind vengono passate a PHP. Vuoto per
  nessuno.
- `mail_from`: mittente di `mail()` di PHP. Vuoto significa `noreply@<host>`.

### PHP 8.6

PHP 8.6 è sperimentale: cinque estensioni provengono da commit non ancora rilasciati e
l'immagine è thread-safe.

PHP 8.6 usa per impostazione predefinita cookie di sessione più restrittivi.
`session.cookie_httponly` è On, `session.cookie_samesite` è Lax e `session.use_strict_mode` è
On. In PHP 8.5 sono Off, vuoto e Off. Un accesso che ritorna con una POST da un altro sito,
come un SSO o una pagina di pagamento, può perdere la sessione. Modificare i valori in
`php/php.d/90-custom.ini`.

L'immagine 8.6 è thread-safe (ZTS), le altre immagini no. Un'estensione personalizzata deve
essere ricompilata per questa immagine. Cinque estensioni provengono da commit non ancora
rilasciati: igbinary, imagick, imap, memcached e msgpack.

### Limiti di PHP

La pagina Impostazioni mostra dei cursori per questi valori.

| Impostazione | Intervallo | Predefinito |
| --- | --- | --- |
| `php_memory_limit` | da 128M a 4096M, maggiore del limite di upload | 512M |
| `php_upload_max_filesize` | da 2M a 2048M | 100M |
| `php_max_execution_time` | da 0 a 3600 secondi, 0 per nessun limite | 600 |
| `fpm_pm_max_children` | da 1 a 100 | 10 |

Il limite di upload imposta anche `post_max_size`, la dimensione del body di nginx e il limite
di upload di phpMyAdmin. Senza limite di esecuzione, PHP non interrompe mai lo script. nginx
attende comunque al massimo un giorno, e phpMyAdmin mantiene i suoi 600 secondi.

Un aggiornamento riporta entro questi intervalli i valori di una release precedente, e registra
nei log ogni modifica.

### Preset di nginx

- `generic`: ogni percorso sconosciuto va a `index.php`. È adatto alla maggior parte dei
  framework PHP.
- `wordpress`: lo stesso, con in più l'hardening di WordPress. `xmlrpc.php` e `wp-config.php`
  sono negati, i file PHP sotto `wp-content/uploads/` non vengono mai eseguiti, e il browser
  tiene in cache i file statici per 30 giorni.

In entrambi i preset, i file nascosti come `.htaccess`, `.git` e `.env` non vengono mai
serviti. `.well-known/` continua a essere servito, per Let's Encrypt e altri strumenti.

## Database

Il modulo crea il database del sito e il relativo utente, con tutti i diritti solo su quel
database. L'account `admin` ha tutti i diritti su ogni database. Fornirlo a chi ha bisogno di
creare altri database o utenti in phpMyAdmin.

L'account `root` di MariaDB funziona solo dentro `mariadb-app`, con una password casuale. Il
modulo lo usa per i dump e per le modifiche agli account.

Il buffer pool di InnoDB occupa il 5% della memoria del nodo, tra 128 MiB e 1 GiB. Per
modificarlo, impostare `innodb_buffer_pool_size` in `mariadb/90-custom.cnf`. Un aggiornamento
sposta in questo file una dimensione impostata in una release precedente.

## phpMyAdmin

```mermaid
flowchart LR
    B[Browser] -- "https://host/07e1b87c3fa2/" --> N["nginx-app"]
    N -- "FastCGI :9001" --> A["phpmyadmin-app"]
    A --> M[("mariadb-app")]
    X["Bots scanning<br/>/phpmyadmin/"] -. "reach the site,<br/>not phpMyAdmin" .-> N
```

phpMyAdmin è servito su un percorso casuale del sito, come
`https://www.example.org/07e1b87c3fa2/`. La pagina Stato mostra il link. I bot che cercano
`/phpmyadmin/` non lo trovano.

Il percorso cambia ogni volta che phpMyAdmin viene attivato nelle Impostazioni, quindi un
percorso trapelato smette di funzionare. Le altre modifiche, una clonazione, uno spostamento o
un ripristino lo mantengono.

```sh
api-cli run module/lemp1/get-configuration | jq -r .phpmyadmin_path
```

Per proteggerlo maggiormente, installare
[CrowdSec](https://github.com/NethServer/ns8-crowdsec) sul nodo: blocca i client che eseguono
scansioni del sito. Disattivare phpMyAdmin quando nessuno lo usa. Un accesso fallito a
phpMyAdmin risponde 200, quindi CrowdSec non rileva i tentativi di indovinare la password nella
pagina di accesso. Il percorso casuale e una password `admin` robusta sono la vera protezione.

## Posta

La funzione `mail()` di PHP e i job di cron inviano tramite lo smarthost del cluster, con
msmtp, quando lo smarthost è abilitato. Il nome usato nel comando SMTP EHLO è il nome host. Una
modifica dello smarthost riavvia PHP-FPM e cron, così lo rileggono.

## LDAP

Impostare `user_domain` per passare a PHP le credenziali di bind di un dominio utenti, nelle
variabili `LEMP_LDAP_*`. Il sito deve gestire autonomamente l'accesso LDAP. Quando la password
di bind del dominio cambia, PHP-FPM e cron si riavviano per ottenerla.

Se il dominio utenti viene rimosso dal cluster, PHP non riceve alcuna credenziale LDAP. Le
Impostazioni mantengono il dominio e mostrano un avviso. Quando il dominio torna, PHP le riceve
di nuovo senza dover fare nulla.

## Backup, ripristino e clonazione

Il backup contiene un dump di tutti i database con gli account di MariaDB, quindi le password
restano le stesse. Contiene inoltre il volume `app`, i segreti e i file personalizzati.

Un ripristino, una clonazione e uno spostamento producono una copia identica: stesso nome host,
stesse impostazioni, stessi dati e stesse password. Viene conservato anche un dominio utenti
che non è presente nel cluster.

Un clone, o un ripristino accanto a un originale ancora in esecuzione, condivide con esso il
nome host, e può rispondere l'uno o l'altro. Rimuoverne uno, oppure impostare un nuovo nome
host su uno di essi nelle Impostazioni.

Un ripristino, una clonazione e uno spostamento disattivano Let's Encrypt, perché il DNS
potrebbe puntare ancora al vecchio nodo. Riattivarlo nelle Impostazioni quando il nome host
punta a quello nuovo.

## Aggiornamento

Un aggiornamento scarica l'immagine PHP della nuova release del modulo, riscrive i file di
configurazione e riavvia i container. Rimuove le immagini PHP non più utilizzate.

MariaDB aggiorna le proprie tabelle quando cambia versione. Renovate segue tutte le immagini di
`build-images.sh`: MariaDB resta sul suo ramo LTS, nginx sul suo ramo stable, e ogni immagine
PHP sulla propria versione minor. Una nuova versione minor di PHP viene aggiunta manualmente.

## Disinstallazione

```sh
remove-module --no-preserve lemp1
```

Il modulo rilascia il dominio utenti. Il core rimuove la route di Traefik.

## Risoluzione dei problemi

Leggere i log del modulo nell'interfaccia di NS8, oppure sul nodo:

```sh
journalctl _UID=$(id -u lemp1) -f
```

Il salvataggio delle Impostazioni fallisce con un errore di configurazione: un file
personalizzato è errato. Il log del task indica il servizio e la riga. Correggere il file, poi
salvare di nuovo.

Il sito risponde 403 su un file statico: nginx non può leggerlo. Usare
**Ripristina i permessi**.

`db_password_required` o `admin_password_required`: la prima configurazione richiede entrambe
le password.

`php_memory_limit_too_low`: il limite di memoria deve essere maggiore del limite di upload.
