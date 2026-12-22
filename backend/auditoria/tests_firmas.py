"""#156 (D25): las firmas viven en la base, no en el disco, y no se modifican. Datos sintéticos."""

import base64
import hashlib
import importlib
import os
import shutil
import tempfile

from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APITestCase

from recepcion.models import Recepcion
from recepcion.tests import FIRMA
from recepcion.tests import Base as BaseRecepcion
from solicitudes.models import Autorizacion

from .models import FirmaInmutable, ImagenFirma

PNG = base64.b64decode(FIRMA.split(",", 1)[1])


def imagenes(pdf):
    return pdf.count(b"/Subtype /Image")


def archivos(carpeta):
    return [os.path.join(d, f) for d, _, fs in os.walk(carpeta) for f in fs]


class FirmasEnLaBaseTests(BaseRecepcion, APITestCase):
    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp(prefix="scm-156-")
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        ajuste = override_settings(MEDIA_ROOT=self.media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)

    def test_firmar_y_recibir_guardan_la_imagen_en_la_base_y_nada_en_el_disco(self):
        s, d = self.despachada()  # la líder firma la autorización al aprobar
        res, _ = self.recibir(self.escanear(d).json())
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(archivos(self.media), [])
        a = Autorizacion.objects.get(solicitud_id=s["id"])
        rec = Recepcion.objects.get(remision_id=d["id"])
        for firma, huella in ((a.imagen_firma, a.sha256), (rec.imagen_firma, rec.firma_sha256)):
            self.assertEqual(bytes(firma.png), PNG)
            self.assertEqual(firma.sha256, huella)
        self.assertEqual(ImagenFirma.objects.count(), 2)

    def test_sin_carpeta_media_la_imagen_y_los_pdf_siguen_mostrando_la_firma(self):
        s, d = self.despachada()
        self.recibir(self.escanear(d).json())
        shutil.rmtree(self.media)  # como un despliegue nuevo en App Platform: el disco vuelve a empezar
        a = Autorizacion.objects.get(solicitud_id=s["id"])
        r = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/firmas/{a.pk}/")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/png"))
        self.assertEqual(b"".join(r) if r.streaming else r.content, PNG)
        self.assertIn("no-store", r["Cache-Control"])
        pdf_sol = self.como(self.lider).get(f"/api/solicitudes/{s['id']}/pdf/").content
        pdf_rem = self.como(self.alm).get(f"/api/despachos/{d['id']}/pdf/").content
        self.assertGreaterEqual(imagenes(pdf_sol), 1)
        self.assertGreaterEqual(imagenes(pdf_rem), 1)

    def test_la_imagen_sigue_oculta_para_quien_no_ve_firmas(self):
        s, _ = self.despachada()
        a = Autorizacion.objects.get(solicitud_id=s["id"])
        self.assertEqual(self.como(self.alm).get(f"/api/solicitudes/{s['id']}/firmas/{a.pk}/").status_code, 404)


class ImagenFirmaInmutableTests(TestCase):
    def setUp(self):
        self.img = ImagenFirma.guardar(PNG)

    def test_guardar_calcula_la_huella(self):
        self.assertEqual(self.img.sha256, hashlib.sha256(PNG).hexdigest())

    def test_el_modelo_no_deja_modificar_ni_borrar(self):
        self.img.sha256 = "otra"
        with self.assertRaises(FirmaInmutable):
            self.img.save()
        with self.assertRaises(FirmaInmutable):
            self.img.delete()
        with self.assertRaises(FirmaInmutable):
            ImagenFirma.objects.filter(pk=self.img.pk).update(sha256="otra")
        with self.assertRaises(FirmaInmutable):
            ImagenFirma.objects.filter(pk=self.img.pk).delete()

    def test_la_base_rechaza_update_y_delete_directos(self):
        if connection.vendor != "postgresql":
            self.skipTest("El trigger solo existe en PostgreSQL")
        for sql in (
            "UPDATE auditoria_imagenfirma SET sha256 = 'otra' WHERE id = %s",
            "DELETE FROM auditoria_imagenfirma WHERE id = %s",
        ):
            with self.subTest(sql=sql), self.assertRaises(DatabaseError), transaction.atomic():
                with connection.cursor() as c:
                    c.execute(sql, [self.img.pk])
        self.assertEqual(ImagenFirma.objects.get(pk=self.img.pk).sha256, hashlib.sha256(PNG).hexdigest())


