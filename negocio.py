import json
import os
import math
from datetime import datetime
from bcv import BCV
import bd

# Configuracion Ruta de Android.

try:
    from android.storage import app_storage_path
    _storage = app_storage_path()
    CONFIG_FILE = os.path.join(_storage, "config.json")
    DATOS_FILE = os.path.join(_storage, "datos.json")
except ImportError:
    #EN PC.
    CONFIG_FILE = "config.json"
    DATOS_FILE = "datos.json"

config = {"tasa_cambio": 40.0, "tolerancia_redondeo": 10.0, "tasa_origen": "bcv"}

productos = []
movimientos = []
next_mov_id = 1

# ------------------- CONFIGURACION -------------------

def cargar_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            config.update(json.load(f))
    actualizar_tasa_bcv(silencioso=True)

def cargar_datos():
    global next_mov_id
    bd.inicializar()
    bd.migrar_desde_json(DATOS_FILE)
    productos.clear()
    productos.extend(bd.cargar_productos())
    movimientos.clear()
    movimientos.extend(bd.cargar_movimientos())
    ids = [m.get("id", 0) for m in movimientos if isinstance(m.get("id"), int)]
    next_mov_id = max(ids, default=0) + 1

def guardar_datos():
    bd.guardar_todo(productos, movimientos)
    datos = {"productos": productos, "movimientos": movimientos}
    with open(DATOS_FILE, "w") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)

def marcar_cambio():
    try:
        guardar_datos()
    except Exception as e:
        print(f"⚠️  No se pudo guardar los datos: {e}")

def guardar_config():
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)

def actualizar_tasa_bcv(silencioso=False):
    if config.get("tasa_origen") == "manual":
        if not silencioso:
            print(f"⚠️  Tasa manual activa: Bs. {config['tasa_cambio']:.2f}/USD")
        return False
    try:
        client = BCV()
        rates = client.latest()
        nueva_tasa = float(rates["USD"])
        if nueva_tasa <= 0:
            raise ValueError("tasa inválida")
        config["tasa_cambio"] = nueva_tasa
        config["tasa_origen"] = "bcv"
        guardar_config()
        if not silencioso:
            print(f"✅ Tasa BCV actualizada: Bs. {nueva_tasa:.2f}/USD")
        return True
    except Exception as e:
        if not silencioso:
            print(f"⚠️  No se pudo actualizar la tasa: {e}")
        return False

def forzar_tasa_manual():
    origen = config.get("tasa_origen", "bcv")
    print(f"\nTasa actual: Bs. {config['tasa_cambio']:.2f}/USD  (origen: {origen})")
    nueva = pedir_float("Nueva tasa manual (Bs./USD): ")
    if nueva is None or nueva <= 0:
        print("❌ Tasa inválida.")
        return
    config["tasa_cambio"] = nueva
    config["tasa_origen"] = "manual"
    guardar_config()
    print(f"✅ Tasa manual establecida: Bs. {nueva:.2f}/USD")

def quitar_tasa_manual():
    if config.get("tasa_origen") != "manual":
        print("ℹ️  No hay tasa manual activa.")
        return
    config["tasa_origen"] = "bcv"
    guardar_config()
    print("✅ Tasa manual desactivada. Intentando actualizar desde BCV...")
    actualizar_tasa_bcv(silencioso=False)

def cambiar_tolerancia():
    print(f"\nTolerancia de redondeo actual: Bs. {config['tolerancia_redondeo']:.2f}")
    nueva = pedir_float("Nueva tolerancia (0 = desactivar redondeo): ")
    if nueva is None or nueva < 0:
        print("❌ Tolerancia inválida.")
        return
    config["tolerancia_redondeo"] = nueva
    guardar_config()
    print(f"✅ Tolerancia actualizada a Bs. {nueva:.2f}")

