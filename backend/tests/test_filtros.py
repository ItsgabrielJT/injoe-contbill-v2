import pytest
from fastapi import HTTPException
from sqlalchemy import Column, Date, Integer, MetaData, Numeric, String, Table
from sqlalchemy.dialects import postgresql

from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.dependencias import aplicar_filtros, parametro_filtros
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import MAX_CONDICIONES, CondicionFiltro, analizar_filtros
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

METADATA = MetaData()
COMPRAS = Table(
    "compras",
    METADATA,
    Column("id", Integer, primary_key=True),
    Column("proveedor", String),
    Column("estado", String),
    Column("total", Numeric(14, 2)),
    Column("fecha_emision", Date),
)

LISTA = construir_lista_blanca(
    CampoFiltro("proveedor", COMPRAS.c.proveedor, "text"),
    CampoFiltro("estado", COMPRAS.c.estado, "enum", opciones=("PROCESADA", "ANULADA")),
    CampoFiltro("total", COMPRAS.c.total, "number"),
    CampoFiltro("fecha_emision", COMPRAS.c.fecha_emision, "date"),
)


def _condicion(campo, op, valor=None):
    return CondicionFiltro(field=campo, op=op, value=valor)


def test_campo_no_permitido_responde_400():
    with pytest.raises(HTTPException) as error:
        aplicar_filtros([_condicion("secreto", "eq", "X")], LISTA)
    assert error.value.status_code == 400


def test_operador_no_permitido_para_el_tipo_responde_400():
    with pytest.raises(HTTPException) as error:
        aplicar_filtros([_condicion("total", "contains", "5")], LISTA)
    assert error.value.status_code == 400


def test_json_con_operador_inexistente_responde_400():
    with pytest.raises(HTTPException) as error:
        parametro_filtros('[{"field": "proveedor", "op": "drop_table", "value": "x"}]')
    assert error.value.status_code == 400


def test_limite_de_condiciones_y_json_invalido():
    lote = [{"field": "proveedor", "op": "eq", "value": "A"}] * (MAX_CONDICIONES + 1)
    with pytest.raises(ErrorFiltroAvanzado):
        analizar_filtros(str(lote).replace("'", '"'))
    with pytest.raises(ErrorFiltroAvanzado):
        analizar_filtros("[no es json")


def test_valores_se_envian_como_parametros_y_like_escapa_comodines():
    expresion = construir_condiciones([_condicion("proveedor", "contains", "50%_x")], LISTA)[0]
    compilado = expresion.compile(dialect=postgresql.dialect())
    sql = str(compilado)
    assert "50%" not in sql and "_x" not in sql
    valores = [str(v) for v in compilado.params.values()]
    assert any(v == "%50\\%\\_X%" for v in valores)


def test_comienza_y_termina_con_escapan_comodines():
    expresion = construir_condiciones([_condicion("proveedor", "starts_with", "a%")], LISTA)[0]
    valores = [str(v) for v in expresion.compile(dialect=postgresql.dialect()).params.values()]
    assert "A\\%%" in valores


def test_enum_solo_acepta_opciones_de_la_lista_blanca():
    with pytest.raises(HTTPException) as error:
        aplicar_filtros([_condicion("estado", "is", "BORRADO")], LISTA)
    assert error.value.status_code == 400
    assert construir_condiciones([_condicion("estado", "in", ["PROCESADA", "ANULADA"])], LISTA)


def test_texto_con_caracteres_de_control_se_rechaza():
    with pytest.raises(HTTPException) as error:
        aplicar_filtros([_condicion("proveedor", "eq", "AB\x00C")], LISTA)
    assert error.value.status_code == 400


def test_fecha_entre_y_numero_entre_validan_el_orden():
    assert construir_condiciones([_condicion("fecha_emision", "between", ["2026-01-01", "2026-12-31"])], LISTA)
    with pytest.raises(HTTPException):
        aplicar_filtros([_condicion("fecha_emision", "between", ["2026-12-31", "2026-01-01"])], LISTA)
    with pytest.raises(HTTPException):
        aplicar_filtros([_condicion("total", "gt", "1" + "0" * 16)], LISTA)


def test_vacio_y_no_vacio_no_requieren_valor():
    assert construir_condiciones([_condicion("proveedor", "empty")], LISTA)
    assert construir_condiciones([_condicion("total", "not_empty")], LISTA)
