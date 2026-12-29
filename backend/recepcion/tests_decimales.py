"""AUD-50 (#184): la recepción se valida con la unidad de la versión que se firma, no con el catálogo de hoy."""

import tempfile
import uuid

from django.test import override_settings
from rest_framework.test import APITestCase

from catalogo.models import Material
from configuracion.models import Unidad
from remisiones.models import VersionRemision

from .models import Recepcion
from .tests import Base

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class DecimalesDeLaVersionTests(Base, APITestCase):
    """Remisión de 5,25 MT de cable (admite decimales) y 2 UND de tubo (no los admite)."""

    def setUp(self):
        super().setUp()
        _, self.d = self.despachada()
        self.q = self.escanear(self.d).json()  # lo que descargó el celular
        self.id_cable, self.id_tubo = (e["id"] for e in self.q["elementos"])

    def unidad(self, codigo, admite):
        u = Unidad.objects.get(codigo=codigo)
        u.admite_decimales = admite
        u.save()

    def recibido(self, cable=None, tubo=None, q=None, **kw):
        """Recibe con novedad lo que se pase y bien lo demás."""
        filas = [
            {"elemento": pk, "resultado": "RECIBIDO"}
            if n is None
            else {"elemento": pk, "resultado": "NOVEDAD", "novedad": "Faltó", "recibido": n}
            for pk, n in ((self.id_cable, cable), (self.id_tubo, tubo))
        ]
        return self.recibir(q or self.q, filas, **kw)[0]

    def admite(self):
        return [(e["unidad"], e["admite_decimales"]) for e in self.escanear(self.d).json()["elementos"]]

    def cantidades(self):
        rec = Recepcion.objects.get(remision_id=self.d["id"])
        return [str(x.recibido) for x in rec.elementos.order_by("elemento__orden")]

    def test_la_foto_guarda_si_la_unidad_admite_decimales(self):
        v = VersionRemision.objects.get(remision_id=self.d["id"])
        self.assertEqual([e["admite_decimales"] for e in v.contenido["elementos"]], [True, False])

    def test_decimales_permitidos_enteros_obligatorios_y_cero(self):
        self.assertIn("escribe un número entero, sin decimales", str(self.recibido(tubo="1.5").json()))
        self.assertEqual(self.recibido(cable="4.75", tubo="0").status_code, 201)
        self.assertEqual(self.cantidades(), ["4.75", "0.00"])

    def test_la_unidad_deja_de_admitir_decimales_despues_de_emitir(self):
        self.unidad("MT", False)
        self.assertEqual(self.admite(), [("MT", True), ("UND", False)])
        r = self.recibido(cable="4.75")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.cantidades(), ["4.75", "2.00"])

    def test_desde_la_cola_despues_del_cambio(self):
        """El celular la descargó, se quedó sin señal y la unidad cambió antes de sincronizar (D11)."""
        en_cola = self.como(self.op2).get("/api/sincronizacion/paquete/").json()["remisiones"][0]
        self.unidad("MT", False)
        r = self.recibido(cable="4.75", q=en_cola, cabeceras={"HTTP_IDEMPOTENCY_KEY": str(uuid.uuid4())})
        self.assertEqual(r.status_code, 201, r.content)
        # Un segundo celular que descarga ahora ve la misma regla que valida el servidor
        self.assertEqual(self.cantidades(), ["4.75", "2.00"])

    def test_el_material_cambia_de_unidad_despues_de_emitir(self):
        Material.objects.filter(pk=self.cable.pk).update(unidad="UND")
        Material.objects.filter(pk=self.tubo.pk).update(unidad="MT")
        self.assertEqual(self.admite(), [("MT", True), ("UND", False)])
        self.assertIn("escribe un número entero, sin decimales", str(self.recibido(tubo="1.5").json()))
        self.assertEqual(self.recibido(cable="4.75").status_code, 201)

    def test_sobre_una_version_anterior_vale_la_regla_de_esa_version(self):
        """Se emitió la 1 en MT; el cable pasó a UND y almacén sacó la 2. El celular firma la 1."""
        Material.objects.filter(pk=self.cable.pk).update(unidad="UND")
        r = self.como(self.alm).post(
            f"/api/despachos/{self.d['id']}/modificar/",
            {
                "version": self.d["version"],
                "motivo": "Sale en unidades",
                "elementos": [
                    {"material": self.cable.id, "cantidad": "5"},
                    {"material": self.tubo.id, "cantidad": "2"},
                ],
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.admite(), [("UND", False), ("UND", False)])  # la vigente, la 2
        self.assertEqual(self.recibido(cable="4.75").status_code, 201)
        self.assertEqual(Recepcion.objects.get(remision_id=self.d["id"]).version.numero, 1)

    def test_una_foto_sin_el_dato_usa_su_unidad_con_la_configuracion_de_hoy(self):
        """Emitida antes de AUD-50: la foto dice MT, no si admitía decimales. No se inventa: se mira MT hoy."""
        v = VersionRemision.objects.get(remision_id=self.d["id"])
        for e in v.contenido["elementos"]:
            del e["admite_decimales"]
        v.save(update_fields=["contenido"])
        Material.objects.filter(pk=self.cable.pk).update(unidad="UND")
        self.assertEqual(self.admite(), [("MT", True), ("UND", False)])
        self.unidad("MT", False)
        self.assertEqual(self.admite(), [("MT", False), ("UND", False)])
        self.assertIn("escribe un número entero, sin decimales", str(self.recibido(cable="4.75").json()))

    def test_sin_foto_usa_el_catalogo_de_hoy(self):
        VersionRemision.objects.filter(remision_id=self.d["id"]).update(contenido=None, contenido_sha256="")
        Material.objects.filter(pk=self.cable.pk).update(unidad="UND")
        self.assertEqual(self.admite(), [("UND", False), ("UND", False)])
