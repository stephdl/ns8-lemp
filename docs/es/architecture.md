# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-lemp por dentro. Para el uso diario del módulo, consulte la
[guía del administrador](admin-guide.md).

## Red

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

El core asigna un puerto TCP. Con él, el pod publica nginx en `127.0.0.1` del nodo, detrás de
Traefik. No hay nada más abierto.

El pod usa slirp4netns con `allow_host_loopback`: el loopback del nodo es `10.0.2.2` dentro del
pod. El nombre `accountprovider` y el nombre de host del sitio apuntan a él. Así PHP llega al
proxy LDAP, y el sitio se alcanza a sí mismo a través de Traefik, para WP-Cron y las pruebas de
loopback. El nombre de host del pod es el nombre de host del sitio, que se usa como nombre SMTP
EHLO.

nginx confía en `X-Forwarded-For` desde `10.0.2.0/24` y `127.0.0.1`, así que registra y filtra
según la dirección real del cliente. PHP recibe de nginx `HTTPS on` y el puerto 443.

## Componentes

| Contenedor | Imagen | Función |
| --- | --- | --- |
| `nginx-app` | `docker.io/nginx`, rama estable | servidor web, solo lee `/app` |
| `php-fpm-app` | `ghcr.io/stephdl/lemp-php8.x` | PHP-FPM de la versión seleccionada |
| `cron-app` | la misma imagen que `php-fpm-app` | tareas cron del sitio |
| `mariadb-app` | `docker.io/mariadb`, rama LTS | bases de datos |
| `phpmyadmin-app` | `docker.io/phpmyadmin`, variante fpm | FPM de phpMyAdmin, sus archivos se montan en solo lectura en `nginx-app` |

`phpmyadmin-app` solo se ejecuta cuando `phpmyadmin_enabled` está activado.

### Imágenes de PHP

El módulo compila una imagen por cada versión menor de PHP, a partir de
`docker.io/php:8.x-fpm-trixie`, etiquetada como el módulo:
`ghcr.io/stephdl/lemp-php8.4:<module version>`. Añade las extensiones de PHP de ns8-lamp,
composer, msmtp, cron y las herramientas de administración: git, curl, wget, rsync, ssh, ftp,
zip, unzip, vim, nano, tree, pwgen y el cliente mariadb. La compilación falla si falta una
extensión o si le falta una biblioteca compartida.

Ninguna versión estable de igbinary, imagick, imap, memcached y msgpack es compatible todavía
con PHP 8.6. Sus commits están fijados en `php86_extension_pins` en `build-images.sh` y solo se
pasan a la compilación 8.6. La compilación 8.6 también tiene su propio instalador,
`php86_extension_installer_image`, porque el antiguo necesita pecl, que la imagen 8.6 ya no
tiene. Elimine la matriz y su `--build-arg` cuando existan versiones estables.

`configure-module` y la actualización descargan solo la versión seleccionada.
`lemp-clean-php-images` elimina las demás imágenes de PHP después del reinicio.

El entrypoint copia `index.php` y `phpinfo.php` en un volumen `app` vacío, nunca en un sitio
existente. Para `cron-app`, escribe las variables `LEMP_*` en un archivo privado que lee cada
tarea, y envía la salida de las tareas al registro del contenedor a través de una tubería.

### Unidades de systemd

`lemp.service` crea el pod. Requiere `mariadb-app`, `php-fpm-app`, `nginx-app` y `cron-app`, y
tiene una dependencia débil de `phpmyadmin-app`. MariaDB arranca primero y espera a su comprobación de estado. Antes de
que arranque PHP-FPM, `discover-smarthost` y `discover-ldap` escriben los ajustes del smarthost
y de LDAP en archivos de entorno privados.

## Archivos de configuración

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

`lemp-render-config` escribe los archivos del módulo a partir de sus ajustes. Crea cada archivo
personalizado una sola vez y nunca lo sobrescribe. Los archivos personalizados se cargan
después de los generados, así que prevalecen.

| Archivo generado | Archivo personalizado | Montado en |
| --- | --- | --- |
| `php/php.d/50-ns8.ini` | `php/php.d/90-custom.ini` | `/etc/lemp/php.d`, PHP-FPM y cron |
| `php/fpm.d/50-ns8.conf` | `php/fpm.d/90-custom.conf` | `/etc/lemp/fpm.d`, PHP-FPM |
| `mariadb/50-ns8.cnf` | `mariadb/90-custom.cnf` | `/etc/mysql/conf.d` |
| `nginx/default.conf` | `nginx/custom.d/*.conf` | `/etc/nginx/conf.d`, `/etc/nginx/lemp-custom.d` |
| `phpmyadmin/zz-docker.conf` | ninguno | pool FPM de phpMyAdmin en el puerto 9001 |
| ninguno | `crontab` | `/etc/lemp/crontab`, cron |

