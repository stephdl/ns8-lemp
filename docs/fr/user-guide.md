# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse à la personne qui construit et fait fonctionner le site web : envoyer les
fichiers, connecter la base de données, installer WordPress, ajouter des tâches cron et des
règles nginx. Le module n'a pas de compte FTP : vous travaillez depuis un shell sur le nœud
NS8. Il vous faut donc un accès SSH à ce nœud. Votre administrateur vous donne le nom de
l'instance, par exemple `lemp1`, et le nom d'hôte du site.

Les réglages du module, les limites PHP et les mots de passe sont décrits dans le
[guide de l'administrateur](admin-guide.md).

## Où vont les fichiers

```mermaid
flowchart LR
    Y["You, SSH on the node"] -- "runagent ... podman exec<br/>-u www-data" --> P["php-fpm-app<br/>git, curl, composer, rsync"]
    P -- "write" --> V[("app volume<br/>/app")]
    C["cron-app"] -- "write" --> V
    N["nginx-app"] -- "read only" --> V
    W[Visitors] --> N
```

Le site se trouve dans le volume `app`, sur `/app`. `php-fpm-app` et `cron-app` peuvent y
écrire. `nginx-app` ne fait que le lire, et n'a ni git, ni curl, ni composer. Ajoutez donc
toujours les fichiers par `php-fpm-app`, même pour un site statique. nginx sert ensuite
lui-même les fichiers statiques.

Avec un `document_root`, comme `public` pour Laravel ou Symfony, nginx sert `/app/public`. Le
reste de `/app` reste inaccessible depuis le web.

## Envoyer le site

Ouvrez un shell en tant que `www-data` :

```sh
runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
```

Téléchargez ensuite le site avec git, wget, curl, rsync, sftp, ftp ou composer :

```sh
git clone https://example.org/my/site.git .
```

L'image PHP fournit aussi zip, unzip, nano, vim, tree et le client mariadb.

Une instance neuve contient une page `index.php` et une page `phpinfo.php`. Supprimez-les une
fois le site en place. `phpinfo.php` masque les sections Environment et Variables, qui
afficheraient le mot de passe de la base de données. N'appelez jamais `phpinfo()` sans argument
sur une page publique.

## Propriétaire et modes

| Élément | Valeur | Raison |
| --- | --- | --- |
| Propriétaire | `www-data:www-data` (uid et gid 33) | PHP-FPM et cron s'exécutent avec cet utilisateur, et écrivent les envois, le cache et les mises à jour |
| Fichiers | `644` | nginx s'exécute en tant que `nginx` (uid 101) et doit pouvoir les lire |
| Dossiers | `755` | même raison |
| Secrets lus uniquement par PHP | `600` | comme `wp-config.php` ; nginx ne les sert jamais |

Un fichier statique en `600` renvoie une erreur 403 : nginx ne peut pas le lire.

Un shell ouvert sans `-u www-data` s'exécute en tant que root, et les fichiers qu'il crée
appartiennent à root. Pour corriger le propriétaire et les modes de tout le site, utilisez
**Réinitialiser les permissions** dans Paramètres, sous Fichiers du site, ou exécutez :

```sh
api-cli run module/lemp1/reset-permissions
```

Cette commande définit le propriétaire, `755` sur les dossiers et `644` sur les fichiers, pour
tout `/app`. Un fichier qui était exécutable, comme un script lancé par cron, reçoit `755`.
Elle fonctionne même quand le site est arrêté. Relancez `chmod 600` sur les secrets que vous
gardez en `600`.

## Base de données

Le module crée la base de données du site et son utilisateur. PHP les lit dans ces variables :

```text
LEMP_DB_HOST  LEMP_DB_PORT  LEMP_DB_NAME  LEMP_DB_USER  LEMP_DB_PASSWORD
```

L'hôte est `127.0.0.1` et le port `3306`. Dans un installateur qui les demande, utilisez ces
valeurs.

Pour une interface web, ouvrez phpMyAdmin. Son lien se trouve sur la page État du module, avec
un chemin aléatoire comme `https://www.example.org/07e1b87c3fa2/`. Connectez-vous avec le
compte `admin` pour créer d'autres bases de données ou utilisateurs, ou avec l'utilisateur du
site pour voir uniquement la base du site.

Depuis le shell du site :

```sh
mariadb -h "$LEMP_DB_HOST" -u "$LEMP_DB_USER" -p"$LEMP_DB_PASSWORD" "$LEMP_DB_NAME"
```

## WordPress

1. Demandez à votre administrateur de choisir le modèle nginx **WordPress**, dans Paramètres
   sous Serveur web.

2. Ouvrez un shell en tant que `www-data` et téléchargez WordPress :

   ```sh
   runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
   rm -f index.php phpinfo.php
   curl -sL https://wordpress.org/latest.tar.gz | tar xz --strip-components=1
   ```

3. Dans le même shell, créez `wp-config.php` avec [WP-CLI](https://wp-cli.org/) :

   ```sh
   curl -sLo /tmp/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
   php /tmp/wp config create --dbname="$LEMP_DB_NAME" --dbuser="$LEMP_DB_USER" \
       --dbpass="$LEMP_DB_PASSWORD" --dbhost="$LEMP_DB_HOST:$LEMP_DB_PORT" --skip-check
   ```

   Cette étape est facultative. Sans elle, l'installateur dans le navigateur demande le nom de
   la base de données, l'utilisateur et le mot de passe, avec `127.0.0.1` comme hôte.

4. Ouvrez `https://www.example.org/` et terminez l'installation : titre du site, utilisateur
   administrateur et mot de passe. Sans Let's Encrypt, le certificat est auto-signé et le
   navigateur affiche d'abord un avertissement.

Avec ce modèle, les permaliens lisibles fonctionnent. WP-Cron et le test de boucle de la santé
du site fonctionnent, car le site s'atteint lui-même à travers Traefik. Les emails passent par
le smarthost du cluster.

WP-CLI se trouve dans `/tmp`. Il disparaît donc au redémarrage du conteneur. Téléchargez-le de
nouveau pour l'utiliser.

## Cron

```mermaid
flowchart LR
    F["crontab file<br/>in the module state"] --> C["cron-app<br/>PHP image of the site"]
    C -- "runs as www-data" --> J["/app/cron.php"]
    C -- "output" --> L["journal"]
```

Les tâches cron sont dans le fichier `crontab` du répertoire d'état du module. `cron-app` les
exécute avec l'image PHP du site. La sauvegarde, la restauration et le clonage conservent ce
fichier.

```sh
runagent -m lemp1
vi crontab
```

Utilisez le format `/etc/cron.d`, avec un champ utilisateur. Exécutez les tâches PHP en tant
que `www-data` :

```text
*/5 * * * * www-data php /app/cron.php
```

Appliquez le fichier en enregistrant la page Paramètres, ou avec :

```sh
runagent -m lemp1 systemctl --user restart cron-app.service
```

N'utilisez pas `crontab -e` dans un conteneur : cette crontab est perdue au redémarrage
suivant.

Les tâches voient les variables `LEMP_*`, et `mail()` fonctionne depuis ces tâches. Leur sortie
va dans le journal :

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=cron-app
```

## Mail

La fonction PHP `mail()` envoie les messages via le smarthost du cluster, quand votre
administrateur l'a activé. L'expéditeur est l'adresse définie dans Paramètres, ou
`noreply@<host>`.

## LDAP

Quand l'administrateur sélectionne un domaine utilisateur, PHP reçoit les identifiants de
liaison de ce domaine :

```text
LEMP_LDAP_HOST  LEMP_LDAP_PORT  LEMP_LDAP_SCHEMA  LEMP_LDAP_BASE  LEMP_LDAP_USER  LEMP_LDAP_PASS
```

Le site doit gérer lui-même la connexion LDAP.

## Règles personnalisées

Chaque service a un fichier personnalisé dans le répertoire d'état du module. Le module le crée
une seule fois, avec un exemple en commentaire, et ne l'écrase jamais. Ce fichier est chargé
après les réglages du module. Il l'emporte donc sur eux. La sauvegarde, la restauration et le
clonage le conservent.

| Fichier | Service | Exemple |
| --- | --- | --- |
| `nginx/custom.d/*.conf` | nginx, à l'intérieur du bloc `server` | `location /private/ { deny all; }` |
| `php/php.d/90-custom.ini` | PHP | `max_input_vars = 5000` |
| `php/fpm.d/90-custom.conf` | pool PHP-FPM, commencez par `[www]` | `pm.max_requests = 500` |
| `mariadb/90-custom.cnf` | MariaDB, commencez par `[mysqld]` | `max_connections = 300` |
| `crontab` | tâches cron | `*/5 * * * * www-data php /app/cron.php` |

Modifiez les fichiers depuis l'environnement du module :

```sh
runagent -m lemp1
vi php/php.d/90-custom.ini
```

Enregistrez ensuite la page Paramètres, ou relancez `configure-module`. Le module teste nginx,
PHP-FPM, PHP et MariaDB avec les nouveaux fichiers avant le redémarrage. Un fichier erroné
arrête l'action, avec l'erreur dans le journal de la tâche, et le site en service garde sa
configuration.

Vérifiez les valeurs appliquées :

```sh
runagent -m lemp1 podman exec nginx-app nginx -T
runagent -m lemp1 podman exec php-fpm-app php -i
runagent -m lemp1 podman exec php-fpm-app php-fpm -tt
runagent -m lemp1 podman exec mariadb-app mariadbd --print-defaults
```

### De .htaccess à nginx

nginx ne lit jamais un fichier `.htaccess`, et ne le sert jamais. Le fichier peut rester dans
le site. WordPress et les frameworks qui envoient toutes les requêtes à `index.php` n'ont
besoin d'aucune règle : le modèle s'en charge.

Les autres règles se placent dans un fichier de `nginx/custom.d/`, comme `50-app.conf` :

| Apache `.htaccess` | nginx `custom.d` |
| --- | --- |
| `RewriteRule ^old/(.*)$ /new/$1 [R=301,L]` | `rewrite ^/old/(.*)$ /new/$1 permanent;` |
| `Require all denied` dans `private/` | `location ^~ /private/ { deny all; }` |
| `RewriteRule ^article/([0-9]+)$ index.php?id=$1 [L]` | `location ~ ^/article/([0-9]+)$ { try_files $uri /index.php?id=$1; }` |

Une ligne `php_value` n'est pas destinée à nginx. Placez-la dans `php/php.d/90-custom.ini`,
sans le préfixe : `php_value max_input_vars 5000` devient `max_input_vars = 5000`.

### Exemples nginx

Chaque bloc se place dans un fichier de `nginx/custom.d/`.

**Mot de passe sur un dossier.** Créez d'abord le fichier de mots de passe, `editor` étant le
nom d'utilisateur :

```sh
runagent -m lemp1
printf 'editor:%s\n' "$(podman exec -i php-fpm-app openssl passwd -apr1 -stdin <<<'<password>')" > nginx/custom.d/htpasswd
```

Puis la règle :

```nginx
location ^~ /admin-area/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/lemp-custom.d/htpasswd;
}
```

**Un seul réseau.** nginx fait confiance à l'adresse du client envoyée par Traefik. C'est donc
l'adresse réelle qui est vérifiée :

```nginx
location ^~ /intranet/ {
    allow 192.168.1.0/24;
    deny all;
}
```

**Cache du navigateur pour les fichiers statiques.** Le modèle `wordpress` le fait déjà :

```nginx
location ~* \.(?:css|js|png|jpe?g|gif|svg|webp|woff2?)$ {
    expires 30d;
    access_log off;
}
```

**Compression et en-têtes de sécurité :**

```nginx
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;
add_header X-Frame-Options SAMEORIGIN always;
add_header X-Content-Type-Options nosniff always;
```

Une `location` qui a son propre `add_header` perd les en-têtes définis à l'extérieur :
répétez-les à l'intérieur.

**Réponse fixe pour une sonde de supervision :**

```nginx
location = /health { return 200 "ok\n"; }
```

## Journaux

nginx écrit dans le journal chaque requête avec l'adresse réelle du client, et PHP y écrit ses
erreurs :

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=nginx-app
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=php-fpm-app
```
