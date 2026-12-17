"""Cuentas por cobrar contra la base local (transacción revertida): contrato público, API, cronograma, anteriores."""

import uuid
import itertools
from datetime import date
from decimal import Decimal
from urllib.parse import quote

import pytest

from app.modules.cuentas_por_cobrar import public as cxc
from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar.application.use_cases.anteriores import (
    GenerarCuentasAnteriores,
    VistaPreviaCuentasAnteriores,
)
from app.modules.cuentas_por_cobrar.domain import exceptions as errores
from app.modules.cuentas_por_cobrar.infrastructure.persistence.repositories import (
    SqlAlchemyCuentasPorCobrarRepositorio,
    SqlAlchemyUnidadDeTrabajo,
)
from app.shared.infrastructure.reloj import ahora

def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores o clientes de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


pytestmark = pytest.mark.integracion

_secuencia = itertools.count(1)
FECHA_EMISION = date(2026, 1, 10)
FECHA_BASE = date(2026, 1, 31)


def _sesion(db):
    """Una sola sesión por prueba (varias sesiones rompen los SAVEPOINT del harness)."""
    if not hasattr(db, "_sesion_cxc"):
        db._sesion_cxc = db.sesion()
    return db._sesion_cxc


def _tenant(t) -> ContextoTenant:
    return ContextoTenant(empresa_id=t.empresa_id, punto_emision_id=t.punto_emision_id, usuario_id=t.usuario_id)


def _cliente(db, tenant, nombre="CLIENTE CXC"):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO clientes (empresa_id, punto_emision_id, identificacion, tipo_cliente, nombres, razon_social, "
        "direcciones, telefonos, correos, activo, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', :n, :n, '[]', '[]', '[]', true, now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": _identificacion_unica(), "n": nombre},
    )


def _factura(db, tenant, cliente_id, total="300.00", estado="AUTORIZADA", fecha_pago=None, tipo_credito_id=None):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO facturas (empresa_id, punto_emision_id, usuario_id, cliente_id, numero, tipo_receptor, estado, "
        "fecha_emision, fecha_pago, total, tipo_credito_id, creado_en) "
        "VALUES (:e, :p, :u, :c, :num, :tr, :est, :f, :fp, :t, :tc, now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "u": tenant.usuario_id,
            "c": cliente_id,
            "num": f"001-001-{n:09d}",
            "tr": "cliente" if cliente_id else "consumidor_final",
            "est": estado,
            "f": FECHA_EMISION,
            "fp": fecha_pago,
            "t": Decimal(total),
            "tc": tipo_credito_id,
        },
    )


def _tipo_credito(db, tenant, cuotas=3, periodicidad="MENSUAL", nombre=None):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO tipos_credito (empresa_id, punto_emision_id, nombre, cuotas, periodicidad, aplica_venta, "
        "aplica_compra, activo) VALUES (:e, :p, :n, :c, :per, true, true, true) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "n": nombre or f"CREDITO {n}", "c": cuotas, "per": periodicidad},
    )


def _cuotas(db, tenant, factura_id, total="300.00", cuotas=3, periodicidad="MENSUAL", fecha_base=FECHA_BASE):
    return db.run(
        cxc.crear_cuotas(
            _sesion(db),
            tenant,
            factura_id=factura_id,
            total=Decimal(total),
            fecha_emision=FECHA_EMISION,
            fecha_base=fecha_base,
            cuotas=cuotas,
            periodicidad=periodicidad,
        )
    )


def _listar_todo(cliente, size=2, extra=""):
    filas, pagina, total = [], 1, None
    while True:
        datos = cliente.get(f"/cuentas-por-cobrar?size={size}&page={pagina}{extra}").json()
        filas.extend(datos["data"])
        total = datos["total"]
        if pagina >= datos["pages"]:
            return filas, total, datos
        pagina += 1


def test_401_sin_token(cliente):
    assert cliente.sin_token().get("/cuentas-por-cobrar").status_code == 401
    assert cliente.sin_token().get("/cuentas-por-cobrar/auditoria").status_code == 401