def cambiar_tasa_texto(nueva_tasa):
    try:
        tasa = float(nueva_tasa)
    except (ValueError, TypeError):
        return "❌ Tasa inválida. Ingresá un número."
    if tasa <= 0:
        return "❌ La tasa debe ser mayor a 0."
    config["tasa_cambio"] = tasa
    config["tasa_origen"] = "manual"
    guardar_config()
    return f"✅ Tasa actualizada: Bs. {tasa:.2f}/USD (manual).\nLa actualización automática desde BCV queda pausada."

def volver_a_bcv_texto():
    if config.get("tasa_origen") != "manual":
        return "ℹ️ La tasa ya está en modo automático (BCV)."
    config["tasa_origen"] = "bcv"
    guardar_config()
    exito = actualizar_tasa_bcv(silencioso=True)
    if exito:
        return f"✅ Tasa manual desactivada.\nActualizada desde BCV: Bs. {config['tasa_cambio']:.2f}/USD"
    return f"✅ Tasa manual desactivada.\n⚠️ No se pudo conectar con BCV. Se mantiene la última: Bs. {config['tasa_cambio']:.2f}/USD"

def cambiar_tolerancia_texto(nueva_tolerancia):
    try:
        tol = float(nueva_tolerancia)
    except (ValueError, TypeError):
        return "❌ Tolerancia inválida. Ingresá un número."
    if tol < 0:
        return "❌ La tolerancia no puede ser negativa."
    config["tolerancia_redondeo"] = tol
    guardar_config()
    if tol == 0:
        return "✅ Redondeo desactivado (tolerancia = Bs. 0.00)."
    return f"✅ Tolerancia actualizada: Bs. {tol:.2f}"

# ------------------- HELPERS -------------------

def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def nuevo_mov_id():
    global next_mov_id
    mid = next_mov_id
    next_mov_id += 1
    return mid

def pedir_entero(mensaje):
    try:
        return int(input(mensaje))
    except ValueError:
        return None

def pedir_float(mensaje):
    try:
        valor = float(input(mensaje))
        return valor if math.isfinite(valor) else None
    except (ValueError, OverflowError):
        return None

def buscar_producto(nombre):
    nombre = (nombre or "").strip().lower()
    for p in productos:
        if p["nombre"].lower() == nombre:
            return p
    return None

def buscar_productos_parcial(texto):
    texto = (texto or "").strip().lower()
    if not texto:
        return []
    return [p for p in productos if p.get("activo", True) and texto in p["nombre"].lower()]

def elegir_producto(mensaje="Producto: "):
    texto = input(mensaje).strip()
    if not texto:
        print("❌ No escribiste nada.")
        return None
    coincidencias = buscar_productos_parcial(texto)
    if not coincidencias:
        print(f"❌ No hay productos que coincidan con '{texto}'.")
        return None
    if len(coincidencias) == 1:
        p = coincidencias[0]
        print(f"👉 {p['nombre']}  (stock: {p['stock']})")
        return p
    print(f"\n🔍 {len(coincidencias)} coincidencias con '{texto}':")
    for i, p in enumerate(coincidencias, start=1):
        print(f"  {i}. {p['nombre']}  (stock: {p['stock']})")
    eleccion = pedir_entero("Número (0 = cancelar): ")
    if eleccion is None or eleccion < 0 or eleccion > len(coincidencias):
        print("❌ Opción inválida.")
        return None
    if eleccion == 0:
        return None
    return coincidencias[eleccion - 1]

# ------------------- MENÚ -------------------

def mostrar_menu():
    origen = "manual" if config.get("tasa_origen") == "manual" else "BCV"
    print(f"\n=== 🥤 Heladería & Refrescos  (Bs. {config['tasa_cambio']:.2f}/USD · {origen}) ===")
    print("1. Ver productos\n2. Agregar producto\n3. Registrar compra\n4. Registrar venta")
    print("5. Ver fiados\n6. Saldar fiado\n7. Ver stock\n8. Reportes\n9. Actualizar tasa BCV")
    print("10. Cambiar tolerancia de redondeo\n11. Editar producto\n12. Desactivar/reactivar producto")
    print("13. Historial de movimientos\n14. Anular movimiento\n15. Cierre del día\n0. Salir")

