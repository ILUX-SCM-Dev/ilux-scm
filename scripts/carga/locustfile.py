"""Prueba de carga del SCM (#68, #197). Imita lo que hace la app, no solo peticiones sueltas:

- Cada persona inicia sesión con su propio usuario, abre el canal de avisos y trabaja según su perfil.
- Cuando llega un aviso, vuelve a pedir lo mismo que pediría su pantalla, con la misma espera para agrupar varios
  seguidos (frontend/src/vivo/agrupar.js).
- En los minutos de RAFAGAS, los operativos «recuperan la señal» a la vez y mandan su cola completa.

SOLO contra un servidor local o el entorno de pruebas, con datos inventados. Cómo correrla: docs/operacion/carga.md
"""

import base64
import json
import os
import random
import struct
import time
import uuid
import zlib
from datetime import date, timedelta

import gevent
import websocket
from gevent.lock import BoundedSemaphore
from locust import HttpUser, between, events, task

RAFAGAS = [int(x) for x in os.environ.get("RAFAGAS", "").split(",") if x]  # segundos desde el inicio
COLA = int(os.environ.get("COLA", "5"))  # solicitudes que cada celular tenía guardadas
CLAVE_ADMIN = os.environ.get("CLAVE_ADMIN", "")
CLAVE = "Carga-" + uuid.uuid4().hex[:12]  # una por corrida; los usuarios «carga-…» solo existen en esa base
PERMITIDOS = ("http://localhost", "http://127.0.0.1", os.environ.get("ENTORNO_DE_PRUEBAS") or "http://localhost")

# Segundos entre una acción y otra de cada persona. 30-90: una jornada intensa. 4-12: presión, para buscar el límite
PAUSA = [float(x) for x in os.environ.get("PAUSA", "30-90").split("-")]
# Segundos que no se cuentan, mientras todos entran a la vez, y con el trabajo repartido desde el comienzo. 0: todo cuenta
CALENTAR = float(os.environ.get("CALENTAR", "0"))

inicio = 0.0
enviadas = {}  # id de la solicitud → cuándo se envió, para medir cuánto tarda en llegarle el aviso a la líder
_turno, _numero = BoundedSemaphore(1), {}


