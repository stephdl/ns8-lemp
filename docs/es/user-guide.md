# Guía del usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para la persona que crea y gestiona el sitio web: subir los archivos, conectar la
base de datos, instalar WordPress, añadir tareas cron y reglas de nginx. El módulo no tiene
cuenta FTP: se trabaja desde un shell en el nodo NS8, así que necesita acceso SSH a él. Su
administrador le da el nombre de la instancia, como `lemp1`, y el nombre de host del sitio.

Los ajustes del módulo (límites de PHP y contraseñas) se explican en la
[guía del administrador](admin-guide.md).

## Dónde van los archivos

```mermaid
flowchart LR
    Y["You, SSH on the node"] -- "runagent ... podman exec<br/>-u www-data" --> P["php-fpm-app<br/>git, curl, composer, rsync"]
    P -- "write" --> V[("app volume<br/>/app")]
    C["cron-app"] -- "write" --> V
    N["nginx-app"] -- "read only" --> V
    W[Visitors] --> N
```

El sitio reside en el volumen `app`, en `/app`. `php-fpm-app` y `cron-app` pueden escribir en
él. `nginx-app` solo lo lee, y no tiene git, curl ni composer. Por eso, añada siempre los
archivos a través de `php-fpm-app`, incluso para un sitio estático. nginx sirve después los
archivos estáticos por sí mismo.

Con un `document_root`, como `public` para Laravel o Symfony, nginx sirve `/app/public`. El
resto de `/app` queda fuera de la web.

## Subir el sitio

Abra un shell como `www-data`:

```sh
runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
```

Después, descargue el sitio con git, wget, curl, rsync, sftp, ftp o composer:

```sh
git clone https://example.org/my/site.git .
```

La imagen de PHP también tiene zip, unzip, nano, vim, tree y el cliente mariadb.

Una instancia nueva tiene una página `index.php` y una página `phpinfo.php`. Elimínelas cuando
el sitio esté dentro. `phpinfo.php` oculta las secciones Environment (entorno) y Variables, que
mostrarían la contraseña de la base de datos. Nunca llame a `phpinfo()` sin argumentos en una
página pública.

## Propietario y permisos

| Qué | Valor | Por qué |
| --- | --- | --- |
| Propietario | `www-data:www-data` (uid y gid 33) | PHP-FPM y cron se ejecutan con este usuario, y escriben las subidas, la caché y las actualizaciones |
| Archivos | `644` | nginx se ejecuta como `nginx` (uid 101) y necesita leerlos |
| Carpetas | `755` | el mismo motivo |
| Secretos que solo lee PHP | `600` | como `wp-config.php`, nginx nunca los sirve |

Un archivo estático en `600` responde 403: nginx no puede leerlo.

Un shell abierto sin `-u www-data` se ejecuta como root, y los archivos que crea pertenecen a
root. Para corregir el propietario y los permisos de todo el sitio, pida **Restablecer
permisos** en Configuración, en Archivos del sitio, o ejecute:

```sh
api-cli run module/lemp1/reset-permissions
```

Define el propietario, `755` en las carpetas y `644` en los archivos, para todo `/app`. Un
archivo que era ejecutable, como un script que ejecuta cron, recibe `755`. Funciona incluso
cuando el sitio está parado. Vuelva a ejecutar `chmod 600` en los secretos que mantiene en
`600`.

## Base de datos

El módulo crea la base de datos del sitio y su usuario. PHP los lee en estas variables:

```text
LEMP_DB_HOST  LEMP_DB_PORT  LEMP_DB_NAME  LEMP_DB_USER  LEMP_DB_PASSWORD
```

El host es `127.0.0.1` y el puerto `3306`. En un instalador que los pida, use estos valores.

Para tener una interfaz web, abra phpMyAdmin. Su enlace está en la página Estado del módulo, en
una ruta aleatoria como `https://www.example.org/07e1b87c3fa2/`. Inicie sesión con la cuenta
`admin` para crear otras bases de datos o usuarios, o con el usuario del sitio para ver solo la
base de datos del sitio.