# ------------------- PRODUCTOS -------------------

def agregar_producto_datos(nombre, precio_compra, precio_venta, stock_inicial):
    nombre = (nombre or "").strip()
    if not nombre: return False, "El nombre no puede estar vacío."
    if buscar_producto(nombre): return False, f"Ya existe un producto con ese nombre."
    if precio_compra is None or precio_compra <= 0: return False, "Precio de compra inválido."
    if precio_venta is None or precio_venta <= 0: return False, "Precio de venta inválido."
    if stock_inicial is None or stock_inicial < 0: return False, "Stock inválido."
    
    productos.append({"nombre": nombre, "precio_compra": precio_compra, "precio_venta": precio_venta, "stock": stock_inicial, "activo": True})
    marcar_cambio()
    msg = f"Producto '{nombre}' agregado con stock {stock_inicial}."
    if precio_venta <= precio_compra:
        msg += " (aviso: vendes al mismo precio o más barato)"
    return True, msg

def editar_producto_datos(nombre_original, nuevo_nombre, nuevo_pc, nuevo_pv, nuevo_stock):
    producto = buscar_producto(nombre_original)
    if not producto: return False, "Producto no encontrado."
    nuevo_nombre = (nuevo_nombre or "").strip()
    if not nuevo_nombre: return False, "El nombre no puede estar vacío."
    if nuevo_nombre != nombre_original and buscar_producto(nuevo_nombre):
        return False, f"Ya existe un producto con el nombre '{nuevo_nombre}'."
    try:
        nuevo_pc = float(nuevo_pc); nuevo_pv = float(nuevo_pv); nuevo_stock = int(nuevo_stock)
        if nuevo_pc <= 0 or nuevo_pv <= 0 or nuevo_stock < 0: raise ValueError
    except:
        return False, "Valores numéricos inválidos."

    cambios = []
    if nuevo_nombre != nombre_original: producto["nombre"] = nuevo_nombre; cambios.append("nombre")
    if nuevo_pc != producto["precio_compra"]: producto["precio_compra"] = nuevo_pc; cambios.append("precio_compra")
    if nuevo_pv != producto["precio_venta"]: producto["precio_venta"] = nuevo_pv; cambios.append("precio_venta")
    if nuevo_stock != producto["stock"]: producto["stock"] = nuevo_stock; cambios.append("stock")
    
    if not cambios: return True, "Sin cambios."
    marcar_cambio()
    return True, f"✅ Actualizado: {', '.join(cambios)}"

def ver_productos_texto():
    if not productos: return "📭 No hay productos en el catálogo."
    tasa = config["tasa_cambio"]
    lineas = ["--- Catálogo de productos ---", f"{'Producto':<26} {'Compra Bs.':>12} {'Venta Bs.':>12} {'Venta $':>10} {'Stock':>8}", "-" * 72]
    for p in productos:
        activo = p.get("activo", True)
        nombre = p["nombre"] if activo else f"{p['nombre']} [INACTIVO]"
        lineas.append(f"{nombre:<26} {p['precio_compra']:>12.2f} {p['precio_venta']:>12.2f} {p['precio_venta']/tasa:>10.2f} {p['stock']:>8}")
    return "\n".join(lineas)

def ver_stock_texto():
    activos = [p for p in productos if p.get("activo", True)]
    if not activos: return "📭 No hay productos activos registrados."
    lineas = ["--- Stock actual ---"]
    for p in activos:
        alerta = "  ⚠️ ¡bajo!" if p["stock"] <= 5 else ""
        lineas.append(f"  {p['nombre']}: {p['stock']} unidades{alerta}")
    return "\n".join(lineas)

# ------------------- COMPRAS -------------------

