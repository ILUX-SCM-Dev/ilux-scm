"""Contrato con la pantalla (#28–#31): el cuerpo que arma `aPayload()` en el front lo acepta la API tal cual."""

import uuid
from io import BytesIO

from openpyxl import load_workbook
from rest_framework.test import APIClient, APITestCase

from catalogo.models import Grupo, Material
from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario
from proyectos.pruebas import proyecto


class ContratoFormularioTests(APITestCase):
    def test_crear_editar_y_enviar_como_lo_hace_la_pantalla(self):
        op = usuario("op", OPERATIVO)
        g = Grupo.objects.create(nombre="G")
        cable = Material.objects.create(codigo="100", nombre="Cable", grupo=g, unidad="MT")
        p = proyecto("Obra")
        c = APIClient()
        c.force_authenticate(op)
        sid = str(uuid.uuid4())
        cuerpo = {  # lo que produce aPayload() con todas las secciones llenas o vacías
            "id": sid,
            "proyecto": p.id,
            "fecha_requerida": "2030-01-10",
            "numero_servicio": 1234567,
            "numero_cotizacion_interna": "1200",
            "tipo_material": True,
            "tipo_herramientas": False,
            "tipo_equipo_seguridad": False,
            "tipo_cotizacion": False,
            "actividades": ["Tender cable", "Probar"],
            "observaciones": "Línea 1\n  Línea 2",
            "elementos": [{"material": cable.id, "cantidad": "12.5", "observacion": ""}],
            "tecnicos": 3,
            "auxiliares": None,
            "horas": "1.5",
            "dias": None,
            "horario": "",
            "vehiculo_empresa": False,
            "viaticos": True,
        }
        # AUD-143: lo que ya no existe se dice en palabras, no «Clave primaria "999999" inválida»
        malo = {**cuerpo, "proyecto": 999999, "elementos": [{"material": 999999, "cantidad": "1"}]}
        r = c.post("/api/solicitudes/", malo, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(
            (r.status_code, r.json()["detail"]),
            (
                400,
                "Ese proyecto ya no existe. Elige otro. "
                "Un elemento de la lista ya no existe en el catálogo. Quítalo y elige otro.",
            ),
        )
        r = c.post("/api/solicitudes/", cuerpo, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(
            (r.json()["version"], r.json()["horas"], r.json()["observaciones"]), (1, "1.50", "Línea 1\n  Línea 2")
        )
        sin_id = {k: v for k, v in cuerpo.items() if k != "id"}
        r = c.patch(f"/api/solicitudes/{sid}/", {**sin_id, "horario": "NOCTURNO", "version": 1}, format="json")
        self.assertEqual((r.status_code, r.json()["version"]), (200, 2), r.content)
        r = c.post(f"/api/solicitudes/{sid}/enviar/", {"version": 2}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["numero"])
        self.assertEqual(r.json()["estado"], "EN_REVISION")
        # AUD-143: «1.200» al escribir, en el detalle y en el documento; la API sigue dando lo guardado
        self.assertEqual(r.json()["numero_cotizacion_interna"], "1200")
        hoja = load_workbook(BytesIO(c.get(f"/api/solicitudes/{sid}/excel/").content)).worksheets[0]
        self.assertEqual(dict(hoja.iter_rows(min_row=2, values_only=True))["Cotización interna"], "1.200")
