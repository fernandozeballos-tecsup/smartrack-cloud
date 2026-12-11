
import sqlite3
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from network_manager.database import get_connection

DB = Path(__file__).resolve().parent / "audit.db"

if not DB.exists():
    raise SystemExit("No existe una base SQLite para migrar")

with sqlite3.connect(DB) as old:
    old.row_factory = sqlite3.Row
    rows = old.execute(
        "SELECT * FROM events ORDER BY id"
    ).fetchall()

conn = get_connection()
count = 0

try:
    with conn.cursor() as cursor:
        for row in rows:
            operation_id = f"legacy-sqlite-{row['id']}"

            cursor.execute("""
                SELECT id FROM network_events
                WHERE operation_id = %s
            """, (operation_id,))

            if cursor.fetchone():
                continue

            timestamp = datetime.fromisoformat(
                row["timestamp"]
            ).astimezone(
                ZoneInfo("America/Lima")
            ).replace(tzinfo=None)

            cursor.execute("""
                INSERT INTO network_events (
                    operation_id,
                    fecha_hora,
                    zona_horaria,
                    dispositivo,
                    accion,
                    objetivo,
                    estado,
                    detalles
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                operation_id,
                timestamp,
                "America/Lima",
                row["device"],
                row["action"],
                row["target"],
                row["status"],
                row["details"]
            ))

            count += 1

    conn.commit()
    print(f"Eventos migrados correctamente: {count}")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()