def registrar_compra_texto(nombre, cantidad, costo_unitario=""):
    nombre = (nombre or "").strip()
    producto = buscar_producto(nombre)
    if not producto: return f"❌ No existe el producto '{nombre}'."
    if not producto.get("activo", True): return f"❌ '{nombre}' está desactivado."
    try:
        cantidad = int(cantidad)
        if cantidad <= 0: raise ValueError
    except: return "❌ Cantidad inválida."
    
    costo = None
    if str(costo_unitario).strip():
        try:
            costo = float(costo_unitario)
            if costo <= 0: raise ValueError
        except: return "❌ Costo inválido."
            
    precio_unit = costo if costo is not None else producto["precio_compra"]
    total_bs = precio_unit * cantidad
    producto["stock"] += cantidad
    if costo is not None: producto["precio_compra"] = costo
    
    movimientos.append({
        "id": nuevo_mov_id(), "tipo": "compra", "producto": producto["nombre"], "cantidad": cantidad,
        "precio_unitario": precio_unit, "total_bs": total_bs, "tasa": config["tasa_cambio"],
        "fecha": ahora(), "pagado_bs": total_bs,
    })
    marcar_cambio()
    msg = f"✅ Compra registrada\n{cantidad} × {producto['nombre']} = Bs. {total_bs:.2f}\nStock actual: {producto['stock']} u."
    if costo is not None: msg += f"\nPrecio de compra actualizado: Bs. {costo:.2f}"
    return msg

# ------------------- VENTAS -------------------

def registrar_venta_texto(nombre_producto, cantidad, metodo, monto_recibido="", cliente=""):
    producto = buscar_producto(nombre_producto)
    if not producto: return "❌ Producto no encontrado."
    try:
        cantidad = int(cantidad)
        if cantidad <= 0: raise ValueError
    except: return "❌ Cantidad inválida."
    if cantidad > producto["stock"]: return f"❌ Stock insuficiente (disponible: {producto['stock']})."

    tasa = config["tasa_cambio"]
    precio_bs = producto["precio_venta"]
    total_bs = cantidad * precio_bs
    tolerancia = config["tolerancia_redondeo"]
    
    pagos = []
    estado = "pagada"

    if metodo == "Fiado":
        if not cliente.strip(): return "❌ Debes ingresar el nombre del cliente."
        estado = "fiada"
    elif metodo in ["Efectivo Bs", "Pago Móvil"]:
        metodo_key = "efectivo_bs" if metodo == "Efectivo Bs" else "pago_movil"
        if monto_recibido.strip():
            try:
                monto = float(monto_recibido)
                if monto < total_bs - 0.01: return f"❌ Monto insuficiente. Faltan Bs. {total_bs - monto:.2f}"
                if monto > total_bs + tolerancia: return f"❌ Excede la tolerancia (máx Bs. {total_bs + tolerancia:.2f})."
                ajuste = total_bs - monto
                pagos = [{"metodo": metodo_key, "monto": monto, "moneda": "Bs", "monto_bs": total_bs, "ajuste_bs": ajuste}]
            except: return "❌ Monto recibido inválido."
        else:
            pagos = [{"metodo": metodo_key, "monto": total_bs, "moneda": "Bs", "monto_bs": total_bs, "ajuste_bs": 0.0}]
    elif metodo == "Efectivo USD":
        monto_usd = total_bs / tasa
        pagos = [{"metodo": "efectivo_usd", "monto": monto_usd, "moneda": "USD", "monto_bs": total_bs, "ajuste_bs": 0.0}]
    else:
        return "❌ Método de pago inválido."

    ajuste_total = sum(p.get("ajuste_bs", 0.0) for p in pagos)
    producto["stock"] -= cantidad
    movimientos.append({
        "id": nuevo_mov_id(), "tipo": "venta", "producto": producto["nombre"], "cantidad": cantidad,
        "precio_unitario": precio_bs, "total_bs": total_bs, "tasa": tasa, "fecha": ahora(),
        "cliente": cliente if estado == "fiada" else None, "estado": estado, "pagos": pagos,
        "pagado_bs": (total_bs - ajuste_total) if estado == "pagada" else 0.0,
        "ajuste_bs": ajuste_total, "pagos_fiado": [],
    })
    marcar_cambio()
    
    if estado == "fiada":
        return f"✅ Fiado a {cliente}: Bs. {total_bs:.2f}"
    else:
        msg = f"✅ Venta: {cantidad} × {producto['nombre']} = Bs. {total_bs:.2f}\n"
        if ajuste_total != 0: msg += f"🔄 Redondeo aplicado: Bs. {ajuste_total:.2f}\n"
        msg += f"Stock actual: {producto['stock']} u."
        return msg

