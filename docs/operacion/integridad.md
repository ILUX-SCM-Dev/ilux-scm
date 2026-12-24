# Comprobar que las firmas están completas

Desde el #156 la imagen de cada firma vive en la base de datos, no en el disco del servidor. Este comando dice si alguna quedó sin su imagen o si alguna cambió. **Solo lee:** no toca la base ni los archivos.

```bash
cd backend
python manage.py diagnosticar_firmas
python manage.py diagnosticar_firmas --carpeta /ruta/a/los/archivos   # si los archivos anteriores están en otra parte
```

Córrelo después de restaurar un respaldo y después de migrar una base que venía de antes del #156.

| Lo que dice | Qué significa | Qué hacer |
|---|---|---|
| Con su imagen, y la huella coincide | Está bien | Nada |
| **ALTERADA:** la imagen no es la que se firmó | La huella no coincide con la que se guardó al firmar. El comando termina en error | Comparar con la huella de la bitácora y avisar al equipo. No corregir a mano |
| Sin imagen en la base, pero el archivo original sigue en la carpeta | La migración no la copió | Guardar una copia de ese archivo y avisar al equipo |
| Sin imagen: el archivo original no está | La imagen se perdió antes de migrar | Quién firmó, cuándo y la huella siguen guardados. El documento dice «imagen de la firma no disponible» |
| Sin imagen: no hay carpeta de archivos | No hay dónde buscar. Es lo normal en App Platform, donde el disco se borra en cada despliegue | Repetirlo con `--carpeta` donde estén los archivos |
| Sin imagen ni huella | Firma tan antigua que no guardó su huella | No se puede recuperar |

No revisa las firmas del prototipo (`remisiones.Firma`), que quedaron para la fase 2.
