from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.properties import StringProperty
from kivy.lang import Builder
from datetime import datetime
import negocio

class MenuScreen(Screen):
    tasa_info = StringProperty("")
    
    def on_enter(self): 
        self.actualizar_tasa()
        
    def actualizar_tasa(self):
        origen = "manual" if negocio.config.get("tasa_origen") == "manual" else "BCV"
        self.tasa_info = f"Bs. {negocio.config['tasa_cambio']:.2f}/USD · {origen}"

    # --- Botones del Grid Principal ---
    def ver_productos(self): self._mostrar_texto("Productos", negocio.ver_productos_texto())
    def ver_stock(self): self._mostrar_texto("Stock", negocio.ver_stock_texto())
    def ver_fiados(self): self._mostrar_texto("Fiados pendientes", negocio.ver_fiados_texto())
    def mostrar_reportes(self): self._mostrar_texto("Reportes", negocio.mostrar_reportes_texto())
    
    def historial(self): self.manager.current = "historial"
    def cierre_del_dia(self): self.manager.current = "cierre"
    def registrar_compra(self): self.manager.current = "registrar_compra"
    def registrar_venta(self): self.manager.current = "registrar_venta"
    def saldar_fiado(self): self.manager.current = "saldar_fiado"
    def configuracion(self): self.manager.current = "configuracion"
    def agregar_producto(self): self.manager.current = "agregar_producto"
    def editar_producto(self): self.manager.current = "editar_producto"
    
    def salir(self): App.get_running_app().stop()

    def _mostrar_texto(self, titulo, texto):
        pantalla = self.manager.get_screen("mostrar_texto")
        pantalla.set_contenido(titulo, texto, volver_a="menu")
        self.manager.current = "mostrar_texto"

class ConfiguracionScreen(Screen):
    def gestionar_producto(self): self.manager.current = "gestionar_producto"
    def anular_movimiento(self): self.manager.current = "anular_movimiento"
    def cambiar_tasa(self): self.manager.current = "cambiar_tasa"
    def cambiar_tolerancia(self): self.manager.current = "cambiar_tolerancia"
    def volver(self): self.manager.current = "menu"

class MostrarTextoScreen(Screen):
    titulo = StringProperty(""); texto = StringProperty(""); volver_a = StringProperty("menu")
    def set_contenido(self, titulo, texto, volver_a="menu"):
        self.titulo = titulo; self.texto = texto; self.volver_a = volver_a
    def volver(self): self.manager.current = self.volver_a

class HistorialScreen(Screen):
    texto_actual = StringProperty("")
    def on_enter(self): self.mostrar("todos")
    def mostrar(self, filtro): self.texto_actual = negocio.historial_texto(filtro)
    def volver(self): self.manager.current = "menu"

class CierreScreen(Screen):
    texto_actual = StringProperty("")
    def on_enter(self): self.generar_hoy()
    def generar_hoy(self):
        fecha = datetime.now().strftime("%Y-%m-%d")
        self.texto_actual = negocio.cierre_texto(fecha)
    def generar_fecha(self):
        entrada = self.ids.fecha_input.text.strip()
        if not entrada: return self.generar_hoy()
        try: datetime.strptime(entrada, "%Y-%m-%d")
        except ValueError:
            self.texto_actual = "❌ Fecha inválida. Formato: AAAA-MM-DD"
            return
        self.texto_actual = negocio.cierre_texto(entrada)
    def volver(self): self.manager.current = "menu"

class AgregarProductoScreen(Screen):
    def guardar(self):
        nombre = self.ids.nombre_input.text
        pc_txt, pv_txt, st_txt = self.ids.precio_compra_input.text.strip(), self.ids.precio_venta_input.text.strip(), self.ids.stock_input.text.strip()
        try: pc = float(pc_txt) if pc_txt else None
        except: pc = None
        try: pv = float(pv_txt) if pv_txt else None
        except: pv = None
        try: st = int(st_txt) if st_txt else None
        except: st = None
        ok, msg = negocio.agregar_producto_datos(nombre, pc, pv, st)
        self._popup("✅ Éxito" if ok else "❌ Error", msg)
        if ok:
            self.ids.nombre_input.text = ""; self.ids.precio_compra_input.text = ""
            self.ids.precio_venta_input.text = ""; self.ids.stock_input.text = ""
    def volver(self): self.manager.current = "menu"
    def _popup(self, titulo, mensaje):
        popup = Popup(title=titulo, content=Label(text=mensaje, halign="center", valign="middle"), size_hint=(0.8, 0.4))
        popup.content.bind(size=popup.content.setter("text_size"))
        popup.open()

