"""Escribir filas en Excel sin que un texto se convierta en fórmula (AUD-04).

openpyxl toma como fórmula cualquier texto que empiece por "=". Un nombre de material, proyecto o cliente escrito
por una persona (o importado) no debe ejecutarse al abrir el Excel: se guarda como texto literal. Números, fechas y
booleanos conservan su tipo.
"""


def agregar_fila(ws, valores):
    ws.append(valores)
    for celda in ws[ws.max_row]:
        if isinstance(celda.value, str) and celda.data_type == "f":
            celda.data_type = "s"
