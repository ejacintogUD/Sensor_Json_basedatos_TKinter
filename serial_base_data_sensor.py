#!/usr/bin/env python3
"""Lectura de datos JSON por puerto serial y almacenamiento en SQLite."""

import json
import sqlite3
import sys

# Configuración de la base de datos SQLite
DB_PATH = "basededatos_temp.db"
TABLE_SQL = """
CREATE TABLE IF NOT EXISTS sensores(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_sensor TEXT NOT NULL,
    valor_sensor REAL NOT NULL,
    ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

# Sentencia SQL para crear la tabla de lecturas
def ensure_table(conn: sqlite3.Connection) -> None:
    """Crea la tabla de lecturas si no existe."""
    conn.execute(TABLE_SQL)
    conn.commit()


# Función para insertar una lectura en la base de datos
def insert_sensor_reading(conn: sqlite3.Connection, nombre: str, valor: float, ts: str | None) -> None:
    """Inserta una lectura individual en la tabla."""
    if ts:
        conn.execute(
            "INSERT INTO sensores (nombre_sensor, valor_sensor, ts) VALUES (?, ?, ?)",
            (nombre, valor, ts),
        )
    else:
        conn.execute(
            "INSERT INTO sensores (nombre_sensor, valor_sensor) VALUES (?, ?)",
            (nombre, valor),
        )
    conn.commit()


# Función para leer líneas del puerto serial
def iter_serial_lines(port: str, baud: int, timeout: int):
    """Genera líneas recibidas por el puerto serial."""
    try:
        import serial
    except ImportError:
        print("Falta el paquete 'pyserial'. Instálalo: pip install pyserial", file=sys.stderr)
        sys.exit(5)

    try:
        ser = serial.Serial(port, baudrate=baud, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        print(f"Error abriendo puerto serial {port}: {exc}", file=sys.stderr)
        sys.exit(4)

    try:
        while True:
            try:
                line = ser.readline()
            except Exception as exc:  # noqa: BLE001
                print(f"Error leyendo serial: {exc}", file=sys.stderr)
                break
            if not line:
                continue
            try:
                yield line.decode("utf-8", errors="replace").strip()
            except Exception:  # noqa: BLE001
                yield line.decode("latin-1", errors="replace").strip()
    finally:
        ser.close()


# Función para manejar una línea JSON recibida
def handle_json_line(line: str, conn: sqlite3.Connection) -> None:
    """Procesa una línea JSON de temperatura."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        print(f"JSON invalido recibido: {exc}", file=sys.stderr)
        return

    if not isinstance(obj, dict):
        print("El JSON recibido no es un objeto, se omite.", file=sys.stderr)
        return

    print(f"Linea recibida: {line}")

    ts = obj.get("ts")
    temp_value = obj.get("temp")

    if temp_value is None:
        print("temp: null")
        sys.stdout.flush()
        return

    try:
        numeric_value = float(temp_value)
    except (TypeError, ValueError):
        print(f"temp: {temp_value}")
        sys.stdout.flush()
        return
    # Almacenar en la base de datos e imprimir por consola
    insert_sensor_reading(conn, "temp", numeric_value, ts)
    print(f"temp: {numeric_value:.4f} C")
    if ts is not None:
        print(f"ts: {ts}")
    sys.stdout.flush()

# Función principal
def main() -> None:
    # Inicializar base de datos
    conn = sqlite3.connect(DB_PATH)
    ensure_table(conn)
    # Configuración del puerto serial
    port = "/dev/ttyUSB0"
    baud = 115200
    timeout = 2
    # Leer y procesar líneas del puerto serial
    try:
        for line in iter_serial_lines(port, baud, timeout):
            if line:
                handle_json_line(line, conn)
    except KeyboardInterrupt:
        print("\nInterrumpido por usuario.", file=sys.stderr)
    finally:
        conn.close()


if __name__ == "__main__":
    main()