class RegistrarCompraScreen(Screen):
    def on_enter(self):
        self._cargar_productos()
        self.ids.resultado.text = ""
    def _cargar_productos(self):
        activos = [p["nombre"] for p in negocio.productos if p.get("activo", True)]
        sp = self.ids.producto_spinner
        sp.values = activos
        if activos: sp.text = activos[0] if sp.text not in activos else sp.text
        else: sp.text = "(sin productos activos)"
    def registrar(self):
        mensaje = negocio.registrar_compra_texto(self.ids.producto_spinner.text, self.ids.cantidad_input.text, self.ids.costo_input.text)
        self.ids.resultado.text = mensaje
        if "registrada" in mensaje.lower() or mensaje.startswith("✅"):
            self.ids.cantidad_input.text = ""; self.ids.costo_input.text = ""; self._cargar_productos()
    def volver(self): self.manager.current = "menu"

class RegistrarVentaScreen(Screen):
    def on_enter(self):
        self._cargar_productos()
        self.ids.resultado.text = ""
        self.ids.cantidad_input.text = "1"
        self.ids.monto_input.text = ""
        self.ids.cliente_input.text = ""
        self._actualizar_total()

    def _cargar_productos(self):
        activos = [p["nombre"] for p in negocio.productos if p.get("activo", True)]
        sp = self.ids.producto_spinner
        sp.values = activos
        if activos: sp.text = activos[0] if sp.text not in activos else sp.text
        else: sp.text = "(sin productos)"

    def _actualizar_total(self, *args):
        prod = negocio.buscar_producto(self.ids.producto_spinner.text)
        if not prod:
            self.ids.total_label.text = "Total: Bs. 0.00"
            return
        try: cant = int(self.ids.cantidad_input.text or 0)
        except: cant = 0
        total = cant * prod["precio_venta"]
        self.ids.total_label.text = f"Total: Bs. {total:.2f} (≈ ${total/negocio.config['tasa_cambio']:.2f})"

    def registrar(self):
        mensaje = negocio.registrar_venta_texto(
            self.ids.producto_spinner.text, self.ids.cantidad_input.text,
            self.ids.metodo_spinner.text, self.ids.monto_input.text, self.ids.cliente_input.text
        )
        self.ids.resultado.text = mensaje
        if "exitosa" in mensaje.lower() or "fiada" in mensaje.lower() or mensaje.startswith("✅"):
            self.ids.cantidad_input.text = "1"
            self.ids.monto_input.text = ""
            self.ids.cliente_input.text = ""
            self._cargar_productos()
            self._actualizar_total()

    def volver(self): self.manager.current = "menu"

class SaldarFiadoScreen(Screen):
    def on_enter(self):
        self.ids.resultado.text = ""
        self.ids.monto_input.text = ""
        self._cargar_clientes()

    def _cargar_clientes(self):
        clientes = sorted(list({m["cliente"] for m in negocio.movimientos if m["tipo"]=="venta" and m.get("estado")=="fiada" and not m.get("anulado")}))
        sp = self.ids.cliente_spinner
        sp.values = clientes
        if clientes:
            sp.text = clientes[0]
            self._cargar_fiados()
        else:
            sp.text = "(sin fiados)"
            self.ids.fiado_spinner.values = []
            self.ids.fiado_spinner.text = ""

    def _cargar_fiados(self):
        cliente = self.ids.cliente_spinner.text
        fiados = [m for m in negocio.movimientos if m["tipo"]=="venta" and m.get("estado")=="fiada" and not m.get("anulado") and m.get("cliente") == cliente]
        opciones = [f"ID {m['id']} - {m['producto']} - Bs. {m['total_bs'] - m.get('pagado_bs', 0):.2f}" for m in fiados]
        sp = self.ids.fiado_spinner
        sp.values = opciones
        if opciones: sp.text = opciones[0]
        else: sp.text = ""

    def pagar_todo(self):
        texto = self.ids.fiado_spinner.text
        if not texto or texto == "": return
        mov_id = int(texto.split(" - ")[0].replace("ID ", ""))
        mov = next((m for m in negocio.movimientos if m["id"] == mov_id), None)
        if mov:
            pendiente = mov["total_bs"] - mov.get("pagado_bs", 0)
            self.ids.monto_input.text = str(round(pendiente, 2))

    def saldar(self):
        texto = self.ids.fiado_spinner.text
        if not texto or texto == "": return
        mov_id = int(texto.split(" - ")[0].replace("ID ", ""))
        mensaje = negocio.saldar_fiado_texto(mov_id, self.ids.monto_input.text, self.ids.metodo_spinner.text)
        self.ids.resultado.text = mensaje
        if mensaje.startswith("✅") or "parcial" in mensaje.lower():
            self.ids.monto_input.text = ""
            self._cargar_clientes()

    def volver(self): self.manager.current = "menu"

