# ns8-lemp

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

Aloje un sitio web PHP en [NethServer 8](https://github.com/NethServer/ns8-core), con nginx,
PHP-FPM, MariaDB y phpMyAdmin. Cada instancia sirve un solo nombre de host y tiene una sola base de
datos del sitio. Elija una versión de PHP y una plantilla para WordPress o para un framework PHP, y
conserve sus propios ajustes de nginx, PHP y MariaDB entre actualizaciones.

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

El sitio reside en el volumen `app`. PHP lee la configuración de su base de datos en las
variables `LEMP_DB_*`. phpMyAdmin se oculta en una ruta aleatoria. Las tareas cron se ejecutan
en su propio contenedor con la imagen de PHP del sitio. La función `mail()` de PHP envía a
través del smarthost del clúster.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): para el administrador de NS8. Instalación,
  ajustes, contraseñas, límites de PHP, phpMyAdmin, correo, LDAP, copia de seguridad,
  actualización, resolución de problemas.
- [Guía del usuario](docs/es/user-guide.md): para la persona que crea el sitio. Subir los
  archivos, permisos, base de datos, WordPress, cron, reglas personalizadas de nginx y PHP.
- [Arquitectura](docs/es/architecture.md): contenedores, imágenes, archivos generados, pruebas de
  configuración, copia de seguridad y acciones.

## Inicio rápido

```sh
add-module ghcr.io/stephdl/lemp:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `lemp1`. Después, rellene
la página Configuración, o envíe el JSON por stdin, para que las contraseñas no queden en el
historial del shell:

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

Let's Encrypt necesita que `host` sea un nombre de dominio público válido que apunte al nodo.
Ponga `lets_encrypt` a `true` solo en ese caso. Abra `https://www.example.org/`: una instancia
nueva muestra una página `index.php` y una página `phpinfo.php`. Después, siga la
[guía del usuario](docs/es/user-guide.md) para subir el sitio.

## Limitaciones conocidas

- Un sitio y un nombre de host por instancia.
- No hay ninguna cuenta FTP o SFTP para el sitio. Los archivos se introducen mediante un shell
  en el nodo.
- No hay `.htaccess`: las reglas van en archivos de nginx. Consulte la guía del usuario.
- Guardar los ajustes reinicia todos los contenedores: el sitio no está disponible durante unos
  segundos.
- `db_name` y `db_user` no pueden cambiar después de la primera configuración.

## Pruebas

Las pruebas de Robot Framework de [tests/](tests/) instalan el módulo y comprueban los ajustes,
las contraseñas, phpMyAdmin y su ruta aleatoria, la plantilla de WordPress, los archivos
personalizados, el restablecimiento de permisos, cron, el volcado de la copia de seguridad, los
límites de PHP, las cinco versiones de PHP y la eliminación.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/lemp:latest
```

Las pruebas unitarias de [tests/unit/](tests/unit/) comprueban las reglas de los ajustes, el
patrón de la raíz del sitio, los archivos de nginx, PHP y MariaDB generados, y el paso de los
límites de PHP. Solo necesitan podman y se ejecutan con Python 3.11 y 3.13.

```sh
tests/unit/run.sh
```

La CI las ejecuta antes de cada compilación de imagen, y un fallo detiene la compilación.
Después de compilar la imagen, ejecuta el escenario `install` en un nodo QEMU.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil, euskera, neerlandés y árabe, en `ui/public/i18n/<lang>/translation.json`. Este
README y las páginas de `docs/` están traducidos al francés, español, italiano y alemán, en
`README.<lang>.md` y `docs/<lang>/`.
