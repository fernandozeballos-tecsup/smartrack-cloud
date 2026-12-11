
import os
import json

from datetime import datetime
from zoneinfo import ZoneInfo

from network_manager.database import get_connection

TIMEZONE = ZoneInfo("America/Lima")

HTTP_METHODS = {
    "CREATE_VLAN": "POST",
    "DELETE_VLAN": "DELETE",
    "ASSIGN_VLAN": "PATCH",
    "SHUTDOWN": "PATCH",
    "NO_SHUTDOWN": "PATCH",
    "RENAME_VLAN": "PATCH",
    "CHANGE_DESCRIPTION": "PATCH",
    "REMOVE_VLAN": "PATCH"
}


def log_event(
    action,
    target,
    status,
    details=None,
    operation_id=None,
    before=None,
    after=None,
    user=None
):
    timestamp = datetime.now(TIMEZONE)
    details = details or {}

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO network_events (
                    operation_id,
                    fecha_hora,
                    zona_horaria,
                    usuario,
                    dispositivo,
                    ip_dispositivo,
                    accion,
                    objetivo,
                    valor_anterior,
                    valor_nuevo,
                    estado,
                    metodo_http,
                    codigo_http,
                    detalles
                )
                VALUES (
                    %s,%s,%s,%s,%s,%s,%s,
                    %s,%s,%s,%s,%s,%s,%s
                )
            """, (
                operation_id,
                timestamp.replace(tzinfo=None),
                "America/Lima",
                user,
                "S1",
                os.getenv("SWITCH_HOST"),
                action,
                str(target),
                json.dumps(before, ensure_ascii=False),
                json.dumps(after, ensure_ascii=False),
                status,
                HTTP_METHODS.get(action),
                details.get("http_status"),
                json.dumps(details, ensure_ascii=False)
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_events():
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT
                    id,
                    fecha_hora,
                    dispositivo AS device,
                    accion AS action,
                    objetivo AS target,
                    estado AS status,
                    detalles AS details
                FROM network_events
                ORDER BY id DESC
                LIMIT 200
            """)

            rows = cursor.fetchall()

            for row in rows:
                timestamp = row.pop("fecha_hora")

                row["timestamp"] = timestamp.replace(
                    tzinfo=TIMEZONE
                ).isoformat(timespec="milliseconds")

            return rows

    finally:
        conn.close()