# ------------------- FIADOS -------------------

def ver_fiados_texto():
    fiados = [m for m in movimientos if m["tipo"] == "venta" and m.get("estado") == "fiada" and not m.get("anulado")]
    if not fiados: return "📭 No hay fiados pendientes."
    tasa = config["tasa_cambio"]
    por_cliente = {}
    for m in fiados: por_cliente.setdefault(m["cliente"], []).append(m)
    lineas = ["--- Fiados pendientes ---"]
    for cliente, ventas in por_cliente.items():
        total_pendiente = sum(v["total_bs"] - v.get("pagado_bs", 0.0) for v in ventas)
        lineas.append(f"\n👤 {cliente}  —  debe Bs. {total_pendiente:.2f}  (≈ ${total_pendiente/tasa:.2f})")
        for v in ventas:
            pagado = v.get("pagado_bs", 0.0)
            pendiente = v["total_bs"] - pagado
            unidades_pend = pendiente / v["precio_unitario"]
            pagado_txt = f"  [pagado: Bs. {pagado:.2f}]" if pagado > 0 else ""
            lineas.append(f"   • {v['fecha']}  {v['cantidad']} × {v['producto']}  pendiente: Bs. {pendiente:.2f} (≈ {unidades_pend:.1f} u.){pagado_txt}")
    return "\n".join(lineas)

def saldar_fiado_texto(mov_id, monto_pago_bs, metodo):
    mov = next((m for m in movimientos if m.get("id") == mov_id), None)
    if not mov: return "❌ Fiado no encontrado."
    if mov.get("estado") != "fiada": return "❌ Ese fiado ya está pagado."
    
    pendiente = mov["total_bs"] - mov.get("pagado_bs", 0.0)
    try:
        monto_pago_bs = float(monto_pago_bs)
        if monto_pago_bs <= 0: raise ValueError
    except: return "❌ Monto inválido."
    
    tolerancia = config["tolerancia_redondeo"]
    nuevo_pendiente = pendiente - monto_pago_bs
    
    if nuevo_pendiente < -tolerancia:
        return f"❌ Pagarías Bs. {-nuevo_pendiente:.2f} de más (tolerancia Bs. {tolerancia:.2f})."
        
    cierra = abs(nuevo_pendiente) <= tolerancia + 0.001
    ajuste = pendiente - monto_pago_bs if cierra else 0.0
    
    mov["pagado_bs"] = mov.get("pagado_bs", 0.0) + monto_pago_bs
    metodo_key = "efectivo_bs" if metodo == "Efectivo Bs" else "pago_movil"
    
    pago = {"fecha": ahora(), "monto": monto_pago_bs, "moneda": "Bs", "metodo": metodo_key, "monto_bs": monto_pago_bs}
    if cierra:
        pago["ajuste_bs"] = ajuste
        mov["estado"] = "pagada"
        mov["ajuste_bs"] = ajuste
        
    if "pagos_fiado" not in mov: mov["pagos_fiado"] = []
    mov["pagos_fiado"].append(pago)
    marcar_cambio()
    
    if cierra:
        msg = "✅ Fiado saldado exitosamente."
        if ajuste > 0: msg += f"\nRedondeo a favor del cliente: Bs. {ajuste:.2f}"
        elif ajuste < 0: msg += f"\nGanancia por redondeo: Bs. {-ajuste:.2f}"
        return msg
    else:
        return f"✅ Pago parcial: Bs. {monto_pago_bs:.2f}.\nPendiente: Bs. {nuevo_pendiente:.2f}"

