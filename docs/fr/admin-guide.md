# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui exploite le module. La personne qui construit le
site a son propre [guide de l'utilisateur](user-guide.md). Le fonctionnement interne du module
est décrit dans la page [architecture](architecture.md).

Les exemples utilisent l'instance `lemp1`.

## Installation

Depuis le Software center (centre logiciel), ou sur le nœud leader :

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

La sortie de la commande renvoie le nom de l'instance, par exemple `lemp1`. Les volumes `app`
et `mariadb-data` peuvent être placés sur un disque supplémentaire à l'installation. Plusieurs
instances peuvent fonctionner sur un même nœud, chacune avec son propre nom d'hôte.

## Pages du module

**État** affiche les services, les images, les volumes, le lien vers le site et le lien vers
phpMyAdmin. La page affiche aussi les versions en service de nginx, PHP, MariaDB et
phpMyAdmin.

**Paramètres** regroupe le nom d'hôte, Let's Encrypt, la racine du site, le modèle nginx, la
version et les limites de PHP, la base de données, les mots de passe, phpMyAdmin, le domaine
utilisateur, l'expéditeur des emails et **Réinitialiser les permissions**. Un certificat refusé
arrête l'enregistrement : aucun paramètre ne change.

**À propos** affiche la version du module.

## Paramètres

Remplissez la page Paramètres, ou envoyez le JSON sur stdin, pour que les mots de passe ne
restent pas dans l'historique du shell :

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

Lisez les paramètres avec `api-cli run module/lemp1/get-configuration`. La commande ne renvoie
jamais un mot de passe. Elle indique seulement s'il est défini.

Tous les champs sont obligatoires, sauf `db_password` et `admin_password`.

L'enregistrement des paramètres redémarre tous les conteneurs du module. Le site est donc
indisponible pendant quelques secondes. Avant cela, le module teste les nouveaux fichiers
nginx, PHP et MariaDB dans des conteneurs jetables. Un fichier refusé arrête l'action et le
site en service garde sa configuration.

### Champs

- `host` : nom d'hôte du site, avec au moins un point. Il ne doit pas être utilisé par une
  autre route de Traefik. HTTP est toujours redirigé vers HTTPS.
- `lets_encrypt` : demander un certificat Let's Encrypt (true/false).
- `php_version` : une des versions de PHP proposées par la page Paramètres, comme `8.4`. Le
  nœud télécharge uniquement la version choisie, et supprime les autres.
- `document_root` : sous-répertoire de `/app` servi par nginx, comme `public` pour Laravel ou
  Symfony. Vide pour `/app`. Il ne peut pas sortir de `/app`.
- `nginx_preset` : `generic` ou `wordpress`, voir plus bas.
- `php_memory_limit`, `php_upload_max_filesize`, `php_max_execution_time`,
  `fpm_pm_max_children` : les limites de PHP, voir plus bas.
- `php_timezone` : fuseau horaire de PHP, comme `Europe/Paris`.
- `phpmyadmin_enabled` : servir phpMyAdmin sur son chemin aléatoire (true/false).
- `db_name`, `db_user` : base de données et utilisateur du site. Lettres, chiffres et `_`,
  jusqu'à 64 et 32 caractères. `root`, `admin`, `mysql`, `mariadb.sys` et `healthcheck` sont
  refusés comme utilisateur. Ils ne peuvent pas changer après la première configuration.
- `db_password`, `admin_password` : mots de passe de l'utilisateur du site et du compte `admin`
  de MariaDB. Obligatoires à la première configuration. Ensuite, ne les renseignez pas pour
  conserver les mots de passe actuels. Au moins 8 caractères, avec une minuscule, une
  majuscule, un chiffre et un symbole.
- `user_domain` : domaine utilisateur dont les identifiants de liaison sont transmis à PHP.
  Vide pour aucun.
- `mail_from` : expéditeur de la fonction PHP `mail()`. Vide signifie `noreply@<host>`.

### PHP 8.6

PHP 8.6 est expérimental : cinq extensions proviennent de commits non publiés et l'image est
thread-safe.

PHP 8.6 utilise par défaut des cookies de session plus stricts. `session.cookie_httponly` vaut
On, `session.cookie_samesite` vaut Lax et `session.use_strict_mode` vaut On. Sur PHP 8.5, ils
valent Off, vide et Off. Une connexion qui revient par une requête POST depuis un autre site,
comme un SSO ou une page de paiement, peut perdre sa session. Modifiez les valeurs dans
`php/php.d/90-custom.ini`.

L'image 8.6 est thread-safe (ZTS). Les autres images ne le sont pas. Une extension
personnalisée doit être recompilée pour elle. Cinq extensions proviennent de commits non
publiés : igbinary, imagick, imap, memcached et msgpack.

### Limites PHP

La page Paramètres affiche des curseurs pour ces valeurs.

| Réglage | Plage | Valeur par défaut |
| --- | --- | --- |
| `php_memory_limit` | 128M à 4096M, supérieure à la limite d'envoi | 512M |
| `php_upload_max_filesize` | 2M à 2048M | 100M |
| `php_max_execution_time` | 0 à 3600 secondes, 0 pour aucune limite | 600 |
| `fpm_pm_max_children` | 1 à 100 | 10 |

La limite d'envoi définit aussi `post_max_size`, la taille maximale du corps de requête de
nginx et la limite d'envoi de phpMyAdmin. Sans limite d'exécution, PHP n'arrête jamais le
script. nginx attend quand même un jour au maximum, et phpMyAdmin conserve sa propre limite de
600 secondes.

Une mise à jour ramène les valeurs d'une version plus ancienne dans ces plages, et journalise
chaque changement.

### Modèles nginx

- `generic` : tout chemin inconnu est envoyé à `index.php`. Il convient à la plupart des
  frameworks PHP.
- `wordpress` : le même, avec en plus un durcissement pour WordPress. `xmlrpc.php` et
  `wp-config.php` sont interdits, les fichiers PHP sous `wp-content/uploads/` ne s'exécutent
  jamais, et le navigateur met en cache les fichiers statiques pendant 30 jours.

Avec les deux modèles, les fichiers cachés comme `.htaccess`, `.git` et `.env` ne sont jamais
servis. `.well-known/` reste servi, pour Let's Encrypt et d'autres outils.

## Base de données

Le module crée la base de données du site et son utilisateur, avec tous les droits sur cette
base uniquement. Le compte `admin` a tous les droits sur toutes les bases. Donnez-le à la
personne qui doit créer d'autres bases ou utilisateurs dans phpMyAdmin.

Le compte `root` de MariaDB fonctionne uniquement à l'intérieur de `mariadb-app`, avec un mot
de passe aléatoire. Le module l'utilise pour les exports et les modifications de comptes.

Le buffer pool InnoDB occupe 5 % de la mémoire du nœud, entre 128 MiB et 1 GiB. Pour le
changer, définissez `innodb_buffer_pool_size` dans `mariadb/90-custom.cnf`. Une mise à jour
déplace vers ce fichier une taille définie dans une version plus ancienne.

## phpMyAdmin

```mermaid
flowchart LR
    B[Browser] -- "https://host/07e1b87c3fa2/" --> N["nginx-app"]
    N -- "FastCGI :9001" --> A["phpmyadmin-app"]
    A --> M[("mariadb-app")]
    X["Bots scanning<br/>/phpmyadmin/"] -. "reach the site,<br/>not phpMyAdmin" .-> N
```

phpMyAdmin est servi sur un chemin aléatoire du site, comme
`https://www.example.org/07e1b87c3fa2/`. La page État affiche le lien. Les robots qui
analysent `/phpmyadmin/` ne le trouvent pas.

Le chemin change chaque fois que phpMyAdmin est activé dans Paramètres. Un chemin qui a fuité
cesse donc de fonctionner. Les autres modifications, un clonage, un déplacement ou une
restauration le conservent.

```sh
api-cli run module/lemp1/get-configuration | jq -r .phpmyadmin_path
```

Pour mieux le protéger, installez [CrowdSec](https://github.com/NethServer/ns8-crowdsec) sur le
nœud : il bannit les clients qui analysent le site. Désactivez phpMyAdmin quand personne ne
l'utilise. Une connexion phpMyAdmin en échec répond 200. CrowdSec ne voit donc pas les essais
de mots de passe sur la page de connexion. Le chemin aléatoire et un mot de passe `admin`
robuste constituent la véritable protection.

## Mail

La fonction PHP `mail()` et les tâches cron envoient les messages via le smarthost du cluster,
avec msmtp, quand le smarthost est activé. Le nom utilisé pour la commande SMTP EHLO est le nom
d'hôte. Un changement de smarthost redémarre PHP-FPM et cron, qui le relisent ainsi.

## LDAP

Définissez `user_domain` pour transmettre à PHP les identifiants de liaison d'un domaine
utilisateur, dans les variables `LEMP_LDAP_*`. Le site doit gérer lui-même la connexion LDAP.
Quand le mot de passe de liaison du domaine change, PHP-FPM et cron redémarrent pour le
recevoir.

Si le domaine utilisateur est retiré du cluster, PHP ne reçoit aucun identifiant LDAP. La page
Paramètres conserve le domaine et affiche un avertissement. Quand le domaine revient, PHP
reçoit de nouveau les identifiants sans rien avoir à faire.

## Sauvegarde, restauration et clonage

La sauvegarde contient un export de toutes les bases de données avec les comptes MariaDB. Les
mots de passe restent donc les mêmes. Elle contient aussi le volume `app`, les secrets et les
fichiers personnalisés.

Une restauration, un clonage et un déplacement donnent une copie identique : mêmes nom d'hôte,
paramètres, données et mots de passe. Un domaine utilisateur absent du cluster est aussi
conservé.

Un clone, ou une restauration à côté d'un original en fonctionnement, partage le nom d'hôte
avec lui, et l'un ou l'autre peut répondre. Supprimez l'un des deux, ou définissez un nouveau
nom d'hôte sur l'un d'eux dans Paramètres.

Une restauration, un clonage et un déplacement désactivent Let's Encrypt, car le DNS peut
encore pointer vers l'ancien nœud. Réactivez-le dans Paramètres quand le nom d'hôte pointe vers
le nouveau.

## Mise à jour

Une mise à jour télécharge l'image PHP de la nouvelle version du module, réécrit les fichiers
de configuration et redémarre les conteneurs. Elle supprime les images PHP qui ne sont plus
utilisées.

MariaDB met à niveau ses propres tables quand sa version change. Renovate suit toutes les
images de `build-images.sh` : MariaDB reste sur sa branche LTS, nginx sur sa branche stable, et
chaque image PHP sur sa propre version mineure. Une nouvelle version mineure de PHP est ajoutée
manuellement.

## Désinstallation

```sh
remove-module --no-preserve lemp1
```

Le module libère le domaine utilisateur. Le core supprime la route Traefik.

## Dépannage

Lisez les journaux du module dans l'interface NS8, ou sur le nœud :

```sh
journalctl _UID=$(id -u lemp1) -f
```

L'enregistrement des Paramètres échoue avec une erreur de configuration : un fichier
personnalisé est erroné. Le journal de la tâche indique le service et la ligne. Corrigez le
fichier, puis enregistrez de nouveau.

Le site répond 403 sur un fichier statique : nginx ne peut pas le lire. Lancez
**Réinitialiser les permissions**.

`db_password_required` ou `admin_password_required` : la première configuration exige les deux
mots de passe.

`php_memory_limit_too_low` : la limite mémoire doit être supérieure à la limite d'envoi.
