# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-lemp. Pour l'usage quotidien du module, consultez le
[guide de l'administrateur](admin-guide.md).

## Réseau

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

Le core attribue un port TCP. Le pod publie nginx avec ce port sur `127.0.0.1` du nœud,
derrière Traefik. Rien d'autre n'est ouvert.

Le pod utilise slirp4netns avec `allow_host_loopback` : la boucle locale du nœud est
`10.0.2.2` dans le pod. Le nom `accountprovider` et le nom d'hôte du site pointent vers elle.
Ainsi, PHP atteint le proxy LDAP, et le site s'atteint lui-même à travers Traefik, pour WP-Cron
et les tests de boucle. Le nom d'hôte du pod est celui du site, utilisé comme nom SMTP EHLO.

nginx fait confiance à `X-Forwarded-For` provenant de `10.0.2.0/24` et de `127.0.0.1`. Il
journalise et filtre donc sur l'adresse réelle du client. PHP reçoit `HTTPS on` et le port 443
de la part de nginx.

## Composants

| Conteneur | Image | Rôle |
| --- | --- | --- |
| `nginx-app` | `docker.io/nginx`, branche stable | serveur web, lit uniquement `/app` |
| `php-fpm-app` | `ghcr.io/stephdl/lemp-php8.x` | PHP-FPM de la version choisie |
| `cron-app` | même image que `php-fpm-app` | tâches cron du site |
| `mariadb-app` | `docker.io/mariadb`, branche LTS | bases de données |
| `phpmyadmin-app` | `docker.io/phpmyadmin`, variante fpm | phpMyAdmin FPM ; ses fichiers sont montés en lecture seule dans `nginx-app` |

`phpmyadmin-app` s'exécute uniquement quand `phpmyadmin_enabled` est activé.

### Images PHP

Le module construit une image par version mineure de PHP, à partir de
`docker.io/php:8.x-fpm-trixie`, avec le même tag que le module :
`ghcr.io/stephdl/lemp-php8.4:<module version>`. Il ajoute les extensions PHP de ns8-lamp,
composer, msmtp, cron et les outils d'administration : git, curl, wget, rsync, ssh, ftp, zip,
unzip, vim, nano, tree, pwgen et le client mariadb. La construction échoue si une extension est
absente ou s'il lui manque une bibliothèque partagée.

Aucune version stable d'igbinary, imagick, imap, memcached et msgpack ne prend encore en charge
PHP 8.6. Leurs commits sont épinglés dans `php86_extension_pins` dans `build-images.sh` et
transmis uniquement à la construction 8.6. La construction 8.6 a aussi son propre installateur,
`php86_extension_installer_image`, car l'ancien a besoin de pecl, que l'image 8.6 ne contient
plus. Supprimez le tableau et son `--build-arg` quand des versions stables existeront.

`configure-module` et la mise à jour téléchargent uniquement la version choisie.
`lemp-clean-php-images` supprime les autres images PHP après le redémarrage.

Le point d'entrée copie `index.php` et `phpinfo.php` dans un volume `app` vide, jamais dans un
site existant. Pour `cron-app`, il écrit les variables `LEMP_*` dans un fichier privé lu par
chaque tâche, et envoie la sortie des tâches vers le journal du conteneur par un tube.

### Unités systemd

`lemp.service` crée le pod. Il requiert `mariadb-app`, `php-fpm-app`, `nginx-app` et
`cron-app`, et souhaite (« wants ») `phpmyadmin-app`. MariaDB démarre en premier et attend son
contrôle de santé. Avant le démarrage de PHP-FPM, `discover-smarthost` et `discover-ldap`
écrivent les réglages du smarthost et de LDAP dans des fichiers d'environnement privés.

## Fichiers de configuration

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

`lemp-render-config` écrit les fichiers du module à partir de ses paramètres. Il crée chaque
fichier personnalisé une seule fois et ne l'écrase jamais. Les fichiers personnalisés sont
chargés après les fichiers générés. Ils l'emportent donc sur eux.

| Fichier généré | Fichier personnalisé | Monté dans |
| --- | --- | --- |
| `php/php.d/50-ns8.ini` | `php/php.d/90-custom.ini` | `/etc/lemp/php.d`, PHP-FPM et cron |
| `php/fpm.d/50-ns8.conf` | `php/fpm.d/90-custom.conf` | `/etc/lemp/fpm.d`, PHP-FPM |
| `mariadb/50-ns8.cnf` | `mariadb/90-custom.cnf` | `/etc/mysql/conf.d` |
| `nginx/default.conf` | `nginx/custom.d/*.conf` | `/etc/nginx/conf.d`, `/etc/nginx/lemp-custom.d` |
| `phpmyadmin/zz-docker.conf` | aucun | pool phpMyAdmin FPM sur le port 9001 |
| aucun | `crontab` | `/etc/lemp/crontab`, cron |

`configure-module` exécute les tests avant d'enregistrer le moindre paramètre. Le test PHP
échoue au moindre avertissement de PHP, car PHP accepte une ligne ini erronée avec seulement un
avertissement. Les quatre tests s'exécutent en parallèle.

Le pool PHP-FPM transmet à PHP les variables `LEMP_DB_*`, et les variables `LEMP_LDAP_*`
uniquement quand un domaine utilisateur est lié.

## Comptes de base de données

`create-module` écrit un mot de passe `root` aléatoire. `lemp-apply-db` crée la base de données
du site en `utf8mb4`, l'utilisateur du site avec tous les droits sur elle, et l'utilisateur
`admin` avec tous les droits et l'option grant. Le SQL passe par stdin. Les mots de passe
n'apparaissent donc jamais sur une ligne de commande. Il s'exécute à chaque configuration et
définit `DB_PASSWORD_SET` et `ADMIN_PASSWORD_SET` une fois que MariaDB a les mots de passe.

Un mot de passe est écrit dans `secrets/` avant que MariaDB l'applique : après un échec, la
nouvelle tentative utilise la même valeur.

## Sauvegarde et restauration

```mermaid
flowchart LR
    M[("mariadb-app")] -- "mariadb-dump --all-databases" --> D["state/lemp.sql"]
    D --> R["Restic backup"]
    V[("app volume")] --> R
    S["secrets, custom files, crontab"] --> R
```

Avant la sauvegarde, `module-dump-state` exporte toutes les bases de données, avec les
routines, les événements et les comptes. `module-cleanup-state` supprime ensuite l'export. La
sauvegarde contient aussi le volume `app`, les secrets et les fichiers personnalisés. Le volume
`mariadb-data` et les fichiers générés ne sont pas sauvegardés : ils sont reconstruits.

`restore-module` recopie les paramètres et le chemin de phpMyAdmin, puis charge l'export dans
un conteneur MariaDB temporaire sans réseau. Il redéfinit les comptes du contrôle de santé, car
l'export apporte ceux de la source. Ensuite, il lance `configure-module` avec les paramètres de
la source, sans mots de passe : les secrets restaurés les conservent. `clone-module` fait de
même, pour un clonage et pour un déplacement. La requête vient de `lemp_copy.py`, toujours avec
Let's Encrypt désactivé.

`configure-module` accepte sans vérification l'hôte et le domaine utilisateur déjà
enregistrés : une copie peut partager l'hôte de sa source, et son domaine peut être absent. Un
nouvel hôte utilisé ailleurs, ou un nouveau domaine absent du cluster, est refusé.

## Événements et mise à jour

`smarthost-changed` redémarre `php-fpm-app` et `cron-app`, qui lisent leurs fichiers
d'environnement au démarrage.

`lemp-domain-changed` traite `user-domain-changed` et `service-ldap-changed`. Un domaine
interne qui revient n'envoie que le second. Le script lie le domaine, car le core refuse de
lier un domaine absent, et attend que le proxy LDAP lui attribue un port. Il redémarre ensuite
les mêmes conteneurs, uniquement si les identifiants ne sont plus les mêmes. Il ne lie le
domaine que si nécessaire : une liaison fait renvoyer `service-ldap-changed` par les
fournisseurs de comptes.

`update-module.d` s'exécute dans l'ordre :

| Étape | Effet |
| --- | --- |
| `10normalize_settings` | donne un chemin phpMyAdmin aléatoire aux anciennes instances, déplace une ancienne taille InnoDB vers le fichier personnalisé, ramène les réglages dans les plages autorisées |
| `20restart` | télécharge l'image PHP, écrit les fichiers, redémarre les conteneurs, supprime les anciennes images PHP |

## Actions

| Action | Effet |
| --- | --- |
| `create-module` | mot de passe root aléatoire, fichiers de secrets vides |
| `configure-module` | valide, teste les fichiers, définit la route, l'environnement, les mots de passe, le domaine utilisateur, télécharge PHP, redémarre, applique la base de données |
| `get-configuration` | lit les paramètres, les domaines utilisateur, l'état du smarthost et les versions, jamais un mot de passe |
| `reset-permissions` | redonne `/app` à `www-data`, `755` sur les dossiers et `644` sur les fichiers |
| `clone-module`, `restore-module` | copie et restauration |
| `destroy-module` | libère le domaine utilisateur |
