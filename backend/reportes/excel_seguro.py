"""Escribir filas en Excel sin que un texto se convierta en fórmula (AUD-04).

openpyxl toma como fórmula cualquier texto que empiece por "=". Un nombre de material, proyecto o cliente escrito
por una persona (o importado) no debe ejecutarse al abrir el Excel: se guarda como texto literal. Números, fechas y
booleanos conservan su tipo.

La celda se arma antes de agregarla. Buscarla después con `ws[ws.max_row]` recorre toda la hoja en cada fila: con
25.000 filas eran minutos (AUD-57).
"""

from openpyxl.cell import Cell


def _literal(ws, valor):
    if not (isinstance(valor, str) and valor.startswith("=")):
        return valor
    celda = Cell(ws, row=1, column=1, value=valor)  # append() le pone su fila y su columna
    celda.data_type = "s"
    return celda


def agregar_fila(ws, valores):
    ws.append([_literal(ws, v) for v in valores])
