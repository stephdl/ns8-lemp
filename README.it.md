# ns8-lemp

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

Ospitare un sito web PHP su [NethServer 8](https://github.com/NethServer/ns8-core), con nginx,
PHP-FPM, MariaDB e phpMyAdmin. Ogni istanza serve un nome host e possiede il database di un
sito. Si sceglie una versione di PHP, un preset per WordPress o per un framework PHP, e le
proprie impostazioni di nginx, PHP e MariaDB si mantengono tra un aggiornamento e l'altro.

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

Il sito risiede nel volume `app`. PHP legge le impostazioni del database dalle variabili
`LEMP_DB_*`. phpMyAdmin si nasconde su un percorso casuale. I job di cron girano in un proprio
container con l'immagine PHP del sito. La funzione `mail()` di PHP invia tramite lo smarthost
del cluster.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): per l'amministratore NS8. Installazione,
  impostazioni, password, limiti di PHP, phpMyAdmin, posta, LDAP, backup, aggiornamento,
  risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per chi realizza il sito. Caricamento dei file, permessi,
  database, WordPress, cron, regole personalizzate di nginx e PHP.
- [Architettura](docs/it/architecture.md): container, immagini, file generati, test di
  configurazione, backup e azioni.

## Avvio rapido

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `lemp1`. Compilare poi la
pagina Impostazioni, oppure inviare il JSON su stdin, così le password restano fuori dalla
cronologia della shell:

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

Let's Encrypt richiede per `host` un nome di dominio pubblico valido, che punti al nodo.
Impostare `lets_encrypt` a `true` solo in questo caso. Aprire `https://www.example.org/`:
un'istanza nuova mostra una pagina `index.php` e una `phpinfo.php`. Seguire poi la
[guida utente](docs/it/user-guide.md) per caricare il sito.

## Limiti noti

- Un solo sito e un solo nome host per istanza.
- Nessun account FTP o SFTP per il sito. I file si caricano tramite una shell sul nodo.
- Nessun `.htaccess`: le regole vanno nei file di nginx, vedere la guida utente.
- Il salvataggio delle impostazioni riavvia tutti i container: il sito non è disponibile per
  qualche secondo.
- `db_name` e `db_user` non possono cambiare dopo la prima configurazione.

## Test

I test Robot Framework in [tests/](tests/) installano il modulo e verificano le impostazioni, le
password, phpMyAdmin e il suo percorso casuale, il preset WordPress, i file personalizzati, il
ripristino dei permessi, cron, il dump per il backup, i limiti di PHP, le cinque versioni di PHP
e la rimozione.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/lemp:latest
```

I test unitari in [tests/unit/](tests/unit/) verificano le regole delle impostazioni, il pattern
della document root, i file generati di nginx, PHP e MariaDB, e il passo dei limiti di PHP.
Richiedono solo podman e girano su Python 3.11 e 3.13.

```sh
tests/unit/run.sh
```

La CI li esegue prima di ogni compilazione delle immagini, e un errore interrompe la
compilazione. Esegue poi lo scenario `install` su un nodo QEMU dopo la compilazione delle
immagini.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano, basco, olandese e arabo, in `ui/public/i18n/<lang>/translation.json`.
Questo README e le pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in
`README.<lang>.md` e `docs/<lang>/`.
