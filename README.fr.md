# ns8-lemp

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Hébergez un site web PHP sur [NethServer 8](https://github.com/NethServer/ns8-core), avec nginx,
PHP-FPM, MariaDB et phpMyAdmin. Chaque instance sert un seul nom d'hôte et possède une seule
base de données de site. Choisissez une version de PHP, un modèle pour WordPress ou pour un
framework PHP, et conservez vos propres réglages nginx, PHP et MariaDB d'une mise à jour à
l'autre.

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

Le site se trouve dans le volume `app`. PHP lit les réglages de sa base de données dans les
variables `LEMP_DB_*`. phpMyAdmin se cache derrière un chemin aléatoire. Les tâches cron
s'exécutent dans leur propre conteneur, avec l'image PHP du site. La fonction PHP `mail()`
envoie les messages via le smarthost du cluster.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : pour l'administrateur NS8. Installation,
  paramètres, mots de passe, limites PHP, phpMyAdmin, mail, LDAP, sauvegarde, mise à jour,
  dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour la personne qui construit le site. Envoi
  des fichiers, permissions, base de données, WordPress, cron, règles nginx et PHP
  personnalisées.
- [Architecture](docs/fr/architecture.md) : conteneurs, images, fichiers générés, tests de
  configuration, sauvegarde et actions.

## Démarrage rapide

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

La sortie de la commande renvoie le nom de l'instance, par exemple `lemp1`. Remplissez ensuite
la page Paramètres, ou envoyez le JSON sur stdin, pour que les mots de passe ne restent pas
dans l'historique du shell :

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

Let's Encrypt exige pour `host` un nom de domaine public valide, qui pointe vers le nœud. Ne
mettez `lets_encrypt` à `true` que dans ce cas. Ouvrez `https://www.example.org/` : une
instance neuve affiche une page `index.php` et une page `phpinfo.php`. Suivez ensuite le
[guide de l'utilisateur](docs/fr/user-guide.md) pour envoyer le site.

## Limites connues

- Un seul site et un seul nom d'hôte par instance.
- Aucun compte FTP ou SFTP pour le site. Les fichiers sont déposés au moyen d'un shell sur le
  nœud.
- Pas de `.htaccess` : les règles se placent dans des fichiers nginx, voir le guide de
  l'utilisateur.
- L'enregistrement des paramètres redémarre tous les conteneurs : le site est indisponible
  pendant quelques secondes.
- `db_name` et `db_user` ne peuvent pas changer après la première configuration.

## Tests

Les tests Robot Framework de [tests/](tests/) installent le module et vérifient les paramètres,
les mots de passe, phpMyAdmin et son chemin aléatoire, le modèle WordPress, les fichiers
personnalisés, la réinitialisation des permissions, cron, l'export de sauvegarde, les limites
PHP, les cinq versions de PHP et la suppression.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/lemp:latest
```

Les tests unitaires de [tests/unit/](tests/unit/) vérifient les règles des paramètres, le motif
de la racine du site, les fichiers nginx, PHP et MariaDB générés, et l'étape des limites PHP.
Ils ne nécessitent que podman et s'exécutent avec Python 3.11 et 3.13.

```sh
tests/unit/run.sh
```

La CI les lance avant chaque construction d'image, et un échec arrête la construction. Elle
exécute ensuite le scénario `install` sur un nœud QEMU après la construction de l'image.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais,
portugais du Brésil, basque, néerlandais et arabe, dans
`ui/public/i18n/<lang>/translation.json`. Ce README et les pages de `docs/` sont traduits en
français, espagnol, italien et allemand, dans `README.<lang>.md` et `docs/<lang>/`.
