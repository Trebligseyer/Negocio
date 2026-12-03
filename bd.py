"""
Módulo de base de datos SQLite para negocio.py.

Estructura:
- productos: catálogo (nombre único, precios, stock, activo)
- movimientos: historial (compras y ventas con pagos en JSON)

Los pagos anidados (pagos, pagos_fiado) se guardan como JSON en columnas TEXT.
Esto permite mantener la misma lógica de dicts que ya tenías en negocio.py.
"""

import sqlite3
import json
import os

# Configuracion Ruta para Android.

try:
    from android.storage import app_storage_path
    DB_FILE = os.path.join(app_storage_path(), "negocio.db")
except ImportError:
    #EN PC.
    DB_FILE = "negocio.db"


def _conectar():
    """Abre conexión SQLite con row_factory para acceso por nombre de columna."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar():
    """Crea las tablas si no existen. Idempotente (se puede llamar siempre)."""
    conn = _conectar()
    try:
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL,
                precio_compra REAL NOT NULL,
                precio_venta REAL NOT NULL,
                stock INTEGER NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tipo TEXT NOT NULL,
                producto TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                precio_unitario REAL NOT NULL,
                total_bs REAL NOT NULL,
                tasa REAL,
                fecha TEXT NOT NULL,
                cliente TEXT,
                estado TEXT,
                pagado_bs REAL NOT NULL DEFAULT 0,
                ajuste_bs REAL NOT NULL DEFAULT 0,
                anulado INTEGER NOT NULL DEFAULT 0,
                fecha_anulacion TEXT,
                pagos TEXT NOT NULL DEFAULT '[]',
                pagos_fiado TEXT NOT NULL DEFAULT '[]'
            )
        """)
        conn.commit()
    finally:
        conn.close()


def cargar_productos():
    """Devuelve la lista de productos como dicts (misma forma que antes)."""
    conn = _conectar()
    try:
        c = conn.cursor()
        c.execute(
            "SELECT nombre, precio_compra, precio_venta, stock, activo FROM productos ORDER BY id"
        )
        rows = c.fetchall()
    finally:
        conn.close()

    return [
        {
            "nombre": r["nombre"],
            "precio_compra": r["precio_compra"],
            "precio_venta": r["precio_venta"],
            "stock": r["stock"],
            "activo": bool(r["activo"]),
        }
        for r in rows
    ]


def cargar_movimientos():
    """Devuelve la lista de movimientos como dicts (misma forma que antes)."""
    conn = _conectar()
    try:
        c = conn.cursor()
        c.execute("""
            SELECT id, tipo, producto, cantidad, precio_unitario, total_bs, tasa,
                   fecha, cliente, estado, pagado_bs, ajuste_bs, anulado,
                   fecha_anulacion, pagos, pagos_fiado
            FROM movimientos ORDER BY id
        """)
        rows = c.fetchall()
    finally:
        conn.close()

    result = []
    for r in rows:
        m = {
            "id": r["id"],
            "tipo": r["tipo"],
            "producto": r["producto"],
            "cantidad": r["cantidad"],
            "precio_unitario": r["precio_unitario"],
            "total_bs": r["total_bs"],
            "fecha": r["fecha"],
            "pagado_bs": r["pagado_bs"],
            "ajuste_bs": r["ajuste_bs"],
            "anulado": bool(r["anulado"]),
            "pagos": json.loads(r["pagos"]) if r["pagos"] else [],
            "pagos_fiado": json.loads(r["pagos_fiado"]) if r["pagos_fiado"] else [],
        }
        if r["tasa"] is not None:
            m["tasa"] = r["tasa"]
        if r["cliente"] is not None:
            m["cliente"] = r["cliente"]
        if r["estado"] is not None:
            m["estado"] = r["estado"]
        if r["fecha_anulacion"] is not None:
            m["fecha_anulacion"] = r["fecha_anulacion"]
        result.append(m)
    return result


def guardar_todo(productos, movimientos):
    """
    Reescribe productos y movimientos en una sola transacción.
    Preserva los IDs de movimientos (críticos para anular).
    Si algo falla, se hace rollback y la DB queda como estaba.
    """
    conn = _conectar()
    try:
        c = conn.cursor()

        # --- Productos: borrar y reinsertar ---
        c.execute("DELETE FROM productos")
        for p in productos:
            c.execute(
                """
                INSERT INTO productos (nombre, precio_compra, precio_venta, stock, activo)
                VALUES (?, ?, ?, ?, ?)
            """,
                (
                    p["nombre"],
                    p["precio_compra"],
                    p["precio_venta"],
                    p["stock"],
                    1 if p.get("activo", True) else 0,
                ),
            )

        # --- Movimientos: borrar y reinsertar con IDs explícitos ---
        c.execute("DELETE FROM movimientos")
        for m in movimientos:
            c.execute(
                """
                INSERT INTO movimientos
                (id, tipo, producto, cantidad, precio_unitario, total_bs, tasa,
                 fecha, cliente, estado, pagado_bs, ajuste_bs, anulado,
                 fecha_anulacion, pagos, pagos_fiado)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    m.get("id"),
                    m["tipo"],
                    m["producto"],
                    m["cantidad"],
                    m["precio_unitario"],
                    m["total_bs"],
                    m.get("tasa"),
                    m["fecha"],
                    m.get("cliente"),
                    m.get("estado"),
                    m.get("pagado_bs", 0.0),
                    m.get("ajuste_bs", 0.0),
                    1 if m.get("anulado", False) else 0,
                    m.get("fecha_anulacion"),
                    json.dumps(m.get("pagos", []), ensure_ascii=False),
                    json.dumps(m.get("pagos_fiado", []), ensure_ascii=False),
                ),
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def migrar_desde_json(datos_file):
    """
    Si la DB está vacía y existe datos.json, migra los datos automáticamente.
    Solo migra una vez: si la DB ya tiene datos, no hace nada.
    """
    # ¿La DB ya tiene datos?
    conn = _conectar()
    try:
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM productos")
        n_prod = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM movimientos")
        n_mov = c.fetchone()[0]
    finally:
        conn.close()

    if n_prod > 0 or n_mov > 0:
        return False  # ya hay datos, no migrar

    if not os.path.exists(datos_file):
        return False  # no hay JSON que migrar

    try:
        with open(datos_file, "r") as f:
            datos = json.load(f)
        productos = datos.get("productos", [])
        movimientos = datos.get("movimientos", [])
        if not productos and not movimientos:
            return False
        guardar_todo(productos, movimientos)
        print(
            f"✅ Migrados {len(productos)} productos y {len(movimientos)} movimientos desde datos.json"
        )
        return True
    except Exception as e:
        print(f"⚠️  Error migrando datos.json: {e}")
        return False