def test_crear_cuotas_tres_meses_idempotente_y_con_numero_recibo(db, tenants):
    t = tenants.b
    cliente_id = _cliente(db, t)
    factura = _factura(db, t, cliente_id)
    primeras = _cuotas(db, t, factura)
    segundas = _cuotas(db, t, factura)
    assert len(primeras) == 3
    assert [c.id for c in primeras] == [c.id for c in segundas]
    assert sum(c.monto for c in primeras) == Decimal("300.00")
    assert [c.fecha_vencimiento for c in primeras] == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]
    assert all(c.estado == "PENDIENTE" and c.saldo == c.monto and c.pagado == Decimal("0.00") for c in primeras)
    numero = db.fila("SELECT numero_recibo FROM cuentas_por_cobrar WHERE factura_id = :f LIMIT 1", {"f": factura})
    assert numero is not None and numero.startswith("001-001-")
    assert db.fila("SELECT cuentas_cobrar_generadas_en FROM facturas WHERE id = :f", {"f": factura}) is not None


def test_consumidor_final_no_tiene_cuentas_por_cobrar(db, tenants):
    t = tenants.b
    factura = _factura(db, t, None)
    with pytest.raises(errores.DocumentoNoEncontrado):
        _cuotas(db, t, factura)


def test_contado_sin_tipo_es_una_cuota(db, tenants):
    t = tenants.b
    factura = _factura(db, t, _cliente(db, t), total="80.00")
    cuotas = db.run(
        cxc.crear_cuotas(
            _sesion(db), t, factura_id=factura, total=Decimal("80.00"), fecha_emision=FECHA_EMISION,
            fecha_base=FECHA_EMISION, cuotas=1, periodicidad="MENSUAL",
        )
    )
    assert len(cuotas) == 1 and cuotas[0].fecha_vencimiento == FECHA_EMISION


def test_listado_totales_cuadran_con_paginacion(cliente, db, tenants):
    t = tenants.b
    for total in ("300.00", "120.00"):
        factura = _factura(db, t, _cliente(db, t), total=total)
        _cuotas(db, t, factura, total=total, cuotas=3 if total == "300.00" else 2)
    filas, total_filas, datos = _listar_todo(cliente.con(t), size=2)
    assert total_filas == 5 == len(filas)
    assert datos["totales"]["cuota"] == "420.00"
    assert datos["totales"]["saldo"] == "420.00"
    assert datos["totales"]["retencion"] == "0.00"
    assert all(f["retencion"] == "0.00" for f in filas)


def test_filtro_no_permitido_da_400(cliente, db, tenants):
    t = tenants.b
    _cuotas(db, t, _factura(db, t, _cliente(db, t)))
    base = "/cuentas-por-cobrar?page=1&size=10"
    campo_no_permitido = quote('[{"field":"retencion","op":"gte","value":"1"}]')
    campo_inexistente = quote('[{"field":"campo_inexistente","op":"eq","value":"x"}]')
    operador_no_valido = quote('[{"field":"monto","op":"contains","value":"x"}]')
    assert cliente.con(t).get(f"{base}&filters={campo_no_permitido}").status_code == 400
    assert cliente.con(t).get(f"{base}&filters={campo_inexistente}").status_code == 400
    assert cliente.con(t).get(f"{base}&filters={operador_no_valido}").status_code == 400
    valido = quote('[{"field":"monto","op":"gte","value":"100"}]')
    assert cliente.con(t).get(f"{base}&filters={valido}").json()["total"] == 3


def test_aislamiento_empresa_y_punto(cliente, db, tenants):
    factura = _factura(db, tenants.b, _cliente(db, tenants.b))
    cuotas = _cuotas(db, tenants.b, factura)
    assert cliente.con(tenants.a).get(f"/cuentas-por-cobrar/documentos/FAC/{factura}").status_code == 404
    assert cliente.con(tenants.a).put(
        f"/cuentas-por-cobrar/documentos/FAC/{factura}/cronograma",
        json={"cuota_id": cuotas[0].id, "monto": "150.00"},
    ).status_code == 404
    filas, _, _ = _listar_todo(cliente.con(tenants.a), size=50)
    assert all(f["documento_id"] != factura for f in filas)


def test_detalle_documento_tiene_secciones_y_cobros_vacios(cliente, db, tenants):
    t = tenants.b
    factura = _factura(db, t, _cliente(db, t))
    _cuotas(db, t, factura)
    datos = cliente.con(t).get(f"/cuentas-por-cobrar/documentos/FAC/{factura}").json()
    assert datos["kpis"]["cuotas"] == 3
    assert datos["kpis"]["saldo"] == "300.00"
    assert datos["cobros_aplicados"] == []
    assert datos["editable"] is True
    assert len(datos["cuotas"]) == 3