# ------------------- ANULACION Y GESTION --------------------

def anular_movimiento_texto(mov_id):
    mov = next((m for m in movimientos if m.get("id") == mov_id), None)
    if not mov:
        return f"❌ No existe el movimiento con ID {mov_id}."
    if mov.get("anulado"):
        return "❌ Ese movimiento ya está anulado."
    if mov["tipo"] == "venta" and mov.get("cliente") and mov.get("estado") == "pagada":
        return "❌ No se puede anular una venta fiada que ya fue pagada."
        
    producto = buscar_producto(mov.get("producto", ""))
    if producto:
        if mov["tipo"] == "venta":
            producto["stock"] += mov["cantidad"]
        else:
            producto["stock"] -= mov["cantidad"]
            
    mov["anulado"] = True
    mov["fecha_anulacion"] = ahora()
    marcar_cambio()
    
    tipo_str = "COMPRA" if mov["tipo"] == "compra" else "VENTA"
    return f"✅ Movimiento #{mov_id} ({tipo_str}) anulado.\nEl stock de '{mov.get('producto')}' fue ajustado."

def cambiar_estado_producto_texto(nombre, activar):
    producto = buscar_producto(nombre)
    if not producto:
        return "❌ Producto no encontrado."
    if producto.get("activo", True) == activar:
        return f"ℹ️ El producto ya estaba {'activo' if activar else 'desactivado'}."
        
    producto["activo"] = activar
    marcar_cambio()
    return f"✅ Producto '{nombre}' {'reactivado' if activar else 'desactivado'}."


# ------------------- HISTORIAL Y REPORTES -------------------

def historial_texto(filtro="todos"):
    if not movimientos: return "📭 No hay movimientos registrados."
    if filtro == "compras": movs = [m for m in movimientos if m["tipo"] == "compra"]
    elif filtro == "ventas": movs = [m for m in movimientos if m["tipo"] == "venta"]
    elif filtro == "fiados": movs = [m for m in movimientos if m["tipo"] == "venta" and m.get("estado") == "fiada" and not m.get("anulado")]
    else: movs = list(movimientos)
    if not movs: return "📭 No hay movimientos en esa categoría."
    movs = sorted(movs, key=lambda m: m["fecha"], reverse=True)
    
    lineas = [f"{'ID':>3}  {'Fecha':<17} {'Tipo':<7} {'Producto':<20} {'Cant':>5} {'Venta Bs.':>10} {'Cobrado Bs.':>11}  {'Detalle':<20}", "-" * 106]
    for m in movs:
        tipo_str = "COMPRA" if m["tipo"] == "compra" else "VENTA"
        if m.get("anulado"): detalle = "[ANULADO]"
        elif m["tipo"] == "venta":
            if m.get("estado") == "fiada": detalle = f"FIADA {m.get('cliente', '?')} ({m['total_bs'] - m.get('pagado_bs', 0):.2f})"
            else:
                ajuste = m.get("ajuste_bs", 0.0)
                if abs(ajuste) < 0.01: detalle = "pagada"
                elif ajuste < 0: detalle = f"pagada +{abs(ajuste):.2f} (redondeo)"
                else: detalle = f"pagada -{abs(ajuste):.2f} (redondeo)"
        else: detalle = ""
        total = m.get("total_bs", 0)
        pagado = m.get("pagado_bs", 0) if m["tipo"] == "venta" else total
        lineas.append(f"{m.get('id', '?'):>3}  {m.get('fecha', '?'):<17} {tipo_str:<7} {m.get('producto', '?'):<20} {m.get('cantidad', 0):>5} {total:>10.2f} {pagado:>11.2f}  {detalle:<20}")
    return "\n".join(lineas)

