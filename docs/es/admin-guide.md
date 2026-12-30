# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo. La persona que crea el sitio
tiene su propia [guía del usuario](user-guide.md). El funcionamiento interno del módulo se
explica en [arquitectura](architecture.md).

Los ejemplos usan la instancia `lemp1`.

## Instalación

Desde el Centro de Software, o en el nodo líder:

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `lemp1`. Los volúmenes
`app` y `mariadb-data` se pueden colocar en un disco adicional durante la instalación. En un
mismo nodo pueden funcionar varias instancias, cada una con su propio nombre de host.

## Páginas del módulo

**Estado** muestra los servicios, las imágenes, los volúmenes, el enlace al sitio y el enlace a
phpMyAdmin. También muestra las versiones en ejecución de nginx, PHP, MariaDB y phpMyAdmin.

**Configuración** contiene el nombre de host, Let's Encrypt, la raíz del sitio, la plantilla
nginx, la versión y los límites de PHP, la base de datos, las contraseñas, phpMyAdmin, el
dominio de usuarios, el remitente del correo y **Restablecer permisos**. Un certificado
rechazado detiene el guardado: no cambia ningún ajuste.

**Acerca de** muestra la versión del módulo.

## Ajustes

Rellene la página Configuración, o envíe el JSON por stdin, para que las contraseñas no queden
en el historial del shell:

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

Consulte los ajustes con `api-cli run module/lemp1/get-configuration`. Nunca devuelve una
contraseña, solo si está definida.

Todos los campos son obligatorios, excepto `db_password` y `admin_password`.

Guardar los ajustes reinicia todos los contenedores del módulo, así que el sitio no está
disponible durante unos segundos. Antes de eso, el módulo prueba los nuevos archivos de nginx,
PHP y MariaDB en contenedores desechables. Un archivo rechazado detiene la acción y el sitio en
ejecución conserva su configuración.

### Campos

- `host`: nombre de host del sitio, con al menos un punto. No debe estar en uso por otra ruta
  de Traefik. HTTP siempre se redirige a HTTPS.
- `lets_encrypt`: solicitar un certificado Let's Encrypt (true/false).
- `php_version`: una de las versiones de PHP que ofrece la página Configuración, como `8.4`. El
  nodo descarga solo la versión seleccionada y elimina las demás.
- `document_root`: subdirectorio de `/app` que sirve nginx, como `public` para Laravel o
  Symfony. Vacío para `/app`. No puede salir de `/app`.
- `nginx_preset`: `generic` o `wordpress`, véase más abajo.
- `php_memory_limit`, `php_upload_max_filesize`, `php_max_execution_time`,
  `fpm_pm_max_children`: los límites de PHP, véase más abajo.
- `php_timezone`: zona horaria de PHP, como `Europe/Paris`.
- `phpmyadmin_enabled`: servir phpMyAdmin en su ruta aleatoria (true/false).
- `db_name`, `db_user`: base de datos y usuario del sitio. Letras, dígitos y `_`, hasta 64 y 32
  caracteres. `root`, `admin`, `mysql`, `mariadb.sys` y `healthcheck` se rechazan como usuario.
  No pueden cambiar después de la primera configuración.
- `db_password`, `admin_password`: contraseñas del usuario del sitio y de la cuenta `admin` de
  MariaDB. Obligatorias en la primera configuración. Omítalas después para conservar las
  actuales. Al menos 8 caracteres, con una letra minúscula, una letra mayúscula, un dígito y un
  símbolo.
- `user_domain`: dominio de usuarios cuyas credenciales de conexión se entregan a PHP. Vacío
  para ninguno.
- `mail_from`: remitente de la función `mail()` de PHP. Vacío significa `noreply@<host>`.

### PHP 8.6

PHP 8.6 es experimental: cinco extensiones proceden de commits no publicados en ninguna versión
y la imagen es thread-safe.

PHP 8.6 usa de forma predeterminada cookies de sesión más estrictas. `session.cookie_httponly`
está en On, `session.cookie_samesite` es Lax y `session.use_strict_mode` está en On. En PHP 8.5
están en Off, vacío y Off. Un inicio de sesión que vuelve mediante un POST desde otro sitio,
como un SSO o una página de pago, puede perder su sesión. Cambie los valores en
`php/php.d/90-custom.ini`.

La imagen 8.6 es thread-safe (ZTS), las demás imágenes no. Una extensión personalizada se debe
volver a compilar para ella. Cinco extensiones proceden de commits no publicados en ninguna
versión: igbinary, imagick, imap, memcached y msgpack.

### Límites de PHP

La página Configuración muestra controles deslizantes para estos valores.

| Ajuste | Rango | Predeterminado |
| --- | --- | --- |
| `php_memory_limit` | de 128M a 4096M, mayor que el límite de subida | 512M |
| `php_upload_max_filesize` | de 2M a 2048M | 100M |
| `php_max_execution_time` | de 0 a 3600 segundos, 0 para no poner límite | 600 |
| `fpm_pm_max_children` | de 1 a 100 | 10 |

El límite de subida también define `post_max_size`, el tamaño del cuerpo en nginx y el límite
de subida de phpMyAdmin. Sin límite de ejecución, PHP nunca detiene el script. nginx sigue
esperando un día como máximo, y phpMyAdmin mantiene sus propios 600 segundos.

Una actualización devuelve a estos rangos los valores de una versión anterior, y registra cada
cambio.

### Plantillas nginx

- `generic`: toda ruta desconocida va a `index.php`. Sirve para la mayoría de los frameworks
  PHP.