class EditarProductoScreen(Screen):
    def on_enter(self):
        self.ids.resultado.text = ""
        self._cargar_productos()

    def _cargar_productos(self):
        activos = [p["nombre"] for p in negocio.productos]
        sp = self.ids.producto_spinner
        sp.values = activos
        if activos:
            sp.text = activos[0] if sp.text not in activos else sp.text
            self._cargar_datos()
        else:
            sp.text = "(sin productos)"

    def _cargar_datos(self, *args):
        nombre = self.ids.producto_spinner.text
        prod = negocio.buscar_producto(nombre)
        if prod:
            self.ids.nombre_input.text = prod["nombre"]
            self.ids.pc_input.text = str(prod["precio_compra"])
            self.ids.pv_input.text = str(prod["precio_venta"])
            self.ids.stock_input.text = str(prod["stock"])

    def guardar(self):
        original = self.ids.producto_spinner.text
        ok, msg = negocio.editar_producto_datos(
            original, self.ids.nombre_input.text, self.ids.pc_input.text,
            self.ids.pv_input.text, self.ids.stock_input.text
        )
        self.ids.resultado.text = ("✅ " if ok else "❌ ") + msg
        if ok: self._cargar_productos()

    def volver(self): self.manager.current = "menu"

class CambiarTasaScreen(Screen):
    def on_enter(self): self._refrescar(); self.ids.resultado.text = ""
    def _refrescar(self):
        origen = "manual" if negocio.config.get("tasa_origen") == "manual" else "BCV"
        self.ids.actual.text = f"Tasa actual: Bs. {negocio.config['tasa_cambio']:.2f}/USD ({origen})"
    def guardar(self):
        self.ids.resultado.text = negocio.cambiar_tasa_texto(self.ids.tasa_input.text)
        self._refrescar()
    def volver_bcv(self):
        self.ids.resultado.text = negocio.volver_a_bcv_texto()
        self._refrescar()
    def volver(self): self.manager.current = "configuracion"

class CambiarToleranciaScreen(Screen):
    def on_enter(self): self._refrescar(); self.ids.resultado.text = ""
    def _refrescar(self): self.ids.actual.text = f"Tolerancia actual: Bs. {negocio.config['tolerancia_redondeo']:.2f}"
    def guardar(self):
        self.ids.resultado.text = negocio.cambiar_tolerancia_texto(self.ids.tolerancia_input.text)
        self._refrescar()
    def volver(self): self.manager.current = "configuracion"

class AnularMovimientoScreen(Screen):
    def on_enter(self):
        self.ids.resultado.text = ""
        self._cargar_movimientos()

    def _cargar_movimientos(self):
        activos = [m for m in negocio.movimientos if not m.get("anulado")]
        opciones = []
        for m in reversed(activos):
            tipo = "COMPRA" if m["tipo"] == "compra" else "VENTA"
            opciones.append(f"ID {m['id']} - {tipo} - {m['producto']} - Bs. {m['total_bs']:.2f}")
        sp = self.ids.movimiento_spinner
        sp.values = opciones
        if opciones: sp.text = opciones[0]
        else: sp.text = "(sin movimientos activos)"

    def anular(self):
        texto = self.ids.movimiento_spinner.text
        if not texto or texto.startswith("(sin"): return
        try: mov_id = int(texto.split(" - ")[0].replace("ID ", ""))
        except: return
        mensaje = negocio.anular_movimiento_texto(mov_id)
        self.ids.resultado.text = mensaje
        if "correctamente" in mensaje or mensaje.startswith("✅"): self._cargar_movimientos()

    def volver(self): self.manager.current = "configuracion"

class GestionarProductoScreen(Screen):
    def on_enter(self):
        self.ids.resultado.text = ""
        self._cargar_productos()

    def _cargar_productos(self):
        activos = [p["nombre"] for p in negocio.productos]
        sp = self.ids.producto_spinner
        sp.values = activos
        if activos: sp.text = activos[0] if sp.text not in activos else sp.text
        else: sp.text = "(sin productos)"

    def desactivar(self):
        texto = self.ids.producto_spinner.text
        if not texto or texto.startswith("(sin"): return
        self.ids.resultado.text = negocio.cambiar_estado_producto_texto(texto, False)

    def reactivar(self):
        texto = self.ids.producto_spinner.text
        if not texto or texto.startswith("(sin"): return
        self.ids.resultado.text = negocio.cambiar_estado_producto_texto(texto, True)

    def volver(self): self.manager.current = "configuracion"

class MyScreenManager(ScreenManager): pass

class NegocioApp(App):
    def build(self):
        Builder.load_file("negocio.kv")
        negocio.cargar_config()
        negocio.cargar_datos()
        return MyScreenManager()
    def on_stop(self):
        negocio.guardar_datos()

if __name__ == "__main__":
    NegocioApp().run()