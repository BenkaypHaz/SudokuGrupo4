# Fases 6 y 7 · Despliegue en Linux y administración

Guía para publicar el Sudoku en una VM Linux (por ejemplo, Ubuntu Server 24.04 LTS) y obtener las evidencias de las secciones 6.6, 7 y 8. Cada paso deja una captura o salida de comando para el informe.

## 0. Servidor del grupo (desplegado)

| Dato | Valor |
|---|---|
| URL | https://grupo4sudokuuth.bid (certificado Let's Encrypt emitido por Caddy) |
| Proveedor | Microsoft Azure for Students · región North Central US |
| VM | `sudoku-grupo4`, tamaño Standard_B2ats_v2 (2 vCPU AMD, 1 GB RAM + 2 GB de swap), disco 30 GB |
| Sistema | Ubuntu Server 24.04 LTS · usuario `azureuser` (no root, grupo `docker`) |
| Acceso | Solo llave SSH (`PasswordAuthentication no`, `PermitRootLogin no`) |
| Firewall | Grupo de seguridad de Azure y `ufw`: solo 22, 80 y 443. El 5432 no responde desde fuera |
| DNS | Cloudflare, registro A `grupo4sudokuuth.bid → IP pública`, en modo *DNS only* para que Caddy obtenga su propio certificado |
| Código | `~/proyecto` (clon de este repositorio) con `.env` propio (permisos 600) |

Se intentó primero Oracle Cloud Free Tier (región Bogotá), pero no había capacidad para ninguna forma de VM; por eso se usó Azure for Students. La VM de Azure se creó desde Cloud Shell:

```bash
az group create -n rg-sudoku -l eastus
az vm create -g rg-sudoku -l northcentralus -n sudoku-grupo4 --image Ubuntu2404 \
  --size Standard_B2ats_v2 --admin-username azureuser --ssh-key-values "<llave pública>" \
  --public-ip-sku Standard --nsg-rule SSH
az vm open-port -g rg-sudoku -n sudoku-grupo4 --port 80,443 --priority 1010
```

Notas: la suscripción de estudiante solo permite ciertas regiones (`az policy assignment list`) y había que registrar los proveedores `Microsoft.Compute` y `Microsoft.Network` antes del primer `az vm create`.

## 1. Preparar el servidor (una vez)

Recursos orientativos: 1 a 2 vCPU, 2 GB de RAM (o 1 GB + 2 GB de swap), 20 GB de disco, IP pública.

