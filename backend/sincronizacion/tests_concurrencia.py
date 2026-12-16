"""AUD-06: dos copias de la misma acción al mismo tiempo (PostgreSQL real, hilos con su propia conexión)."""

import threading
import uuid

from django.db import connection, transaction
from django.test import TransactionTestCase
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from cuentas.permisos import OPERATIVO
from cuentas.pruebas import usuario

from .idempotencia import idempotente
from .models import AccionSincronizada

EJECUCIONES = []
BARRERA = threading.Barrier(2, timeout=10)


class VistaLenta(APIView):
    @transaction.atomic
    @idempotente
    def post(self, request):
        EJECUCIONES.append(1)
        BARRERA.wait()  # las dos copias ya hicieron el trabajo; ahora compiten por guardar la clave
        return Response({"ok": True}, status=201)


class ConcurrenciaTests(TransactionTestCase):
    def test_dos_copias_a_la_vez_una_gana_y_la_otra_recibe_en_proceso(self):
        u = usuario("opc", OPERATIVO)
        clave = str(uuid.uuid4())
        resultados = []

        def enviar():
            try:
                req = APIRequestFactory().post("/api/x/", {"a": 1}, format="json", HTTP_IDEMPOTENCY_KEY=clave)
                force_authenticate(req, user=u)
                r = VistaLenta.as_view()(req)
                resultados.append((r.status_code, (r.data or {}).get("codigo")))
            finally:
                connection.close()

        hilos = [threading.Thread(target=enviar) for _ in range(2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(20)
        self.assertEqual(sorted(resultados, key=str), sorted([(201, None), (409, "en_proceso")], key=str))
        self.assertEqual(AccionSincronizada.objects.count(), 1)
        # El reintento posterior recibe la respuesta guardada sin volver a ejecutar
        req = APIRequestFactory().post("/api/x/", {"a": 1}, format="json", HTTP_IDEMPOTENCY_KEY=clave)
        force_authenticate(req, user=u)
        r = VistaLenta.as_view()(req)
        self.assertEqual((r.status_code, r["Idempotent-Replayed"]), (201, "true"))
        self.assertEqual(len(EJECUCIONES), 2)
