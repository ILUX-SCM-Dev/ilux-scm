"""Concurrencia y migración de #65/#27 con PostgreSQL real (hilos con conexión propia)."""

import threading
import uuid
from unittest import mock

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from catalogo.models import Grupo, Material
from cuentas.permisos import LIDER, OPERATIVO
from cuentas.pruebas import usuario

from . import servicios
from .models import Cliente, Proyecto


def en_hilos(*funciones):
    resultados = [None] * len(funciones)

    def correr(i, f):
        try:
            resultados[i] = f()
        finally:
            connection.close()

    hilos = [threading.Thread(target=correr, args=(i, f)) for i, f in enumerate(funciones)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(30)
    return resultados


class ArchivadoConcurrenteTests(TransactionTestCase):
    def test_archivar_el_cliente_mientras_otra_persona_le_crea_un_proyecto(self):
        lider = usuario("lider", LIDER)
        cli = Cliente.objects.create(nombre="Cliente Uno")
        barrera = threading.Barrier(2, timeout=10)
        original = servicios._validar

        def validar_a_la_vez(obj):
            barrera.wait()  # los dos ya guardaron su cambio y validan al mismo tiempo
            return original(obj)

        def archivar():
            c = APIClient()
            c.force_authenticate(lider)
            return c.patch(f"/api/clientes/{cli.id}/", {"archivado": True, "version": 1}, format="json").status_code

        def crear():
            c = APIClient()
            c.force_authenticate(lider)
            return c.post("/api/proyectos/", {"nombre": "Nuevo", "cliente": cli.id}, format="json").status_code

        with mock.patch.object(servicios, "_validar", validar_a_la_vez):
            codigos = en_hilos(archivar, crear)
        cli.refresh_from_db()
        # Nunca quedan las dos cosas: cliente archivado con un proyecto activo
        activos = Proyecto.objects.filter(cliente=cli, archivado=False).count()
        self.assertFalse(cli.archivado and activos, (codigos, cli.archivado, activos))
        self.assertEqual(sorted(codigos), [200, 400] if cli.archivado else [201, 400])


class EdicionConcurrenteTests(TransactionTestCase):
    def test_dos_pantallas_con_la_misma_version_una_gana_y_la_otra_recibe_409(self):
        op = usuario("op", OPERATIVO)
        g = Grupo.objects.create(nombre="G")
        Material.objects.create(codigo="1", nombre="X", grupo=g, unidad="MT")
        c = APIClient()
        c.force_authenticate(op)
        s = c.post("/api/solicitudes/", {"observaciones": "a"}, format="json").json()

        def editar(texto):
            def f():
                cl = APIClient()
                cl.force_authenticate(op)
                return cl.patch(
                    f"/api/solicitudes/{s['id']}/", {"version": 1, "observaciones": texto}, format="json"
                ).status_code

            return f

        codigos = en_hilos(editar("pantalla 1"), editar("pantalla 2"))
        self.assertEqual(sorted(codigos), [200, 409])
        final = c.get(f"/api/solicitudes/{s['id']}/").json()
        self.assertEqual(final["version"], 2)


class MigracionPrototipoTests(TransactionTestCase):
    """Los proyectos del prototipo pasan a la app nueva con su mismo id y las remisiones siguen apuntando a ellos."""

    antes = [("proyectos", "0001_proyectos_y_clientes"), ("remisiones", "0002_quitar_consecutivo_viejo")]
    despues = [("proyectos", "0002_proyectos_del_prototipo"), ("remisiones", "0003_proyecto_de_la_app_proyectos")]

    def test_migra_proyectos_con_su_id_y_las_remisiones_no_se_rompen(self):
        ex = MigrationExecutor(connection)
        ex.migrate(self.antes)
        apps = ex.loader.project_state(self.antes).apps
        Viejo = apps.get_model("remisiones", "Proyecto")
        User = apps.get_model("auth", "User")
        Empleado = apps.get_model("remisiones", "Empleado")
        Remision = apps.get_model("remisiones", "Remision")  # nombre de entonces
        u = User.objects.create(username="x")
        p1 = Viejo.objects.create(id=7, nombre="Obra vieja", activo=True)
        Viejo.objects.create(id=9, nombre="Obra cerrada", activo=False)
        e = Empleado.objects.create(nombre="E", cedula="1")
        rem = Remision.objects.create(id=uuid.uuid4(), proyecto=p1, entregada_por=u, recibida_por=e)

        ex = MigrationExecutor(connection)
        ex.loader.build_graph()
        ex.migrate(self.despues)
        apps = ex.loader.project_state(self.despues).apps
        Nuevo = apps.get_model("proyectos", "Proyecto")
        self.assertEqual(
            sorted(Nuevo.objects.values_list("id", "nombre", "archivado", "cliente__nombre")),
            [(7, "Obra vieja", False, "Sin cliente asignado"), (9, "Obra cerrada", True, "Sin cliente asignado")],
        )
        self.assertEqual(apps.get_model("remisiones", "Remision").objects.get(pk=rem.pk).proyecto_id, 7)
        # La secuencia sigue después del mayor: un proyecto nuevo no choca con los migrados
        nuevo = Nuevo.objects.create(nombre="Otro", cliente_id=Nuevo.objects.get(pk=7).cliente_id)
        self.assertGreater(nuevo.id, 9)
        ex = MigrationExecutor(connection)
        ex.loader.build_graph()
        ex.migrate(ex.loader.graph.leaf_nodes())  # deja la base como al principio para las demás pruebas