```bash
# Como root (primera conexión): usuario sin privilegios con sudo
adduser sudoku
usermod -aG sudo sudoku
mkdir -p /home/sudoku/.ssh && cp ~/.ssh/authorized_keys /home/sudoku/.ssh/
chown -R sudoku:sudoku /home/sudoku/.ssh && chmod 700 /home/sudoku/.ssh

# Solo llave SSH: en /etc/ssh/sshd_config  →  PasswordAuthentication no · PermitRootLogin no
systemctl restart ssh

# Firewall: 22, 80 y 443
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw enable

# Swap de 2 GB si la VM tiene 1 GB de RAM
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

Instalar Docker Engine **desde el repositorio oficial** (https://docs.docker.com/engine/install/ubuntu/):

```bash
sudo apt update && sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update && sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker sudoku   # cerrar sesión y volver a entrar
```

> Los puertos publicados por Docker se abren aunque `ufw` no los permita, porque Docker agrega sus propias reglas de iptables. Por eso la base de datos **no lleva `ports:`** en `compose.yaml`: su protección es no publicarla.

**DNS:** crear un registro `A` del dominio (por ejemplo, `grupo4.<dominio>`) hacia la IP pública. Caddy obtiene y renueva el certificado solo cuando el DNS ya apunta al servidor y los puertos 80 y 443 están abiertos.

## 2. Procedimiento de despliegue (16 pasos)

| N.° | Paso | Comando o acción |
|---|---|---|
| 1 | Construir la imagen | `docker compose build web` |
| 2 | Ejecutar los servicios | `docker compose up -d` · `docker compose ps` |
| 3 | Redes internas y puertos | `docker network ls` · solo `proxy` publica 80/443 |
| 4 | Volúmenes | `docker volume ls` (pgdata, static, caddy_data, caddy_config) |
| 5 | Variables de entorno | `cp .env.example .env` y editar: dominio, clave secreta (`python3 -c "import secrets; print(secrets.token_urlsafe(50))"`), contraseña de PostgreSQL |
| 6 | Migraciones y estáticos | `docker compose exec web python manage.py migrate` · `docker compose exec web python manage.py collectstatic --noinput` · `docker compose exec web python manage.py generar_sudokus` |
| 7 | Servidor Linux | Usuario no root, llave SSH, Docker oficial, ufw con 22/80/443 (sección 1) |
| 8 | HTTPS, DEBUG=False, hosts | DNS → IP; `DJANGO_DEBUG=0`; `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` con el dominio · `docker compose exec web python manage.py check --deploy` |
| 9 | Secretos fuera del repositorio | `.env` está en `.gitignore`; solo se sube `.env.example` · `git check-ignore -v .env` |
| 10 | PostgreSQL sin exposición | Desde otra computadora: `nc -zv <IP> 5432` debe fallar |
| 11 | Acceso desde otra red | Abrir la URL con datos móviles; captura del candado |
| 12 | Logs | `docker compose logs -f web` · `docker compose logs proxy` |
| 13 | Iniciar, detener, reiniciar | `docker compose stop web` · `docker compose start web` · `docker compose restart web` |
| 14 | Actualizar conservando datos | `git pull` · `docker compose build web` · `docker compose up -d web` · `docker compose exec web python manage.py migrate`; comprobar que el historial sigue |
| 15 | Respaldo y recuperación | `bash scripts/respaldar.sh` · `bash scripts/restaurar.sh respaldos/<archivo>.dump` (sección 5) |
| 16 | Persistencia al recrear | `docker compose down` (**sin** `-v`) · `docker compose up -d`; usuarios y partidas siguen |

Crear el superusuario y el **usuario de prueba** que se indica en el README:

```bash
docker compose exec web python manage.py createsuperuser
```

No se permite publicar con `runserver`, con `DEBUG=True` ni con la base accesible desde internet.

## 3. Evidencias de arquitectura (tabla 7.1)

```bash
bash scripts/evidencias.sh        # genera docs/evidencias/<fecha>/evidencias.txt
```

Incluye `uname -m`, `lscpu`, `free -h`, `df -h`, el kernel del host y del contenedor (deben coincidir: los contenedores comparten el kernel de la VM), `docker images`, `docker history`, `docker compose top web`, `ps aux | grep gunicorn`, redes, volúmenes, puertos, `docker stats --no-stream` y los límites del contenedor.

### Caso S6: CPU de la generación frente al juego

```bash
# Terminal 1 (servidor)
bash scripts/monitorear.sh 30 generacion
# Terminal 2 (servidor)
docker compose exec web python manage.py generar_sudokus --cantidad 300
```

Luego repetir `scripts/monitorear.sh 60 juego` mientras alguien juega. Medición de referencia en la computadora de desarrollo (12 CPU, límite de 1 CPU para `web`), en `docs/evidencias/ejemplo-local/`:

| Momento | CPU de web | Memoria de web |
|---|---|---|
| En reposo | 0,01 % | 132 MiB / 512 MiB |
| Generando 450 tableros (4,4 s) | 91,5 % | 174 MiB / 512 MiB |

El pico queda cerca del 100 %: es el límite de 1 CPU que impone `deploy.resources.limits` mediante cgroups. La generación usa un solo núcleo porque Python ejecuta el backtracking en un solo hilo.

## 4. Prueba de carga (7.2)

Desde una computadora **fuera del servidor** y solo contra el servidor propio:

```bash
sudo apt install apache2-utils
bash scripts/prueba_carga.sh https://grupo4.<dominio>     # 3 corridas con -c 10 y 3 con -c 20
```

Al mismo tiempo, en el servidor: `bash scripts/monitorear.sh 120 carga`. Registrar en el informe solicitudes por segundo, tiempo medio, solicitudes fallidas y % de CPU y memoria de `web` y `db`, y explicarlos con los vCPU de la VM, los 3 trabajadores de Gunicorn y el límite de 1 CPU.

## 5. Respaldo y recuperación (7.4 · C17)

1. Jugar y registrar una partida.
2. `bash scripts/respaldar.sh` → `respaldos/respaldo_AAAA-MM-DD_HHMM.dump`.
3. Copiar el respaldo fuera del servidor: `scp sudoku@<IP>:~/Proyecto4-Sudoku/respaldos/<archivo>.dump .`
4. Borrar esa partida o un usuario de prueba desde `/admin/`.
5. `bash scripts/restaurar.sh respaldos/<archivo>.dump` (detiene `web`, restaura con `pg_restore --clean --if-exists` y vuelve a iniciar `web`).
6. Mostrar que el dato volvió.

Verificado en local: se borró un usuario después del respaldo y reapareció tras la restauración.

## 6. Fallo controlado (7.3)

Elegir uno, provocarlo en el momento acordado y documentar **síntoma → evidencia → causa → corrección → verificación**.

| Fallo | Cómo provocarlo | Qué se observa | Corrección |
|---|---|---|---|
| Base detenida | `docker compose stop db` | La página da error 500; `/salud/` responde 503; `docker compose ps` muestra `web` *unhealthy*; `docker compose logs web` muestra `OperationalError` | `docker compose start db` |
| Host no permitido | Quitar el dominio de `DJANGO_ALLOWED_HOSTS` en `.env` y `docker compose up -d web` | Respuesta **400 Bad Request**; `DisallowedHost` en los logs; el healthcheck también falla | Restaurar `.env` y `docker compose up -d web` |
| Variable mal escrita | Cambiar `POSTGRES_PASSWORD` en `.env` y `docker compose up -d web` | `password authentication failed` en `docker compose logs web` | Corregir `.env` y recrear `web` |
| Memoria insuficiente | Poner `memory: 64M` en `compose.yaml` y `docker compose up -d web` | Reinicios; `docker inspect --format '{{.State.OOMKilled}}' $(docker compose ps -q web)` → `true` | Volver a `512M` |
