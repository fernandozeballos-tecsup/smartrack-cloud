#!/bin/bash
set -euo pipefail
umask 077

DIR_REPO="$(cd "$(dirname "$0")" && pwd)"
CONF_DIR="/etc/smartrack"

if [[ "$EUID" -ne 0 ]]; then
    echo "Ejecutar con sudo"
    exit 1
fi

if [[ "$DIR_REPO" != "/opt/smartrack-cloud" ]]; then
    echo "Este instalador esta preparado para AWS"
    exit 1
fi

echo "[NMS 1/7] Instalando dependencias"

apt-get install -y \
    python3 python3-venv python3-pip \
    mariadb-server mariadb-client \
    nginx apache2-utils openssl

echo "[NMS 2/7] Preparando usuario de servicio"

if ! id smartrack-nms >/dev/null 2>&1; then
    useradd --system \
        --no-create-home \
        --shell /usr/sbin/nologin \
        smartrack-nms
fi

install -d -m 700 "$CONF_DIR"

echo "[NMS 3/7] Preparando credenciales"

SECRETS="$CONF_DIR/nms-bootstrap.env"

if [[ ! -f "$SECRETS" ]]; then
    cat > "$SECRETS" <<FIN
DB_PASSWORD=$(openssl rand -hex 24)
NMS_VIEW_PASSWORD=$(openssl rand -hex 24)
NMS_WEB_PASSWORD=$(openssl rand -hex 24)
FIN
    chmod 600 "$SECRETS"
fi

source "$SECRETS"

echo "[NMS 4/7] Preparando MariaDB"

systemctl enable --now mariadb

mariadb --default-character-set=utf8mb4 \
    < "$DIR_REPO/basedatos/network_audit.sql"

mariadb <<SQL
CREATE USER IF NOT EXISTS
'smartrack_nms'@'localhost'
IDENTIFIED BY '$DB_PASSWORD';

ALTER USER 'smartrack_nms'@'localhost'
IDENTIFIED BY '$DB_PASSWORD';

GRANT SELECT, INSERT
ON smartrack_nms.network_events
TO 'smartrack_nms'@'localhost';

CREATE USER IF NOT EXISTS
'nms_admin'@'localhost'
IDENTIFIED BY '$NMS_VIEW_PASSWORD';

ALTER USER 'nms_admin'@'localhost'
IDENTIFIED BY '$NMS_VIEW_PASSWORD';

GRANT SELECT ON smartrack_nms.*
TO 'nms_admin'@'localhost';
FLUSH PRIVILEGES;
SQL

if [[ ! -f "$CONF_DIR/nms.env" ]]; then
    cat > "$CONF_DIR/nms.env" <<FIN
SWITCH_HOST=
SWITCH_USER=
SWITCH_PASSWORD=
SWITCH_VERIFY_SSL=true
DB_HOST=localhost
DB_PORT=3306
DB_NAME=smartrack_nms
DB_USER=smartrack_nms
DB_PASSWORD=$DB_PASSWORD
FIN
    chmod 600 "$CONF_DIR/nms.env"
fi

echo "[NMS 5/7] Preparando Python"

python3 -m venv /opt/smartrack-nms-venv

/opt/smartrack-nms-venv/bin/pip install \
    -r "$DIR_REPO/network_manager/requirements.txt"

echo "[NMS 6/7] Configurando systemd"

install -m 644 \
    "$DIR_REPO/deploy/nms/smartrack-nms.service" \
    /etc/systemd/system/smartrack-nms.service

install -d \
    /etc/systemd/system/smartrack-nms.service.d

install -m 644 \
    "$DIR_REPO/deploy/nms/security.conf" \
    /etc/systemd/system/smartrack-nms.service.d/security.conf

systemctl daemon-reload

echo "[NMS 7/7] Configurando Nginx"

if [[ ! -f /etc/nginx/smartrack-nms.htpasswd ]]; then
    printf '%s\n' "$NMS_WEB_PASSWORD" |
        htpasswd -B -i -c \
        /etc/nginx/smartrack-nms.htpasswd nmsadmin
fi

chown root:www-data /etc/nginx/smartrack-nms.htpasswd
chmod 640 /etc/nginx/smartrack-nms.htpasswd

install -m 644 \
    "$DIR_REPO/deploy/nms/nginx.conf" \
    /etc/nginx/sites-available/smartrack-nms

ln -sfn /etc/nginx/sites-available/smartrack-nms \
    /etc/nginx/sites-enabled/smartrack-nms

nginx -t

systemctl enable nginx
systemctl reload-or-restart nginx

echo "======================================"
echo " SMART RACK NMS INSTALADO"
echo " Base de datos preparada"
echo " Nginx configurado"
echo " Servicio systemd preparado"
echo " Puerto privado: 8080"
echo " Pendiente: VPN y credenciales RESTCONF"
echo "======================================"
