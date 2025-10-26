#!/usr/bin/env python3
"""Serial JSON reader with SQLite storage and Tkinter plot."""

import json
import sqlite3
import sys
import threading
from collections import deque
from typing import Optional

import tkinter as tk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt

# Configuration de la base de datos SQLite y puerto serial
DB_PATH = "basededatos_temp_graph.db"
PORT = "/dev/ttyUSB0"
BAUD = 115200
TIMEOUT = 2

# Sentencia SQL para crear la tabla de lecturas
TABLE_SQL = """
CREATE TABLE IF NOT EXISTS sensores(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_sensor TEXT NOT NULL,
    valor_sensor REAL NOT NULL,
    ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""
# Almacenamiento de datos para la gráfica con un tamaño máximo de cola  
DATA = deque(maxlen=200)
DATA_LOCK = threading.Lock()

# Funciones de base de datos
def ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(TABLE_SQL)
    conn.commit()

# Función para insertar una lectura en la base de datos
def insert_sensor_reading(conn: sqlite3.Connection, nombre: str, valor: float, ts: Optional[str]) -> None:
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
    try:
        import serial
    except ImportError:
        print("Missing pyserial package. Install it with: pip install pyserial", file=sys.stderr)
        sys.exit(5)

    try:
        ser = serial.Serial(port, baudrate=baud, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        print(f"Serial port error {port}: {exc}", file=sys.stderr)
        sys.exit(4)

    try:
        while True:
            try:
                line = ser.readline()
            except Exception as exc:  # noqa: BLE001
                print(f"Serial read error: {exc}", file=sys.stderr)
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
def handle_json_line(line: str, conn: sqlite3.Connection) -> Optional[float]:
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON received: {exc}", file=sys.stderr)
        return None

    if not isinstance(obj, dict):
        print("JSON payload is not an object, skipping.", file=sys.stderr)
        return None

    print(f"Raw line: {line}")

    ts = obj.get("ts")
    temp_value = obj.get("temp")

    if temp_value is None:
        print("temp: null")
        sys.stdout.flush()
        return None

    try:
        numeric_value = float(temp_value)
    except (TypeError, ValueError):
        print(f"temp: {temp_value}")
        sys.stdout.flush()
        return None
    # Almacenar en la base de datos e imprimir por consola
    insert_sensor_reading(conn, "temp", numeric_value, ts)
    print(f"temp: {numeric_value:.4f} C")
    if ts is not None:
        print(f"ts: {ts}")
    sys.stdout.flush()
    return numeric_value

# Hilo para leer datos serial y almacenarlos
def serial_worker() -> None:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    ensure_table(conn)
    try:
        for line in iter_serial_lines(PORT, BAUD, TIMEOUT):
            if not line:
                continue
            value = handle_json_line(line, conn)
            if value is None:
                continue
            with DATA_LOCK:
                DATA.append(value)
    except KeyboardInterrupt:
        print("Serial worker interrupted", file=sys.stderr)
    finally:
        conn.close()

# Iniciar el hilo serial
def start_serial_thread() -> None:
    thread = threading.Thread(target=serial_worker, daemon=True)
    thread.start()

# Función para lanzar la interfaz gráfica Tkinter
def launch_gui() -> None:
    root = tk.Tk()
    root.title("Temperatura en tiempo real")

    fig, ax = plt.subplots(figsize=(6, 3))
    line, = ax.plot([], [], "-o", lw=1)
    ax.set_xlabel("Muestra")
    ax.set_ylabel("Temp (C)")
    ax.grid(True)
    # Configuración del canvas para la interfaz gráfica Tkinter
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # Función para actualizar la gráfica
    def update_plot() -> None:
        with DATA_LOCK:
            values = list(DATA)
        if values:
            line.set_data(range(len(values)), values)
            ax.relim()
            ax.autoscale_view()
        canvas.draw_idle()
        root.after(500, update_plot)

    update_plot()
    root.mainloop()

# Función principal
def main() -> None:
    # Iniciar el hilo serial y lanzar la GUI    
    start_serial_thread()
    launch_gui()


if __name__ == "__main__":
    main()

