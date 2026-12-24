"""El nombre de una persona en pantallas y documentos."""


def nombre_de(usuario):
    return (usuario.get_full_name() or usuario.username) if usuario else ""


def nombre_al_firmar(guardado, usuario):
    """Para los documentos (AUD-52): el nombre con que se firmó. Las firmas anteriores a que se guardara no lo tienen:
    va el de hoy y se dice, no se inventa el pasado."""
    return guardado or f"{nombre_de(usuario)} (nombre actual)"
