from django.test import TestCase


class CabecerasTests(TestCase):
    def test_la_app_lleva_csp_y_permisos(self):
        r = self.client.get("/")
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])
        self.assertIn("camera=(self)", r["Permissions-Policy"])
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")

    def test_el_admin_lleva_csp(self):
        r = self.client.get("/admin/login/")
        self.assertIn("Content-Security-Policy", r)

    def test_la_api_no_se_guarda_en_cache(self):
        r = self.client.get("/api/resumen/")
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r["Cache-Control"], "no-store")
