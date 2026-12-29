"""Perfiles y permisos (§5, #19). La matriz completa está en docs/diseno/03-permisos.md.

Cada usuario tiene UN perfil, que es un grupo de Django creado por migración (cuentas/migrations/0001).
Lo que puede hacer cada perfil vive aquí, en código y con pruebas, no en la tabla de permisos de Django: así la
matriz se lee en un solo lugar y no depende de que alguien marque casillas en el /admin.

Dónde se revisa (las tres capas):
- Capa de servicios: `exigir(user, "accion")` lanza PermissionDenied. Es la regla de verdad.
- API: `permission_classes = [Puede("accion")]`, o `PuedeEscribir("accion")` para "leer todos, escribir algunos".
- Pantalla: /api/auth/yo/ devuelve `permisos`; el front muestra solo lo que está ahí. Es comodidad, no seguridad.
"""

from django.core.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission

OPERATIVO = "OPERATIVO"
ALMACEN = "ALMACEN"
LIDER = "LIDER"
DIRECTOR = "DIRECTOR"
ADMIN = "ADMIN"

# Orden = prioridad si por error alguien quedó en dos grupos (el panel de usuarios, #20, solo deja uno)
PERFILES = {
    ADMIN: "Administrador",
    LIDER: "Líder de servicios",
    DIRECTOR: "Director operativo",
    ALMACEN: "Almacén",
    OPERATIVO: "Operativo / Ingeniería",
}

TODOS_MENOS_OPERATIVO = frozenset({ALMACEN, LIDER, DIRECTOR, ADMIN})

# Acción -> perfiles que la pueden hacer. Las reglas de "solo lo suyo" (el solicitante con su solicitud, la líder
# que no edita administradores) van en la capa de servicios de cada módulo, además de esto.
ACCIONES = {
    # Solicitudes (Fase 2)
    "solicitud.crear": {OPERATIVO},
    "solicitud.ver_todas": {LIDER, DIRECTOR, ADMIN},
    "solicitud.ver_autorizadas": {ALMACEN},
    "solicitud.revisar": {LIDER},  # modificar en revisión, devolver, aprobar revisión, aprobación del cliente
    "solicitud.firmar": {LIDER, DIRECTOR},  # D2. El administrador no firma por otros (Q6)
    "solicitud.ver_firmas": {LIDER, DIRECTOR, ADMIN},  # D1
    "solicitud.cancelar": {LIDER, ADMIN},  # el solicitante cancela la suya antes de autorizar (regla del servicio)
    # Remisiones (Fase 3; el prototipo usa ver, preparar y anular)
    "remision.ver_todas": set(TODOS_MENOS_OPERATIVO),
    "remision.ver_propias": {OPERATIVO},  # las de sus solicitudes y las que recibió, ya generadas y solo lectura
    "remision.preparar": {ALMACEN},  # preparar, generar, despachar, modificar con versión nueva (D7)
    "remision.pendiente_entrega": {ALMACEN, LIDER},  # D29
    "remision.anular": {ALMACEN, LIDER, ADMIN},
    # Recepción (Fase 4)
    "remision.recibir": {OPERATIVO},  # D16: quien escanea con su sesión
    # Autogestión (D19)
    "usuarios.gestionar": {LIDER, ADMIN},  # la líder no crea ni edita Líder ni Administrador (regla del servicio)
    "proyectos.gestionar": {LIDER, ADMIN},  # D21
    "catalogo.gestionar": {LIDER, ADMIN},  # D17, incluye el importador
    "configuracion.gestionar": {ADMIN},
    "consecutivos.fijar": {ADMIN},  # D7: solo hacia adelante
    "exportar.todo": {ADMIN},
    "bitacora.ver": {LIDER, DIRECTOR, ADMIN},
    "reportes.ver": set(TODOS_MENOS_OPERATIVO),  # panel e Excel consolidado
    "tablero.ver": {DIRECTOR},  # D32
    # Solo del prototipo (devoluciones quedan fuera de V1; se quita con #46)
    "herramientas.devolver": {ALMACEN},
}
# No existe "remision.reasignar": la remisión no se asigna a nadie (D16).


def perfil_de(user):
    """Código del perfil del usuario, o None si no tiene. Un superusuario (el equipo) cuenta como ADMIN."""
    if user is None or not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return ADMIN
    nombres = getattr(user, "_perfiles_cache", None)
    if nombres is None:
        nombres = set(user.groups.values_list("name", flat=True))
        user._perfiles_cache = nombres
    return next((p for p in PERFILES if p in nombres), None)


def puede(user, accion):
    if accion not in ACCIONES:
        raise KeyError(f"Acción desconocida: {accion}")
    return perfil_de(user) in ACCIONES[accion]


def exigir(user, accion, mensaje=None):
    """Para la capa de servicios: corta con PermissionDenied (la API lo convierte en 403)."""
    if not puede(user, accion):
        raise PermissionDenied(mensaje or "Tu perfil no tiene permiso para esta acción.")


def permisos_de(user):
    """Lista ordenada de acciones que el usuario puede hacer (la usa el front)."""
    p = perfil_de(user)
    return sorted(a for a, perfiles in ACCIONES.items() if p in perfiles)


def Puede(*acciones):
    """Permiso de DRF: deja pasar si el usuario puede alguna de las acciones."""

    class _Puede(BasePermission):
        message = "Tu perfil no tiene permiso para esta acción."

        def has_permission(self, request, view):
            return any(puede(request.user, a) for a in acciones)

    _Puede.__name__ = f"Puede({', '.join(acciones)})"
    return _Puede


def PuedeEscribir(*acciones):
    """Permiso de DRF: cualquiera con sesión lee; para escribir hay que poder alguna de las acciones."""

    class _PuedeEscribir(BasePermission):
        message = "Tu perfil solo puede consultar esta información."

        def has_permission(self, request, view):
            if not (request.user and request.user.is_authenticated):
                return False
            return request.method in SAFE_METHODS or any(puede(request.user, a) for a in acciones)

    _PuedeEscribir.__name__ = f"PuedeEscribir({', '.join(acciones)})"
    return _PuedeEscribir