class MigracionDeFirmasTests(TransactionTestCase):
    """Las migraciones 0004 de solicitudes y 0002 de recepción copian las firmas del disco con su huella."""

    ANTES = [("solicitudes", "0004_imagen_firma_en_la_base"), ("recepcion", "0002_imagen_firma_en_la_base")]

    def setUp(self):
        self.media = tempfile.mkdtemp(prefix="scm-156-mig-")
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        ajuste = override_settings(MEDIA_ROOT=self.media)
        ajuste.enable()
        self.addCleanup(ajuste.disable)
        self.addCleanup(self.migrar_a_la_ultima)
        self.apps = self.migrar(self.ANTES)

    def migrar(self, destino):
        ejecutor = MigrationExecutor(connection)
        ejecutor.migrate(destino)
        return MigrationExecutor(connection).loader.project_state(destino).apps

    def migrar_a_la_ultima(self):
        ejecutor = MigrationExecutor(connection)
        ejecutor.migrate(ejecutor.loader.graph.leaf_nodes())

    def archivo(self, nombre, contenido=PNG):
        ruta = os.path.join(self.media, nombre)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "wb") as f:
            f.write(contenido)
        return nombre

    def test_copia_las_que_coinciden_y_deja_sin_imagen_las_perdidas_o_alteradas(self):
        apps = self.apps
        u = apps.get_model("auth", "User").objects.create(username="hist")
        sol = apps.get_model("solicitudes", "Solicitud").objects.create(solicitante=u)
        Aut = apps.get_model("solicitudes", "Autorizacion")
        huella = hashlib.sha256(PNG).hexdigest()
        bien = Aut.objects.create(
            solicitud=sol, tipo="LIDER", usuario=u, imagen=self.archivo("a/bien.png"), sha256=huella
        )
        vieja = Aut.objects.create(solicitud=sol, tipo="DIRECTOR", usuario=u, imagen=self.archivo("a/vieja.png"))
        perdida = Aut.objects.create(solicitud=sol, tipo="LIDER", usuario=u, imagen="a/no-existe.png", sha256=huella)
        alterada = Aut.objects.create(
            solicitud=sol, tipo="LIDER", usuario=u, imagen=self.archivo("a/alterada.png", PNG + b"x"), sha256=huella
        )
        cli = apps.get_model("proyectos", "Cliente").objects.create(nombre="Cliente hist")
        p = apps.get_model("proyectos", "Proyecto").objects.create(nombre="Obra hist", cliente=cli)
        rem = apps.get_model("remisiones", "Remision").objects.create(solicitud=sol, proyecto=p, creada_por=u)
        v = apps.get_model("remisiones", "VersionRemision").objects.create(remision=rem, creada_por=u)
        rec = apps.get_model("recepcion", "Recepcion").objects.create(
            remision=rem, version=v, receptor=u, firma=self.archivo("r/rec.png"), firma_sha256=huella
        )

        m_sol = importlib.import_module("solicitudes.migrations.0004_imagen_firma_en_la_base")
        m_rec = importlib.import_module("recepcion.migrations.0002_imagen_firma_en_la_base")
        with self.assertLogs("scm.firmas", "WARNING"):
            m_sol.copiar(apps, None)
        m_rec.copiar(apps, None)
        m_sol.copiar(apps, None)  # volver a correrla no duplica nada

        def png_de(obj):
            obj.refresh_from_db()
            return bytes(obj.imagen_firma.png) if obj.imagen_firma_id else None

        self.assertEqual(png_de(bien), PNG)
        self.assertEqual(png_de(vieja), PNG)  # sin huella guardada (firma anterior a #34): se copia tal cual
        self.assertIsNone(png_de(perdida))
        self.assertIsNone(png_de(alterada))
        self.assertEqual(png_de(rec), PNG)
        self.assertEqual(apps.get_model("auditoria", "ImagenFirma").objects.count(), 3)

        # Adelante quita el archivo; atrás lo recrea vacío aunque haya filas; los enlaces no se pierden
        self.migrar_a_la_ultima()
        self.assertEqual(Autorizacion.objects.filter(imagen_firma__isnull=False).count(), 2)
        self.assertEqual(bytes(Recepcion.objects.get().imagen_firma.png), PNG)
        self.migrar(self.ANTES)
        self.migrar_a_la_ultima()
        self.assertEqual(Autorizacion.objects.filter(imagen_firma__isnull=False).count(), 2)
        self.assertEqual(len(archivos(self.media)), 4)  # el disco no se toca