- `wordpress`: lo mismo, más el endurecimiento de WordPress. Se deniegan `xmlrpc.php` y
  `wp-config.php`, los archivos PHP bajo `wp-content/uploads/` nunca se ejecutan, y el
  navegador guarda en caché los archivos estáticos durante 30 días.

En las dos plantillas, los archivos ocultos como `.htaccess`, `.git` y `.env` nunca se sirven.
`.well-known/` se sigue sirviendo, para Let's Encrypt y otras herramientas.

## Base de datos

El módulo crea la base de datos del sitio y su usuario, con todos los derechos solo sobre esa
base. La cuenta `admin` tiene todos los derechos sobre todas las bases de datos. Entréguela a
quien necesite crear otras bases o usuarios en phpMyAdmin.

La cuenta `root` de MariaDB solo funciona dentro de `mariadb-app`, con una contraseña
aleatoria. El módulo la usa para los volcados y los cambios de cuentas.

El buffer pool de InnoDB ocupa el 5% de la memoria del nodo, entre 128 MiB y 1 GiB. Para
cambiarlo, defina `innodb_buffer_pool_size` en `mariadb/90-custom.cnf`. Una actualización
traslada a ese archivo un tamaño definido en una versión anterior.

## phpMyAdmin

```mermaid
flowchart LR
    B[Browser] -- "https://host/07e1b87c3fa2/" --> N["nginx-app"]
    N -- "FastCGI :9001" --> A["phpmyadmin-app"]
    A --> M[("mariadb-app")]
    X["Bots scanning<br/>/phpmyadmin/"] -. "reach the site,<br/>not phpMyAdmin" .-> N
```

phpMyAdmin se sirve en una ruta aleatoria del sitio, como
`https://www.example.org/07e1b87c3fa2/`. La página Estado muestra el enlace. Los bots que
exploran `/phpmyadmin/` no lo encuentran.

La ruta cambia cada vez que se activa phpMyAdmin en Configuración, así que una ruta que se haya
filtrado deja de funcionar. Los demás cambios, una clonación, un traslado o una restauración la
conservan.

```sh
api-cli run module/lemp1/get-configuration | jq -r .phpmyadmin_path
```

Para protegerlo más, instale [CrowdSec](https://github.com/NethServer/ns8-crowdsec) en el nodo:
bloquea a los clientes que exploran el sitio. Desactive phpMyAdmin cuando nadie lo use. Un
inicio de sesión fallido en phpMyAdmin responde 200, así que CrowdSec no ve los intentos de
adivinar la contraseña en la página de inicio de sesión. La ruta aleatoria y una contraseña
`admin` robusta son la verdadera protección.

## Correo

La función `mail()` de PHP y las tareas cron envían a través del smarthost del clúster, con
msmtp, cuando el smarthost está activado. El nombre SMTP EHLO es el nombre de host. Un cambio
de smarthost reinicia PHP-FPM y cron, para que lo vuelvan a leer.

## LDAP

Defina `user_domain` para entregar a PHP las credenciales de conexión de un dominio de
usuarios, en las variables `LEMP_LDAP_*`. El sitio debe gestionar por sí mismo el inicio de
sesión LDAP. Cuando cambia la contraseña de enlace del dominio, PHP-FPM y cron se reinician
para obtenerla.

Si el dominio de usuarios se elimina del clúster, PHP no recibe credenciales LDAP.
Configuración conserva el dominio y muestra una advertencia. Cuando el dominio vuelve, PHP las
recibe de nuevo sin tener que hacer nada.

## Copia de seguridad, restauración y clonación

La copia de seguridad contiene un volcado de todas las bases de datos con las cuentas de
MariaDB, así que las contraseñas siguen siendo las mismas. También contiene el volumen `app`,
los secretos y los archivos personalizados.

Una restauración, una clonación y un traslado dan una copia idéntica: mismo nombre de host,
ajustes, datos y contraseñas. También se conserva un dominio de usuarios que no está en el
clúster.

Un clon, o una restauración junto a un original en funcionamiento, comparte el nombre de host
con él, y puede responder cualquiera de los dos. Elimine uno de ellos, o indique un nuevo
nombre de host a uno de ellos en Configuración.

Una restauración, una clonación y un traslado desactivan Let's Encrypt, porque es posible que
el DNS siga apuntando al nodo antiguo. Vuelva a activarlo en Configuración cuando el nombre de
host apunte al nuevo.

## Actualización

Una actualización descarga la imagen de PHP de la nueva versión del módulo, vuelve a escribir
los archivos de configuración y reinicia los contenedores. Elimina las imágenes de PHP que ya
no se usan.

MariaDB actualiza sus propias tablas cuando cambia su versión. Renovate sigue todas las
imágenes de `build-images.sh`: MariaDB permanece en su rama LTS, nginx en su rama estable, y
cada imagen de PHP en su propia versión menor. Una nueva versión menor de PHP se añade a mano.

## Desinstalación

```sh
remove-module --no-preserve lemp1
```

El módulo libera el dominio de usuarios. El core elimina la ruta de Traefik.

## Resolución de problemas

Lea los registros del módulo en la interfaz de NS8, o en el nodo:

```sh
journalctl _UID=$(id -u lemp1) -f
```

El guardado en Configuración falla con un error de configuración: un archivo personalizado está
mal. El registro de la tarea indica el servicio y la línea. Corrija el archivo y vuelva a
guardar.

El sitio responde 403 en un archivo estático: nginx no puede leerlo. Ejecute **Restablecer
permisos**.

`db_password_required` o `admin_password_required`: la primera configuración necesita las dos
contraseñas.

`php_memory_limit_too_low`: el límite de memoria debe ser mayor que el límite de subida.