def mostrar_reportes_texto():
    activos = [m for m in movimientos if not m.get("anulado")]
    compras = [m for m in activos if m["tipo"] == "compra"]
    ventas = [m for m in activos if m["tipo"] == "venta"]
    ventas_pagadas = [m for m in ventas if m.get("estado") == "pagada"]
    fiados_pendientes = [m for m in ventas if m.get("estado") == "fiada"]
    total_compras = sum(m["total_bs"] for m in compras)
    total_ventas = sum(m.get("pagado_bs", m["total_bs"]) for m in ventas_pagadas)
    saldo_fiados = sum(m["total_bs"] - m.get("pagado_bs", 0) for m in fiados_pendientes)
    valor_stock = sum(p["stock"] * p["precio_compra"] for p in productos if p.get("activo", True))
    anulados = len(movimientos) - len(activos)
    ajuste_redondeo = sum(m.get("ajuste_bs", 0.0) for m in ventas_pagadas)
    
    lineas = [
        "--- Reportes ---",
        f"Productos activos: {sum(p.get('activo', True) for p in productos)}",
        f"Compras:           Bs. {total_compras:.2f}",
        f"Ventas cobradas:   Bs. {total_ventas:.2f}",
        f"Fiado pendiente:   Bs. {saldo_fiados:.2f}",
        f"Valor stock:       Bs. {valor_stock:.2f}",
        f"Ajuste de redondeo: Bs. {ajuste_redondeo:.2f}",
        f"Movimientos:       {len(activos)} activos, {anulados} anulados",
    ]
    return "\n".join(lineas)

def cierre_texto(fecha):
    del_dia = [m for m in movimientos if m.get("fecha", "").startswith(fecha)]
    activos_dia = [m for m in del_dia if not m.get("anulado")]
    compras = [m for m in activos_dia if m["tipo"] == "compra"]
    ventas = [m for m in activos_dia if m["tipo"] == "venta"]
    ventas_cobradas = [m for m in ventas if m.get("estado") == "pagada"]
    ventas_fiadas = [m for m in ventas if m.get("estado") == "fiada"]
    
    total_cobrado_ventas = sum(m.get("pagado_bs", m.get("total_bs", 0)) for m in ventas_cobradas)
    cobros_fiados_dia = 0.0
    for m in movimientos:
        for p in m.get("pagos_fiado", []):
            if p.get("fecha", "").startswith(fecha): cobros_fiados_dia += p.get("monto_bs", 0)
    total_compras = sum(m.get("total_bs", 0) for m in compras)
    total_cobrado = total_cobrado_ventas + cobros_fiados_dia
    
    caja_bs = 0.0; caja_usd = 0.0; caja_movil = 0.0
    for v in ventas_cobradas:
        for p in v.get("pagos", []):
            if p.get("metodo") == "efectivo_usd": caja_usd += p.get("monto", 0)
            elif p.get("metodo") == "pago_movil": caja_movil += p.get("monto_bs", 0)
            else: caja_bs += p.get("monto_bs", 0)
    for m in movimientos:
        for p in m.get("pagos_fiado", []):
            if p.get("fecha", "").startswith(fecha):
                if p.get("metodo") == "efectivo_usd": caja_usd += p.get("monto", 0)
                elif p.get("metodo") == "pago_movil": caja_movil += p.get("monto_bs", 0)
                else: caja_bs += p.get("monto_bs", 0)
                
    return (
        f"=== Cierre: {fecha} ===\n"
        f"📊 FLUJO\n  Compras: Bs. {total_compras:.2f}\n  Cobrado: Bs. {total_cobrado:.2f}\n  Neto: Bs. {total_cobrado - total_compras:.2f}\n\n"
        f"💵 CAJA\n  Efectivo Bs: Bs. {caja_bs:.2f}\n  Pago Móvil: Bs. {caja_movil:.2f}\n  USD: ${caja_usd:.2f}\n\n"
        f"📦 STOCK\n  Bajo (≤5): {sum(1 for p in productos if p.get('activo',True) and p['stock'] <= 5)} prod."
    )