def test_cronograma_cascada_de_monto_y_historial(cliente, db, tenants):
    t = tenants.b
    factura = _factura(db, t, _cliente(db, t))
    cuotas = _cuotas(db, t, factura)
    respuesta = cliente.con(t).put(
        f"/cuentas-por-cobrar/documentos/FAC/{factura}/cronograma",
        json={"cuota_id": cuotas[0].id, "monto": "150.00"},
    )
    assert respuesta.status_code == 200
    montos = [c["monto"] for c in respuesta.json()["cuotas"]]
    assert montos == ["150.00", "75.00", "75.00"]
    cambios = cliente.con(t).get(f"/cuentas-por-cobrar/documentos/FAC/{factura}/cambios").json()
    assert cambios["total"] >= 1
    assert any(c["campo"] == "monto" for c in cambios["data"])


def test_cronograma_no_edita_factura_cancelada(cliente, db, tenants):
    t = tenants.b
    factura = _factura(db, t, _cliente(db, t), estado="CANCELADA")
    _cuotas(db, t, factura)
    cuota = db.fila("SELECT id FROM cuentas_por_cobrar WHERE factura_id = :f LIMIT 1", {"f": factura})
    respuesta = cliente.con(t).put(
        f"/cuentas-por-cobrar/documentos/FAC/{factura}/cronograma", json={"cuota_id": cuota, "monto": "10.00"}
    )
    assert respuesta.status_code == 409


def test_anteriores_vista_previa_y_ejecucion_dos_veces_no_duplica(cliente, db, tenants):
    t = tenants.b
    cliente_id = _cliente(db, t)
    _factura(db, t, cliente_id, total="100.00")
    _factura(db, t, cliente_id, total="50.50")
    _factura(db, t, cliente_id, total="10.00", estado="BORRADOR")  # no autorizada: no cuenta
    otra = _factura(db, t, _cliente(db, t), total="7.00")  # otro cliente: no cuenta si se filtra
    assert cliente.con(t).get(f"/cuentas-por-cobrar/anteriores/vista-previa?cliente_id={cliente_id}").json() == {
        "cantidad": 2, "total": "150.50",
    }
    primera = cliente.con(t).post("/cuentas-por-cobrar/anteriores", json={"cliente_id": cliente_id}).json()
    assert primera == {"creadas": 2, "total": "150.50"}
    segunda = cliente.con(t).post("/cuentas-por-cobrar/anteriores", json={"cliente_id": cliente_id}).json()
    assert segunda == {"creadas": 0, "total": "0.00"}
    assert cliente.con(t).get(f"/cuentas-por-cobrar/anteriores/vista-previa?cliente_id={cliente_id}").json()["cantidad"] == 0
    filas = db.filas("SELECT count(*) FROM cuentas_por_cobrar WHERE cliente_id = :c", {"c": cliente_id})
    assert filas[0][0] == 2
    assert db.fila("SELECT count(*) FROM cuentas_por_cobrar WHERE factura_id = :f", {"f": otra}) == 0


def test_anteriores_vista_previa_coincide_con_lo_generado(db, tenants):
    t = tenants.b
    cliente_id = _cliente(db, t)
    _factura(db, t, cliente_id, total="40.00")
    session = _sesion(db)
    repo = SqlAlchemyCuentasPorCobrarRepositorio(session)
    vista = db.run(VistaPreviaCuentasAnteriores(repo).execute(_tenant(t), cliente_id))
    generado = db.run(
        GenerarCuentasAnteriores(repo, SqlAlchemyUnidadDeTrabajo(session), ahora).execute(_tenant(t), cliente_id)
    )
    assert vista.cantidad == generado.creadas == 1
    assert vista.total == generado.total == Decimal("40.00")


def test_exportacion_xlsx_y_pdf(cliente, db, tenants):
    t = tenants.b
    _cuotas(db, t, _factura(db, t, _cliente(db, t)))
    xlsx = cliente.con(t).get("/cuentas-por-cobrar/exportar?formato=xlsx")
    assert xlsx.status_code == 200
    assert "cuentas_por_cobrar.xlsx" in xlsx.headers["content-disposition"]
    pdf = cliente.con(t).get("/cuentas-por-cobrar/exportar?formato=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_auditoria_y_campos_de_creacion(cliente, db, tenants):
    t = tenants.b
    _cuotas(db, t, _factura(db, t, _cliente(db, t)))
    datos = cliente.con(t).get("/cuentas-por-cobrar/auditoria").json()
    assert datos["total"] == 3
    assert all(f["creado_en"] is not None for f in datos["data"])
