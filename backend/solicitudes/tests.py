"""Solicitud con elementos, actividades y estados (#27). Reglas en docs/diseno/02-estados.md."""

import shutil
import tempfile
import uuid
from unittest import mock

from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from auditoria.models import Registro
from catalogo.models import Grupo, Material
from configuracion.models import Empresa
from cuentas.permisos import ADMIN, ALMACEN, DIRECTOR, LIDER, OPERATIVO
from cuentas.pruebas import usuario
from notificaciones.models import Notificacion
from proyectos.pruebas import proyecto
from remisiones.tests import png_b64

from . import servicios
from .models import Solicitud

E = Solicitud.Estado
TMP_MEDIA = tempfile.mkdtemp(prefix="scm-sol-")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class SolicitudesTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.op = usuario("op", OPERATIVO, first_name="Oscar")
        cls.op2 = usuario("op2", OPERATIVO)
        cls.lider = usuario("lider", LIDER, first_name="Laura")
        cls.dir = usuario("dir", DIRECTOR, first_name="Diana")
        cls.alm = usuario("alm", ALMACEN)
        cls.admin = usuario("adm", ADMIN)
        g = Grupo.objects.create(nombre="G")
        cls.cable = Material.objects.create(codigo="100", nombre="CABLE 12", grupo=g, unidad="MT")
        cls.tornillo = Material.objects.create(codigo="200", nombre="TORNILLO", grupo=g, unidad="UNIDAD")
        cls.proy = proyecto("Obra norte", cliente="Cliente Uno")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def como(self, u):
        c = APIClient()
        c.force_authenticate(u)
        return c

    def datos(self, **kw):
        d = {
            "id": str(uuid.uuid4()),
            "proyecto": self.proy.id,
            "fecha_requerida": "2027-02-01",
            "tipo_material": True,
            "elementos": [
                {"material": self.cable.id, "cantidad": "12.5", "observacion": "rojo"},
                {"material": self.tornillo.id, "cantidad": "40"},
            ],
            "actividades": ["Tender cableado", "  ", "Conectar tablero"],
        }
        d.update(kw)
        return d

    def borrador(self, **kw):
        r = self.como(self.op).post("/api/solicitudes/", self.datos(**kw), format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()

    def enviada(self, **kw):
        s = self.borrador(**kw)
        r = self.como(self.op).post(f"/api/solicitudes/{s['id']}/enviar/", {"version": s["version"]}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def v(self, s):
        return Solicitud.objects.get(pk=s["id"]).version

    def post(self, u, s, accion, datos=None):
        # Toda acción manda la versión que tenía la pantalla (AUD-07)
        datos = {"version": self.v(s), **(datos or {})}
        return self.como(u).post(f"/api/solicitudes/{s['id']}/{accion}/", datos, format="json")

    # ------------------------------------------------------------ crear y editar

    def test_el_operativo_crea_un_borrador_provisional_con_el_id_del_celular(self):
        s = self.borrador()
        self.assertEqual((s["estado"], s["numero"], s["numero_mostrado"]), (E.EN_ELABORACION, None, "Provisional"))
        self.assertEqual(s["cliente_nombre"], "Cliente Uno")
        self.assertEqual([e["cantidad"] for e in s["elementos"]], ["12.50", "40.00"])
        self.assertEqual(s["actividades"], ["Tender cableado", "Conectar tablero"])  # las vacías se descartan
        self.assertEqual(s["acciones"], ["editar", "enviar", "cancelar"])
        self.assertTrue(Registro.objects.filter(accion=Registro.Accion.CREAR, objeto_id=s["id"]).exists())

    def test_solo_el_operativo_crea(self):
        for u in (self.lider, self.dir, self.alm, self.admin):
            self.assertEqual(self.como(u).post("/api/solicitudes/", self.datos(), format="json").status_code, 403)

    def test_un_borrador_puede_quedar_a_medias(self):
        r = self.como(self.op).post("/api/solicitudes/", {"observaciones": "luego sigo"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        # Pero no se envía sin proyecto, fecha ni elementos
        r = self.post(self.op, r.json(), "enviar")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.json()["errores"]), {"proyecto", "fecha_requerida", "elementos"})

    def test_cantidades_enteras_si_la_unidad_no_admite_decimales(self):
        d = self.datos(elementos=[{"material": self.tornillo.id, "cantidad": "1.5"}])
        r = self.como(self.op).post("/api/solicitudes/", d, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("sin decimales", r.json()["detail"])
        self.assertFalse(Solicitud.objects.exists())  # nada a medias

    def test_no_acepta_proyecto_ni_material_archivado(self):
        viejo = proyecto("Vieja", cliente="Cliente Uno", archivado=True)
        r = self.como(self.op).post("/api/solicitudes/", self.datos(proyecto=viejo.id), format="json")
        self.assertEqual(r.status_code, 400)
        Material.objects.filter(pk=self.cable.pk).update(activo=False)
        r = self.como(self.op).post("/api/solicitudes/", self.datos(), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("archivado", r.json()["detail"])

    def test_la_cola_puede_reenviar_la_creacion_sin_duplicar(self):
        d = self.datos()
        c = self.como(self.op)
        clave = str(uuid.uuid4())
        r1 = c.post("/api/solicitudes/", d, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        r2 = c.post("/api/solicitudes/", d, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code), (201, 201))
        self.assertEqual(r2["Idempotent-Replayed"], "true")
        self.assertEqual(Solicitud.objects.count(), 1)

    def test_editar_borrador_con_version_y_bitacora(self):
        s = self.borrador()
        c = self.como(self.op)
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": 1, "observaciones": "urgente"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["version"], 2)
        reg = Registro.objects.filter(accion=Registro.Accion.MODIFICAR, objeto_id=s["id"]).get()
        self.assertEqual(reg.cambios["observaciones"], ["", "urgente"])
        # Con una versión vieja: 409 y no cambia nada
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": 1, "observaciones": "otra"}, format="json")
        self.assertEqual(r.status_code, 409)
        # Otro operativo ni la ve
        self.assertEqual(
            self.como(self.op2)
            .patch(f"/api/solicitudes/{s['id']}/", {"observaciones": "x"}, format="json")
            .status_code,
            404,
        )

    def test_nunca_se_cambia_el_estado_ni_el_numero_por_patch(self):
        s = self.borrador()
        r = self.como(self.op).patch(
            f"/api/solicitudes/{s['id']}/", {"version": 1, "estado": E.AUTORIZADA, "numero": "SOL-1"}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.json()["estado"], r.json()["numero"]), (E.EN_ELABORACION, None))

    # ------------------------------------------------------------ visibilidad

    def test_quien_ve_que(self):
        borr = self.borrador()
        env = self.enviada()
        ids = lambda u: {x["id"] for x in self.como(u).get("/api/solicitudes/").json()["results"]}  # noqa: E731
        self.assertEqual(ids(self.op), {borr["id"], env["id"]})
        self.assertEqual(ids(self.op2), set())
        self.assertEqual(ids(self.lider), {env["id"]})  # el borrador es solo del solicitante
        self.assertEqual(ids(self.dir), {env["id"]})
        self.assertEqual(ids(self.alm), set())  # almacén solo ve las autorizadas
        self.assertEqual(APIClient().get("/api/solicitudes/").status_code, 401)

    def test_filtros(self):
        env = self.enviada()
        self.borrador()
        c = self.como(self.op)
        num = lambda q: [x["id"] for x in c.get("/api/solicitudes/", q).json()["results"]]  # noqa: E731
        self.assertEqual(num({"estado": "en_revision"}), [env["id"]])
        self.assertEqual(num({"numero": env["numero"][-4:]}), [env["id"]])
        self.assertEqual(len(num({"q": "obra"})), 2)
        self.assertEqual(len(num({"mias": "1", "proyecto": self.proy.id})), 2)

    # ------------------------------------------------------------ enviar

    def test_enviar_asigna_numero_copia_cliente_y_guarda_el_original(self):
        Empresa.objects.filter(pk=1).update(prefijo_solicitud="SOL")
        with mock.patch("solicitudes.servicios.publicar") as pub:
            s = self.enviada()
        self.assertRegex(s["numero"], r"^SOL-\d{4}-0001$")
        self.assertEqual(s["estado"], E.EN_REVISION)
        self.assertEqual([e["codigo"] for e in s["original"]["elementos"]], ["100", "200"])
        enviada = [c for c in pub.call_args_list if c.args[0] == "solicitud.enviada"]
        self.assertEqual(len(enviada), 1)
        self.assertEqual(enviada[0].kwargs["perfiles"], [LIDER, DIRECTOR])
        # El cliente quedó copiado: cambiar el cliente del proyecto no la toca
        sol = Solicitud.objects.get(pk=s["id"])
        otro = proyecto("x", cliente="Cliente Dos").cliente
        self.proy.cliente = otro
        self.proy.save()
        sol.refresh_from_db()
        self.assertEqual(sol.cliente.nombre, "Cliente Uno")
        # Los números siguen sin repetirse
        self.assertTrue(self.enviada()["numero"].endswith("0002"))

    def test_solo_el_solicitante_envia(self):
        s = self.borrador()
        Solicitud.objects.filter(pk=s["id"]).update(estado=E.DEVUELTA)  # para que el líder la vea
        self.assertEqual(self.post(self.lider, s, "enviar").status_code, 403)

    def test_enviar_dos_veces_da_conflicto_de_estado(self):
        s = self.enviada()
        r = self.post(self.op, s, "enviar")
        self.assertEqual((r.status_code, r.json()["codigo"]), (409, "estado"))

    # ------------------------------------------------------------ revisión

    def test_devolver_y_reenviar_conserva_el_numero(self):
        s = self.enviada()
        self.assertEqual(self.post(self.lider, s, "devolver").status_code, 400)  # sin comentario
        r = self.post(self.lider, s, "devolver", {"comentario": "Falta la cantidad del tablero"})
        self.assertEqual(r.json()["estado"], E.DEVUELTA)
        self.assertEqual(r.json()["devoluciones"][0]["comentario"], "Falta la cantidad del tablero")
        self.assertEqual(self.post(self.dir, s, "devolver", {"comentario": "x"}).status_code, 403)
        c = self.como(self.op)
        c.patch(f"/api/solicitudes/{s['id']}/", {"version": self.v(s), "observaciones": "corregida"}, format="json")
        r = self.post(self.op, s, "enviar")
        self.assertEqual((r.json()["estado"], r.json()["numero"]), (E.EN_REVISION, s["numero"]))

    def test_la_lider_modifica_elementos_en_revision_con_bitacora_y_el_original_queda(self):
        s = self.enviada()
        c = self.como(self.lider)
        r = c.patch(
            f"/api/solicitudes/{s['id']}/",
            {"version": self.v(s), "elementos": [{"material": self.cable.id, "cantidad": "10"}]},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.json()["elementos"]), 1)
        self.assertEqual(len(r.json()["original"]["elementos"]), 2)  # §7.2
        reg = Registro.objects.filter(accion=Registro.Accion.MODIFICAR, objeto_id=s["id"]).get()
        self.assertEqual(reg.cambios["elementos"][1], ["100 × 10"])
        # El proyecto no lo cambia la líder; el solicitante tampoco puede editar mientras está en revisión
        r = c.patch(f"/api/solicitudes/{s['id']}/", {"version": self.v(s), "proyecto": self.proy.id}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.como(self.op).patch(
            f"/api/solicitudes/{s['id']}/", {"version": self.v(s), "observaciones": "x"}, format="json"
        )
        self.assertEqual(r.status_code, 403)

    def test_aprobar_sin_firma_queda_para_el_director_y_el_firma(self):
        s = self.enviada()
        with mock.patch("solicitudes.servicios.publicar") as pub:
            r = self.post(self.lider, s, "aprobar-revision")
        self.assertEqual(r.json()["estado"], E.PENDIENTE_AUTORIZACION)
        self.assertEqual(pub.call_args.args[0], "solicitud.pendiente_autorizacion")
        self.assertEqual(self.post(self.dir, s, "firmar").status_code, 400)  # sin firma
        self.assertEqual(self.post(self.alm, s, "firmar", {"firma": png_b64()}).status_code, 404)  # ni la ve
        r = self.post(self.dir, s, "firmar", {"firma": "data:image/png;base64,AAAA"})
        self.assertEqual(r.status_code, 400)
        r = self.post(self.dir, s, "firmar", {"firma": png_b64()})
        self.assertEqual(r.status_code, 200, r.content)
        d = r.json()
        self.assertEqual(d["estado"], E.AUTORIZADA)
        self.assertEqual(d["autorizaciones"][0]["tipo"], DIRECTOR)
        # Ahora almacén la ve, pero sin la imagen de la firma (D1)
        vista = self.como(self.alm).get(f"/api/solicitudes/{s['id']}/").json()
        self.assertNotIn("firma_url", vista["autorizaciones"][0])
        self.assertNotIn(
            "firma_url", self.como(self.op).get(f"/api/solicitudes/{s['id']}/").json()["autorizaciones"][0]
        )
        url = d["autorizaciones"][0]["firma_url"]
        self.assertEqual(self.como(self.lider).get(url).status_code, 200)
        self.assertEqual(self.como(self.alm).get(url).status_code, 404)

    def test_aprobar_y_firmar_en_un_paso(self):
        s = self.enviada()
        r = self.post(self.lider, s, "aprobar-revision", {"firma": png_b64()})
        self.assertEqual(r.json()["estado"], E.AUTORIZADA)
        self.assertTrue(Registro.objects.filter(accion=Registro.Accion.FIRMAR, objeto_id=s["id"]).exists())

    def test_con_cotizacion_pasa_por_la_aprobacion_del_cliente(self):
        s = self.enviada(tipo_cotizacion=True)
        r = self.post(self.lider, s, "aprobar-revision", {"firma": png_b64()})
        self.assertEqual(r.json()["estado"], E.PENDIENTE_APROBACION_CLIENTE)
        self.assertEqual(self.post(self.dir, s, "aprobacion-cliente").status_code, 403)
        r = self.post(self.lider, s, "aprobacion-cliente", {"nota": "Correo del cliente del 3 de feb"})
        # Ya estaba firmada: va directo a Autorizada
        self.assertEqual(r.json()["estado"], E.AUTORIZADA)
        self.assertEqual(r.json()["aprobacion_cliente"]["nota"], "Correo del cliente del 3 de feb")

    def test_la_cotizacion_aprobada_avisa_al_solicitante(self):
        # #55: el aviso de «cotización aprobada» es solo para quien pidió; el director ya recibe «pendiente de firma»
        s = self.enviada(tipo_cotizacion=True)
        self.post(self.lider, s, "aprobar-revision")
        self.assertEqual(self.post(self.lider, s, "aprobacion-cliente").status_code, 200)
        dest = Notificacion.objects.filter(tipo="solicitud.cotizacion_aprobada", objeto_id=s["id"])
        self.assertEqual(list(dest.values_list("destinatario", flat=True)), [self.op.pk])
        self.assertTrue(
            Notificacion.objects.filter(tipo="solicitud.pendiente_autorizacion", objeto_id=s["id"]).exists()
        )

    def test_con_cotizacion_sin_firma_y_la_opcion_apagada(self):
        s = self.enviada(tipo_cotizacion=True)
        r = self.post(self.lider, s, "aprobar-revision")
        self.assertEqual(r.json()["estado"], E.PENDIENTE_APROBACION_CLIENTE)
        r = self.post(self.lider, s, "aprobacion-cliente")
        self.assertEqual(r.json()["estado"], E.PENDIENTE_AUTORIZACION)
        # AUD-114: la pantalla explica qué pasa al aprobar con lo que dice el servidor
        self.assertTrue(self.como(self.lider).get(f"/api/solicitudes/{s['id']}/").json()["espera_aprobacion_cliente"])
        Empresa.objects.filter(pk=1).update(aprobacion_cliente_con_cotizacion=False)
        s2 = self.enviada(tipo_cotizacion=True)
        self.assertFalse(self.como(self.lider).get(f"/api/solicitudes/{s2['id']}/").json()["espera_aprobacion_cliente"])
        self.assertEqual(self.post(self.lider, s2, "aprobar-revision").json()["estado"], E.PENDIENTE_AUTORIZACION)

    def test_el_admin_no_firma_por_otros(self):
        s = self.enviada()
        self.post(self.lider, s, "aprobar-revision")
        self.assertEqual(self.post(self.admin, s, "firmar", {"firma": png_b64()}).status_code, 403)

    # ------------------------------------------------------------ cancelar (Q3)

    def test_el_solicitante_cancela_antes_de_autorizar_con_motivo(self):
        s = self.enviada()
        self.assertEqual(self.post(self.op, s, "cancelar").status_code, 400)
        r = self.post(self.op, s, "cancelar", {"motivo": "Ya no se necesita"})
        self.assertEqual((r.json()["estado"], r.json()["motivo_cancelacion"]), (E.CANCELADA, "Ya no se necesita"))
        self.assertEqual(r.json()["numero"], s["numero"])  # el número no se reutiliza
        self.assertEqual(r.json()["acciones"], [])

    def test_autorizada_solo_la_cancelan_lider_o_admin_y_avisa_a_almacen(self):
        s = self.enviada()
        self.post(self.lider, s, "aprobar-revision", {"firma": png_b64()})
        self.assertEqual(self.post(self.op, s, "cancelar", {"motivo": "x"}).status_code, 403)
        with mock.patch("solicitudes.servicios.publicar") as pub:
            r = self.post(self.admin, s, "cancelar", {"motivo": "El cliente suspendió la obra"})
        self.assertEqual(r.json()["estado"], E.CANCELADA)
        self.assertEqual(pub.call_args.kwargs["perfiles"], [LIDER, ALMACEN])

    def test_con_firma_el_solicitante_ya_no_cancela(self):
        s = self.enviada(tipo_cotizacion=True)
        self.post(self.lider, s, "aprobar-revision", {"firma": png_b64()})  # firmada, esperando al cliente
        self.assertEqual(self.post(self.op, s, "cancelar", {"motivo": "x"}).status_code, 403)

    def test_en_despacho_no_se_cancela_y_el_sistema_la_cierra(self):
        s = self.enviada()
        self.post(self.lider, s, "aprobar-revision", {"firma": png_b64()})
        sol = Solicitud.objects.get(pk=s["id"])
        servicios.iniciar_despacho(sol)
        servicios.iniciar_despacho(sol)  # repetirlo no hace nada
        self.assertEqual(self.post(self.lider, s, "cancelar", {"motivo": "x"}).status_code, 409)
        servicios.marcar_remisionada(sol)
        sol.refresh_from_db()
        self.assertEqual(sol.estado, E.REMISIONADA)

    def test_la_cola_reenvia_una_accion_rechazada_y_recibe_lo_mismo(self):
        s = self.enviada()
        clave = str(uuid.uuid4())
        c = self.como(self.op)
        datos = {"version": s["version"]}
        r1 = c.post(f"/api/solicitudes/{s['id']}/enviar/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        r2 = c.post(f"/api/solicitudes/{s['id']}/enviar/", datos, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        self.assertEqual((r1.status_code, r2.status_code), (409, 409))
        self.assertEqual(r2["Idempotent-Replayed"], "true")

    def test_la_hora_del_celular_queda_en_la_bitacora(self):
        s = self.borrador()
        self.como(self.op).post(
            f"/api/solicitudes/{s['id']}/enviar/",
            {"version": s["version"]},
            format="json",
            HTTP_X_FECHA_DISPOSITIVO="2027-01-10T08:30:00-05:00",
        )
        reg = Registro.objects.filter(accion=Registro.Accion.CAMBIAR_ESTADO, objeto_id=s["id"]).get()
        self.assertEqual(reg.fecha_dispositivo.isoformat(), "2027-01-10T13:30:00+00:00")