Desde el shell del sitio:

```sh
mariadb -h "$LEMP_DB_HOST" -u "$LEMP_DB_USER" -p"$LEMP_DB_PASSWORD" "$LEMP_DB_NAME"
```

## WordPress

1. Pida a su administrador que ponga la plantilla nginx en **WordPress**, en Configuración, en
   Servidor web.

2. Abra un shell como `www-data` y descargue WordPress:

   ```sh
   runagent -m lemp1 podman exec -ti -u www-data -w /app php-fpm-app bash
   rm -f index.php phpinfo.php
   curl -sL https://wordpress.org/latest.tar.gz | tar xz --strip-components=1
   ```

3. En el mismo shell, cree `wp-config.php` con [WP-CLI](https://wp-cli.org/):

   ```sh
   curl -sLo /tmp/wp https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar
   php /tmp/wp config create --dbname="$LEMP_DB_NAME" --dbuser="$LEMP_DB_USER" \
       --dbpass="$LEMP_DB_PASSWORD" --dbhost="$LEMP_DB_HOST:$LEMP_DB_PORT" --skip-check
   ```

   Este paso es opcional. Sin él, el instalador del navegador pide el nombre de la base de
   datos, el usuario y la contraseña, con `127.0.0.1` como host.

4. Abra `https://www.example.org/` y termine la instalación: título del sitio, usuario
   administrador y contraseña. Sin Let's Encrypt, el certificado es autofirmado y el navegador
   muestra antes una advertencia.

Con la plantilla, los enlaces permanentes amigables funcionan. WP-Cron y la prueba de loopback
de Site Health (salud del sitio) funcionan, porque el sitio se alcanza a sí mismo a través de
Traefik. El correo pasa por el smarthost del clúster.

WP-CLI reside en `/tmp`, así que desaparece cuando el contenedor se reinicia. Descárguelo de
nuevo para usarlo.

## Cron

```mermaid
flowchart LR
    F["crontab file<br/>in the module state"] --> C["cron-app<br/>PHP image of the site"]
    C -- "runs as www-data" --> J["/app/cron.php"]
    C -- "output" --> L["journal"]
```

Las tareas cron están en el archivo `crontab` del directorio de estado del módulo. `cron-app`
las ejecuta con la imagen de PHP del sitio. La copia de seguridad, la restauración y la
clonación conservan el archivo.

```sh
runagent -m lemp1
vi crontab
```

Use el formato de `/etc/cron.d`, con un campo de usuario. Ejecute las tareas PHP como
`www-data`:

```text
*/5 * * * * www-data php /app/cron.php
```

Aplíquelo guardando la página Configuración, o bien:

```sh
runagent -m lemp1 systemctl --user restart cron-app.service
```

No use `crontab -e` en un contenedor: ese crontab se pierde en el siguiente reinicio.

Las tareas ven las variables `LEMP_*`, y `mail()` funciona desde ellas. Su salida va al diario:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=cron-app
```

## Correo

La función `mail()` de PHP envía a través del smarthost del clúster, cuando su administrador lo
ha activado. El remitente es la dirección definida en Configuración, o `noreply@<host>`.

## LDAP

Cuando el administrador selecciona un dominio de usuarios, PHP recibe las credenciales de
conexión de ese dominio:

```text
LEMP_LDAP_HOST  LEMP_LDAP_PORT  LEMP_LDAP_SCHEMA  LEMP_LDAP_BASE  LEMP_LDAP_USER  LEMP_LDAP_PASS
```

El sitio debe gestionar por sí mismo el inicio de sesión LDAP.

## Reglas personalizadas

Cada servicio tiene un archivo personalizado en el directorio de estado del módulo. El módulo lo
crea una sola vez, con un ejemplo comentado, y nunca lo sobrescribe. Se carga después de los
ajustes del módulo, así que prevalece. La copia de seguridad, la restauración y la clonación lo
conservan.

| Archivo | Servicio | Ejemplo |
| --- | --- | --- |
| `nginx/custom.d/*.conf` | nginx, dentro del bloque `server` | `location /private/ { deny all; }` |
| `php/php.d/90-custom.ini` | PHP | `max_input_vars = 5000` |
| `php/fpm.d/90-custom.conf` | pool de PHP-FPM, empiece con `[www]` | `pm.max_requests = 500` |
| `mariadb/90-custom.cnf` | MariaDB, empiece con `[mysqld]` | `max_connections = 300` |
| `crontab` | tareas cron | `*/5 * * * * www-data php /app/cron.php` |

Edite los archivos desde el entorno del módulo:

```sh
runagent -m lemp1
vi php/php.d/90-custom.ini
```

Después, guarde la página Configuración, o ejecute `configure-module` de nuevo. El módulo prueba
nginx, PHP-FPM, PHP y MariaDB con los nuevos archivos antes del reinicio. Un archivo erróneo
detiene la acción, con el error en el registro de la tarea, y el sitio en ejecución conserva su
configuración.

Compruebe los valores aplicados:

```sh
runagent -m lemp1 podman exec nginx-app nginx -T
runagent -m lemp1 podman exec php-fpm-app php -i
runagent -m lemp1 podman exec php-fpm-app php-fpm -tt
runagent -m lemp1 podman exec mariadb-app mariadbd --print-defaults
```

### De .htaccess a nginx

nginx nunca lee un archivo `.htaccess`, y nunca lo sirve. Puede quedarse en el sitio. WordPress
y los frameworks que envían todas las peticiones a `index.php` no necesitan ninguna regla: la
plantilla ya lo hace.

Las demás reglas van en un archivo de `nginx/custom.d/`, como `50-app.conf`:

| `.htaccess` de Apache | `custom.d` de nginx |
| --- | --- |
| `RewriteRule ^old/(.*)$ /new/$1 [R=301,L]` | `rewrite ^/old/(.*)$ /new/$1 permanent;` |
| `Require all denied` en `private/` | `location ^~ /private/ { deny all; }` |
| `RewriteRule ^article/([0-9]+)$ index.php?id=$1 [L]` | `location ~ ^/article/([0-9]+)$ { try_files $uri /index.php?id=$1; }` |

Una línea `php_value` no es para nginx. Póngala en `php/php.d/90-custom.ini`, sin el prefijo:
`php_value max_input_vars 5000` se convierte en `max_input_vars = 5000`.

### Ejemplos de nginx

Cada bloque va en un archivo de `nginx/custom.d/`.

**Contraseña en una carpeta.** Cree primero el archivo de contraseñas, donde `editor` es el
nombre de usuario:

```sh
runagent -m lemp1
printf 'editor:%s\n' "$(podman exec -i php-fpm-app openssl passwd -apr1 -stdin <<<'<password>')" > nginx/custom.d/htpasswd
```

Después, la regla:

```nginx
location ^~ /admin-area/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/lemp-custom.d/htpasswd;
}
```

**Solo una red.** nginx confía en la dirección de cliente que envía Traefik, así que se
comprueba la dirección real:

```nginx
location ^~ /intranet/ {
    allow 192.168.1.0/24;
    deny all;
}
```

**Caché del navegador para los archivos estáticos.** La plantilla `wordpress` ya lo hace:

```nginx
location ~* \.(?:css|js|png|jpe?g|gif|svg|webp|woff2?)$ {
    expires 30d;
    access_log off;
}
```

**Compresión y cabeceras de seguridad:**

```nginx
gzip on;
gzip_types text/css application/javascript application/json image/svg+xml;
add_header X-Frame-Options SAMEORIGIN always;
add_header X-Content-Type-Options nosniff always;
```

Un `location` con su propio `add_header` pierde las cabeceras definidas fuera de él: repítalas
dentro.

**Respuesta fija para una sonda de supervisión:**

```nginx
location = /health { return 200 "ok\n"; }
```

## Registros

nginx escribe en el diario cada petición con la dirección real del cliente, y PHP sus errores:

```sh
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=nginx-app
journalctl _UID=$(id -u lemp1) CONTAINER_NAME=php-fpm-app
```