`configure-module` ejecuta las pruebas antes de guardar cualquier ajuste. La prueba de PHP
falla ante cualquier advertencia de PHP, ya que PHP acepta una línea ini incorrecta con solo una
advertencia. Las cuatro pruebas se ejecutan en paralelo.

El pool de PHP-FPM pasa a PHP las variables `LEMP_DB_*`, y las `LEMP_LDAP_*` solo cuando hay un
dominio de usuarios vinculado.

## Cuentas de la base de datos

`create-module` escribe una contraseña `root` aleatoria. `lemp-apply-db` crea la base de datos
del sitio en `utf8mb4`, el usuario del sitio con todos los derechos sobre ella, y el usuario
`admin` con todos los derechos y la opción grant. El SQL pasa por stdin, así que las
contraseñas nunca aparecen en una línea de comandos. Se ejecuta en cada configuración y define
`DB_PASSWORD_SET` y `ADMIN_PASSWORD_SET` cuando MariaDB tiene las contraseñas.

Una contraseña se escribe en `secrets/` antes de que MariaDB la aplique: una ejecución fallida
vuelve a intentarlo con el mismo valor.

## Copia de seguridad y restauración

```mermaid
flowchart LR
    M[("mariadb-app")] -- "mariadb-dump --all-databases" --> D["state/lemp.sql"]
    D --> R["Restic backup"]
    V[("app volume")] --> R
    S["secrets, custom files, crontab"] --> R
```

Antes de la copia de seguridad, `module-dump-state` vuelca todas las bases de datos, con las
rutinas, los eventos y las cuentas. `module-cleanup-state` elimina el volcado después. La copia
de seguridad también contiene el volumen `app`, los secretos y los archivos personalizados. El
volumen `mariadb-data` y los archivos generados no se incluyen en la copia: se reconstruyen.

`restore-module` vuelve a copiar los ajustes y la ruta de phpMyAdmin, y después carga el volcado
en un contenedor temporal de MariaDB sin red. Vuelve a definir las cuentas de comprobación de
estado, ya que el volcado trae las del origen. Después ejecuta `configure-module` con los
ajustes del origen, sin contraseñas: los secretos restaurados las conservan. `clone-module` hace
lo mismo, para una clonación y para un traslado. La petición procede de `lemp_copy.py`, siempre
con Let's Encrypt desactivado.

`configure-module` acepta sin comprobación el host y el dominio de usuarios ya guardados: una
copia puede compartir el host de su origen, y su dominio puede no existir. Se rechaza un host
nuevo que ya se use en otra parte, o un dominio nuevo que no esté en el clúster.

## Eventos y actualización

`smarthost-changed` reinicia `php-fpm-app` y `cron-app`, que leen sus archivos de entorno al
arrancar.

`lemp-domain-changed` gestiona `user-domain-changed` y `service-ldap-changed`. Un dominio
interno que vuelve envía solo el segundo. El script vincula el dominio, porque el core se niega
a vincular uno que no existe, y espera a que el proxy LDAP le asigne un puerto. Después
reinicia los mismos contenedores, solo si las credenciales no son las mismas. Solo vincula
cuando es necesario: una vinculación hace que los proveedores de cuentas vuelvan a enviar
`service-ldap-changed`.

`update-module.d` se ejecuta en orden:

| Paso | Hace |
| --- | --- |
| `10normalize_settings` | da una ruta aleatoria de phpMyAdmin a las instancias antiguas, traslada un tamaño de InnoDB antiguo al archivo personalizado, devuelve los ajustes a su rango |
| `20restart` | descarga la imagen de PHP, escribe los archivos, reinicia los contenedores, elimina las imágenes de PHP antiguas |

## Acciones

| Acción | Hace |
| --- | --- |
| `create-module` | contraseña root aleatoria, archivos de secretos vacíos |
| `configure-module` | valida, prueba los archivos, define la ruta, el entorno, las contraseñas y el dominio de usuarios, descarga PHP, reinicia, aplica la base de datos |
| `get-configuration` | lee los ajustes, los dominios de usuarios, el estado del smarthost y las versiones, nunca una contraseña |
| `reset-permissions` | devuelve `/app` a `www-data`, carpetas en `755` y archivos en `644` |
| `clone-module`, `restore-module` | copia y restauración |
| `destroy-module` | libera el dominio de usuarios |