def firma():
    """Un PNG de 600 × 220 con un trazo, de unos 5 KB, como el que manda el celular."""
    filas = []
    fase = random.random() * 6
    for y in range(220):
        fila = bytearray(b"\xff" * 600)
        for x in range(40, 560):
            alto = 110 + 80 * ((x * 7 // 40 + int(fase)) % 9 - 4) / 5
            if abs(y - alto) < 3 or random.random() < 0.004:
                fila[x] = random.randrange(60)
        filas.append(b"\x00" + bytes(fila))

    def bloque(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    png = b"\x89PNG\r\n\x1a\n" + bloque(b"IHDR", struct.pack(">IIBBBBB", 600, 220, 8, 0, 0, 0, 0))
    png += bloque(b"IDAT", zlib.compress(b"".join(filas))) + bloque(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


FIRMAS = [firma() for _ in range(8)]


@events.test_start.add_listener
def al_empezar(environment, **_):
    global inicio
    if not (environment.host or "").startswith(PERMITIDOS):
        raise SystemExit("Solo contra localhost o el ENTORNO_DE_PRUEBAS. Nunca contra producción.")
    inicio = time.time()
    if CALENTAR:
        gevent.spawn_later(CALENTAR, descartar_el_arranque, environment.stats)


def descartar_el_arranque(stats):
    t = stats.total
    print(f"Arranque, no se cuenta: {t.num_requests} peticiones, {t.num_failures} fallas", flush=True)
    stats.reset_all()


class Persona(HttpUser):
    abstract = True
    wait_time = between(*PAUSA)
    perfil = prefijo = None
    refresca = []  # comienzo del tipo de aviso → lo que la pantalla vuelve a pedir

    # ------------------------------------------------------------ peticiones

    def _cabeceras(self, **extra):
        return {"X-CSRFToken": self.client.cookies.get("csrftoken", ""), **extra}

    def post(self, ruta, cuerpo, nombre, clave=None, tolera=()):
        """`tolera`: respuestas que en la vida real también pasan (otra persona llegó primero) y no son un error."""
        extra = {"Idempotency-Key": clave} if clave else {}
        kw = {"json": cuerpo, "headers": self._cabeceras(**extra), "name": nombre, "catch_response": True}
        with self.client.post("/api" + ruta, **kw) as r:
            if r.status_code in tolera or any(t in r.text for t in tolera if isinstance(t, str)):
                r.success()
                return None
            if r.status_code >= 400 or r.status_code == 0:
                r.failure(f"{r.status_code} {r.text[:120] if r.text else r.error}")
                return None
            return r.json() if r.content else {}

    def ver(self, ruta, nombre):
        with self.client.get("/api" + ruta, name=nombre, catch_response=True) as r:
            if r.status_code != 200:
                r.failure(f"{r.status_code} {r.text[:120] if r.text else r.error}")
                return None
            return r.json() if "json" in r.headers.get("content-type", "") else r.content

    # ------------------------------------------------------------ inicio

    def on_start(self):
        with _turno:
            _numero[self.prefijo] = n = _numero.get(self.prefijo, 0) + 1
            self.usuario = f"carga-{self.prefijo}{n}"
            temporal = self._crear_cuenta()
        # Cada persona está en su propio celular: sin esto, todas compartirían el límite de peticiones por IP
        ip = f"10.{n % 250}.{len(self.prefijo)}.{ord(self.prefijo[0]) % 250}"
        self.client.headers.update({"X-Forwarded-For": ip, "DO-Connecting-IP": ip, "Referer": self.host})
        self.client.get("/", name="Abrir la app")
        self.client.get("/api/auth/csrf/", name="Abrir la app")
        self.post("/auth/login/", {"username": self.usuario, "password": temporal}, "Iniciar sesión")
        self.post("/auth/cambiar-clave/", {"actual": temporal, "nueva": CLAVE}, "Cambiar la clave temporal")
        self.vistas, self.programadas, self.ultima = set(), set(), {}
        self.paquete = {}
        self.bajar_paquete("Paquete sin señal (completo)")
        self.ver("/notificaciones/", "Notificaciones")
        self.canal = gevent.spawn(self.escuchar)
        if CALENTAR:
            gevent.sleep(random.uniform(0, PAUSA[1]))

    def _crear_cuenta(self):
        """La administradora la crea (o le restablece la clave, si ya existía) y entrega la clave temporal."""
        a = Persona.admin = getattr(Persona, "admin", None) or self._sesion_admin()
        cab = {"X-CSRFToken": a.cookies["csrftoken"], "Referer": self.host}
        datos = {"username": self.usuario, "first_name": "Carga", "last_name": self.usuario, "perfil": self.perfil}
        r = a.post(self.host + "/api/usuarios/", json=datos, headers=cab)
        if r.status_code == 400:
            ya = next(u for u in a.get(self.host + "/api/usuarios/").json() if u["username"] == self.usuario)
            r = a.post(self.host + f"/api/usuarios/{ya['id']}/restablecer-clave/", json={}, headers=cab)
        return r.json()["clave_temporal"]

    def _sesion_admin(self):
        import requests

        a = requests.Session()
        a.get(self.host + "/api/auth/csrf/")
        cab = {"X-CSRFToken": a.cookies["csrftoken"], "Referer": self.host}
        r = a.post(self.host + "/api/auth/login/", json={"username": "admin", "password": CLAVE_ADMIN}, headers=cab)
        if r.status_code != 200:
            raise SystemExit(f"No se pudo entrar como admin ({r.status_code}). ¿Falta CLAVE_ADMIN?")
        return a

    def on_stop(self):
        self.canal.kill()

    # ------------------------------------------------------------ avisos en vivo

    def _anotar(self, nombre, ms, error=None):
        events.request.fire(
            request_type="WS", name=nombre, response_time=ms, response_length=0, exception=error, context={}
        )

    def escuchar(self):
        while True:
            t = time.time()
            try:
                galletas = "; ".join(f"{k}={v}" for k, v in self.client.cookies.items())
                ws = websocket.create_connection(
                    self.host.replace("http", "ws", 1) + "/ws/avisos/", cookie=galletas, origin=self.host, timeout=25
                )
                self._anotar("Abrir el canal", (time.time() - t) * 1000)
                while True:
                    try:
                        m = json.loads(ws.recv())
                    except websocket.WebSocketTimeoutException:
                        ws.send('{"tipo":"ping"}')  # cada 25 s, como la app
                        continue
                    if m["tipo"] != "pong":
                        gevent.spawn(self.llego, m)
            except (OSError, ValueError, websocket.WebSocketException) as e:
                self._anotar("Canal caído", 0, e)
                gevent.sleep(random.uniform(1, 4))

    def llego(self, m):
        if m["tipo"] == "solicitud.enviada" and m["id"] in enviadas and m["id"] not in self.vistas:
            self.vistas.add(m["id"])
            self._anotar("Aviso de solicitud nueva", (time.time() - enviadas[m["id"]]) * 1000)
        for pre, ruta, nombre in self.refresca:
            if m["tipo"].startswith(pre):
                gevent.spawn(self.recargar, ruta, nombre)
        if not m["tipo"].endswith(".cambio"):
            gevent.spawn(self.recargar, "/notificaciones/", "Notificaciones")

    def recargar(self, ruta, nombre):
        """Como `agrupar()`: la primera vez en el acto; las que lleguen antes de la espera, una sola al final."""
        if ruta in self.programadas:
            return
        self.programadas.add(ruta)
        cada = 5 if ruta == "/sincronizacion/paquete/" else 2
        gevent.sleep(max(0, self.ultima.get(ruta, 0) + cada - time.time()))
        self.programadas.discard(ruta)
        self.ultima[ruta] = time.time()
        if ruta == "/sincronizacion/paquete/":
            self.bajar_paquete(nombre)
        else:
            self.ver(ruta, nombre)

    def bajar_paquete(self, nombre):
        """El catálogo solo baja si cambió: se manda la huella del que ya se tiene (AUD-81)."""
        huella = self.paquete.get("catalogo_huella")
        datos = self.ver("/sincronizacion/paquete/" + (f"?catalogo={huella}" if huella else ""), nombre)
        if datos:
            if datos["catalogo"] is None:
                datos["catalogo"] = self.paquete["catalogo"]
            self.paquete = datos


class Operativo(Persona):
    weight, perfil, prefijo = 30, "OPERATIVO", "op"
    refresca = [("remision.cambio", "/sincronizacion/paquete/", "Paquete sin señal")]

    def on_start(self):
        super().on_start()
        self.hechas = 0
        self.espera = gevent.spawn(self.rafagas)

    def on_stop(self):
        self.espera.kill()
        super().on_stop()

    def solicitud(self):
        catalogo, proyectos = self.paquete["catalogo"], self.paquete["proyectos"]
        return {
            "id": str(uuid.uuid4()),
            "proyecto": random.choice(proyectos)["id"],
            "fecha_requerida": str(date.today() + timedelta(days=random.randint(1, 9))),
            "tipo_material": True,
            "actividades": ["Tender el cable del circuito", "Montar el tablero"],
            "observaciones": "Prueba de carga",
            "elementos": [
                {"material": m["id"], "cantidad": str(random.randint(1, 40))}
                for m in random.sample(catalogo, random.randint(3, 12))
            ],
        }

    def crear_y_enviar(self, donde=""):
        s = self.solicitud()
        clave = str(uuid.uuid4())
        r = self.post("/solicitudes/", s, donde + "Crear solicitud", clave)
        if not r:
            return
        if donde and random.random() < 0.2:  # la señal se cortó antes de la respuesta: el celular la repite
            otra = self.post("/solicitudes/", s, donde + "Repetir la misma", clave)
            if otra and otra["id"] != r["id"]:
                self._anotar("Solicitud duplicada", 0, AssertionError(r["id"]))
        enviadas[r["id"]] = time.time()
        self.post(f"/solicitudes/{r['id']}/enviar/", {"version": r["version"]}, donde + "Enviar solicitud", clave[::-1])

    def rafagas(self):
        for t in RAFAGAS:
            gevent.sleep(max(0, inicio + t - time.time()))
            for _ in range(COLA):
                self.crear_y_enviar("[ráfaga] ")
            self.recibir("[ráfaga] ")

    @task(3)
    def pedir(self):
        self.crear_y_enviar()

    @task(3)
    def mirar(self):
        r = self.ver("/solicitudes/?mias=1", "Mis solicitudes")
        if r and r["results"]:
            self.ver(f"/solicitudes/{random.choice(r['results'])['id']}/", "Ver una solicitud")

    @task(4)
    def recibir(self, donde=""):
        guardadas = self.paquete.get("remisiones", [])
        pendientes = [r for r in guardadas if not r["recepcion"] and r["id"] not in self.vistas]
        if not pendientes:
            return
        r = random.choice(pendientes)
        self.vistas.add(r["id"])
        filas = [{"elemento": e["id"], "resultado": "RECIBIDO"} for e in r["elementos"]]
        cuerpo = {"id": str(uuid.uuid4()), "remision": r["id"], "version": r["version"], "elementos": filas}
        cuerpo |= {"firma": random.choice(FIRMAS), "firmada_en": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        # 409: otra persona ya la recibió (la primera firma gana)
        rec = self.post("/recepciones/", cuerpo, donde + "Recibir con firma", str(uuid.uuid4()), tolera=(409,))
        if rec and not donde and random.random() < 0.3:
            self.ver(f"/recepciones/{cuerpo['id']}/pdf/", "PDF del soporte")


class Lider(Persona):
    weight, perfil, prefijo = 8, "LIDER", "li"
    refresca = [("solicitud.", "/solicitudes/?estado=EN_REVISION", "Panel de solicitudes")]

    @task(5)
    def aprobar(self):
        r = self.ver("/solicitudes/?estado=EN_REVISION", "Panel de solicitudes")
        if r and r["results"]:
            s = random.choice(r["results"])
            if self.ver(f"/solicitudes/{s['id']}/", "Ver una solicitud"):
                gevent.sleep(random.uniform(1, 3))
                cuerpo = {"version": s["version"], "firma": random.choice(FIRMAS)}
                ruta = f"/solicitudes/{s['id']}/aprobar-revision/"
                self.post(ruta, cuerpo, "Aprobar y firmar", str(uuid.uuid4()), tolera=(409,))

    @task(1)
    def documento(self):
        r = self.ver("/solicitudes/?estado=AUTORIZADA", "Panel de solicitudes")
        if r and r["results"]:
            self.ver(f"/solicitudes/{random.choice(r['results'])['id']}/pdf/", "PDF de la solicitud")


class Almacen(Persona):
    weight, perfil, prefijo = 7, "ALMACEN", "al"
    BANDEJA = "/solicitudes/?estado=AUTORIZADA,EN_PROCESO_DESPACHO"
    refresca = [("solicitud.", BANDEJA, "Bandeja de almacén"), ("remision.", BANDEJA, "Bandeja de almacén")]

    @task(5)
    def despachar(self):
        r = self.ver(self.BANDEJA, "Bandeja de almacén")
        libres = [s for s in (r or {}).get("results", []) if not s.get("preparacion")]
        if not libres:
            return
        choque = (409,)  # otra persona del almacén tomó la misma solicitud
        s = random.choice(libres)
        rem = self.post("/despachos/", {"solicitud": s["id"]}, "Preparar despacho", tolera=choque)
        if not rem:
            return
        gevent.sleep(random.uniform(1, 3))
        ruta = f"/despachos/{rem['id']}"
        cuerpo = {"version": rem["version"], "es_ultima": True}
        # Si otra remisión de la misma solicitud ya llevó todo, no queda nada por enviar y la app lo dice
        tolera = (409, "Agrega al menos un elemento")
        rem = self.post(ruta + "/generar/", cuerpo, "Generar remisión y su PDF", tolera=tolera)
        if not rem:
            return
        self.ver(ruta + "/pdf/", "PDF de la remisión")
        cuerpo = {"version": rem["version"], "conductor": "Conductor de prueba"}
        self.post(ruta + "/despachar/", cuerpo, "Despachar", tolera=choque)

    @task(1)
    def historial(self):
        self.ver("/despachos/?generadas=1", "Historial de remisiones")


class Consulta(Persona):
    weight, perfil, prefijo = 5, "DIRECTOR", "di"
    refresca = [("solicitud.", "/solicitudes/?estado=PENDIENTE_AUTORIZACION", "Panel de solicitudes")]

    @task(3)
    def historial(self):
        self.ver("/despachos/?generadas=1&q=" + random.choice(["obra", "000", "demo", ""]), "Historial de remisiones")

    @task(1)
    def catalogo(self):
        palabra = random.choice(["cable", "tubo", "material 1/2", "CG-01"])
        self.ver(f"/materiales/?search={palabra}", "Buscar en el catálogo")

    @task(1)
    def bitacora(self):
        self.ver("/bitacora/", "Bitácora")

    @task(1)
    def consolidado(self):
        hoy = date.today()
        self.ver(f"/reportes/consolidado/?desde={hoy - timedelta(days=7)}&hasta={hoy}", "Excel consolidado")
