"""Cuentas por pagar contra la base local (transacción revertida): contrato público, API, cronograma, exportación."""

import uuid
import io
import itertools
from datetime import date
from decimal import Decimal
from urllib.parse import quote

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from app.modules.cuentas_por_pagar import public as cxp
from app.modules.cuentas_por_pagar.domain import exceptions as errores

def _identificacion_unica() -> str:
    """Identificación de 13 dígitos única por prueba: la base puede tener proveedores o clientes de datos previos."""
    return "9" + str(uuid.uuid4().int % 10**12).zfill(12)


pytestmark = pytest.mark.integracion

_secuencia = itertools.count(1)
FECHA_EMISION = date(2026, 1, 10)
FECHA_BASE = date(2026, 1, 31)  # cuotas mensuales vencidas al día de hoy


def _sesion(db):
    """Una sola sesión por prueba. Varias sesiones abiertas se cierran en desorden y rompen los SAVEPOINT del harness."""
    if not hasattr(db, "_sesion_cxp"):
        db._sesion_cxp = db.sesion()
    return db._sesion_cxp


def _proveedor(db, tenant, nombre="ACME S.A."):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO proveedores (empresa_id, punto_emision_id, identificacion, tipo_persona, nombres, "
        "razon_social, activo, origin, creado_en) "
        "VALUES (:e, :p, :i, 'PERSONA_JURIDICA', :n, :n, true, 'system1', now()) RETURNING id",
        {"e": tenant.empresa_id, "p": tenant.punto_emision_id, "i": _identificacion_unica(), "n": nombre},
    )


def _compra(db, tenant, proveedor_id, total="300.00"):
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO compras (empresa_id, punto_emision_id, numero_documento, proveedor_id, usuario_id, "
        "fecha_emision, total, estado, creado_en) "
        "VALUES (:e, :p, :num, :pr, :u, :f, :t, 'PROCESADA', now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "num": f"001-001-{n:09d}",
            "pr": proveedor_id,
            "u": tenant.usuario_id,
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def _cronograma(db, tenant, total="300.00", cuotas=3):
    """Compra + proveedor + cuotas mensuales. Devuelve (proveedor_id, compra_id)."""
    proveedor = _proveedor(db, tenant)
    return proveedor, _cronograma_en(db, tenant, proveedor, total, cuotas)


def _listar_todo(cliente, proveedor_id, size=2):
    """Recorre todas las páginas del listado de un proveedor. Devuelve (filas, total)."""
    filas, pagina, total = [], 1, None
    while True:
        datos = cliente.get(f"/cuentas-por-pagar?proveedor_id={proveedor_id}&size={size}&page={pagina}").json()
        filas.extend(datos["data"])
        total = datos["total"]
        if pagina >= datos["pages"]:
            return filas, total, datos
        pagina += 1


def test_401_sin_token(cliente):
    assert cliente.sin_token().get("/cuentas-por-pagar").status_code == 401
    assert cliente.sin_token().get("/cuentas-por-pagar/auditoria").status_code == 401


def test_crear_cuotas_cronograma_e_idempotencia(db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    cuotas = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    assert [c.numero_cuota for c in cuotas] == [1, 2, 3]
    assert [c.monto for c in cuotas] == [Decimal("100.00")] * 3
    assert sum(c.monto for c in cuotas) == Decimal("300.00")
    assert [c.fecha_vencimiento for c in cuotas] == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]
    assert all(c.saldo == c.monto and c.estado == "PENDIENTE" for c in cuotas)

    otra_vez = db.run(
        cxp.crear_cuotas(
            _sesion(db),
            tenants.a,
            proveedor_id=proveedor,
            tipo_documento="COM",
            documento_id=compra,
            total=Decimal("300.00"),
            fecha_emision=FECHA_EMISION,
            fecha_base=FECHA_BASE,
            cuotas=3,
            periodicidad="MENSUAL",
        )
    )
    assert [c.id for c in otra_vez] == [c.id for c in cuotas]
    assert db.fila("SELECT count(*) FROM cuentas_por_pagar WHERE compra_id = :c", {"c": compra}) == 3


def test_crear_cuotas_rechaza_compra_y_proveedor_ajenos(db, tenants):
    proveedor = _proveedor(db, tenants.b)
    compra_b = _compra(db, tenants.b, proveedor)
    with pytest.raises(errores.DocumentoNoEncontrado):
        db.run(
            cxp.crear_cuotas(
                _sesion(db), tenants.a, proveedor_id=proveedor, tipo_documento="COM", documento_id=compra_b,
                total=Decimal("10"), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=1,
                periodicidad="MENSUAL",
            )
        )
    proveedor_a = _proveedor(db, tenants.a)
    compra_a = _compra(db, tenants.a, proveedor_a)
    with pytest.raises(errores.ProveedorNoEncontrado):
        db.run(
            cxp.crear_cuotas(
                _sesion(db), tenants.a, proveedor_id=proveedor, tipo_documento="COM", documento_id=compra_a,
                total=Decimal("10"), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=1,
                periodicidad="MENSUAL",
            )
        )


def test_abonar_y_devolver_actualizan_saldo_y_estado(db, tenants):
    _, compra = _cronograma(db, tenants.a)
    uno, dos, _ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    db.run(cxp.abonar(_sesion(db), tenants.a, [(uno.id, Decimal("100")), (dos.id, Decimal("40"))]))
    cuotas = {c.id: c for c in db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))}
    assert (cuotas[uno.id].saldo, cuotas[uno.id].estado) == (Decimal("0.00"), "PAGADA")
    assert (cuotas[dos.id].saldo, cuotas[dos.id].estado) == (Decimal("60.00"), "PARCIAL")
    assert cuotas[dos.id].pagado == Decimal("40.00")

    with pytest.raises(errores.AbonoInvalido):
        db.run(cxp.abonar(_sesion(db), tenants.a, [(dos.id, Decimal("61"))]))

    db.run(cxp.devolver_abono(_sesion(db), tenants.a, [(dos.id, Decimal("40"))]))
    cuotas = {c.id: c for c in db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))}
    assert (cuotas[dos.id].saldo, cuotas[dos.id].estado) == (Decimal("100.00"), "PENDIENTE")
    with pytest.raises(errores.DevolucionInvalida):
        db.run(cxp.devolver_abono(_sesion(db), tenants.a, [(dos.id, Decimal("0.01"))]))


def test_anular_con_abonos_da_409_y_sin_abonos_anula(db, tenants):
    _, compra = _cronograma(db, tenants.a)
    primera, *_ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    db.run(cxp.abonar(_sesion(db), tenants.a, [(primera.id, Decimal("10"))]))
    assert db.run(cxp.tiene_abonos(_sesion(db), tenants.a, "COM", compra)) is True
    with pytest.raises(errores.TieneAbonos):
        db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra))

    db.run(cxp.devolver_abono(_sesion(db), tenants.a, [(primera.id, Decimal("10"))]))
    assert db.run(cxp.tiene_abonos(_sesion(db), tenants.a, "COM", compra)) is False
    assert db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra)) == 3
    anuladas = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    assert all(c.estado == "ANULADA" and c.saldo == Decimal("0") for c in anuladas)
    assert db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra)) == 0


def test_bloquear_cuotas_orden_numero_documento_y_aislamiento(db, tenants):
    _, compra = _cronograma(db, tenants.a)
    ids = [c.id for c in db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))]
    bloqueadas = db.run(cxp.bloquear_cuotas(_sesion(db), tenants.a, list(reversed(ids))))
    assert [b.id for b in bloqueadas] == sorted(ids)
    assert all(b.tipo_documento == "COM" and b.documento_id == compra for b in bloqueadas)
    assert bloqueadas[0].numero_documento and bloqueadas[0].numero_cuota == 1
    with pytest.raises(errores.CuotaNoEncontrada):
        db.run(cxp.bloquear_cuotas(_sesion(db), tenants.b, ids[:1]))


def test_totales_saldos_y_subconsulta(db, tenants):
    _, compra = _cronograma(db, tenants.a)
    primera, *_ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    db.run(cxp.abonar(_sesion(db), tenants.a, [(primera.id, Decimal("25"))]))
    otro = db.run(cxp.totales_por_documento(_sesion(db), tenants.a, "COM", [compra, 999999]))
    assert otro[compra] == (Decimal("25.00"), Decimal("275.00"))
    assert otro[999999] == (Decimal("0"), Decimal("0"))

    subconsulta = cxp.subconsulta_saldos("COM")
    sesion = _sesion(db)
    filas = db.run(
        sesion.execute(select(subconsulta.c.documento_id, subconsulta.c.pagado, subconsulta.c.saldo).where(
            subconsulta.c.documento_id == compra))
    ).all()
    assert [tuple(f) for f in filas] == [(compra, Decimal("25.00"), Decimal("275.00"))]


def test_cuotas_pendientes_excluye_anuladas(db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra))
    assert db.run(cxp.cuotas_pendientes_proveedor(_sesion(db), tenants.a, proveedor)) == []
    otra_proveedor, otra_compra = _cronograma(db, tenants.a, cuotas=2, total="50.00")
    pendientes = db.run(cxp.cuotas_pendientes_proveedor(_sesion(db), tenants.a, otra_proveedor))
    assert [p.numero_cuota for p in pendientes] == [1, 2]
    assert all(p.tipo_documento == "COM" and p.documento_id == otra_compra for p in pendientes)


def _nota(db, tenant, proveedor_id, total="90.00"):
    """Nota de venta en compras real (la FK de cuentas_por_pagar la exige desde la fase 7)."""
    n = next(_secuencia)
    return db.fila(
        "INSERT INTO notas_venta_compra (empresa_id, punto_emision_id, numero_nota, proveedor_id, usuario_id, "
        "fecha_emision, total, estado, creado_en) "
        "VALUES (:e, :p, :num, :pr, :u, :f, :t, 'PROCESADA', now()) RETURNING id",
        {
            "e": tenant.empresa_id,
            "p": tenant.punto_emision_id,
            "num": f"001-001-{n:09d}",
            "pr": proveedor_id,
            "u": tenant.usuario_id,
            "f": FECHA_EMISION,
            "t": Decimal(total),
        },
    )


def test_nota_venta_compra_no_falla(db, tenants):
    proveedor = _proveedor(db, tenants.a)
    nota = _nota(db, tenants.a, proveedor)
    creadas = db.run(
        cxp.crear_cuotas(
            _sesion(db), tenants.a, proveedor_id=proveedor, tipo_documento="NVC", documento_id=nota,
            total=Decimal("90"), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=2,
            periodicidad="SEMANAL",
        )
    )
    assert len(creadas) == 2
    assert [c.numero_cuota for c in db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "NVC", nota))] == [1, 2]


def test_listado_totales_cuadran_con_paginacion(cliente, db, tenants):
    proveedor, compra = _cronograma(db, tenants.a, total="300.00")
    _cronograma_en(db, tenants.a, proveedor, total="90.00", cuotas=2)
    filas, total, datos = _listar_todo(cliente, proveedor, size=2)
    assert total == 5 and datos["pages"] == 3
    suma_monto = sum(Decimal(f["monto"]) for f in filas)
    assert suma_monto == Decimal("390.00")
    assert Decimal(datos["totales"]["cuota"]) == suma_monto
    assert Decimal(datos["totales"]["retencion"]) == Decimal("0.00")
    assert Decimal(datos["totales"]["saldo"]) == sum(Decimal(f["saldo"]) for f in filas)
    assert Decimal(datos["totales"]["pendiente"]) == sum(Decimal(f["pendiente"]) for f in filas)


def _cronograma_en(db, tenant, proveedor, total, cuotas):
    compra = _compra(db, tenant, proveedor, total)
    db.run(
        cxp.crear_cuotas(
            _sesion(db), tenant, proveedor_id=proveedor, tipo_documento="COM", documento_id=compra,
            total=Decimal(total), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=cuotas,
            periodicidad="MENSUAL",
        )
    )
    return compra


def test_filtros_rapidos_y_avanzados(cliente, db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    base = f"/cuentas-por-pagar?proveedor_id={proveedor}"
    assert cliente.get(base + "&estado=VENCIDA").json()["total"] == 3
    assert cliente.get(base + "&cartera=MAS_90").json()["total"] == 3
    assert cliente.get(base + "&cartera=POR_VENCER").json()["total"] == 0
    assert cliente.get(base + "&solo_vencidas=true").json()["total"] == 3
    assert cliente.get(base + "&tipo_documento=NVC").json()["total"] == 0
    assert cliente.get(base + "&vence_desde=2026-02-01&vence_hasta=2026-02-28").json()["total"] == 1
    assert cliente.get(base + "&search=ACME").json()["total"] == 3

    filtro = quote('[{"field":"monto","op":"gte","value":"100"}]')
    assert cliente.get(f"{base}&filters={filtro}").json()["total"] == 3
    campo_no_permitido = quote('[{"field":"campo_inexistente","op":"eq","value":"x"}]')
    assert cliente.get(f"{base}&filters={campo_no_permitido}").status_code == 400
    operador_no_valido = quote('[{"field":"monto","op":"contains","value":"x"}]')
    assert cliente.get(f"{base}&filters={operador_no_valido}").status_code == 400

    orden = cliente.get(base + "&sort=-fecha_vencimiento").json()["data"]
    assert [f["numero_cuota"] for f in orden] == [3, 2, 1]


def test_anuladas_excluidas_por_defecto(cliente, db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra))
    base = f"/cuentas-por-pagar?proveedor_id={proveedor}"
    assert cliente.get(base).json()["total"] == 0
    anuladas = cliente.get(base + "&estado=ANULADA").json()
    assert anuladas["total"] == 3
    assert all(f["estado"] == "ANULADA" and f["saldo"] == "0.00" for f in anuladas["data"])


def test_aislamiento_de_tenant(cliente, db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    otro = cliente.con(tenants.b)
    assert otro.get(f"/cuentas-por-pagar?proveedor_id={proveedor}").json()["total"] == 0
    assert otro.get(f"/cuentas-por-pagar/documentos/COM/{compra}").status_code == 404
    assert otro.get(f"/cuentas-por-pagar/documentos/COM/{compra}/cambios").status_code == 404
    cuota = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))[0]
    assert otro.put(
        f"/cuentas-por-pagar/documentos/COM/{compra}/cronograma", json={"cuota_id": cuota.id, "monto": "150"}
    ).status_code == 404


def test_documento_detalle_pagos_vacios_y_auditoria(cliente, db, tenants):
    proveedor, compra = _cronograma(db, tenants.a)
    detalle = cliente.get(f"/cuentas-por-pagar/documentos/COM/{compra}").json()
    assert detalle["cabecera"]["numero_documento"].startswith("001-001-")
    assert detalle["cabecera"]["proveedor"]["id"] == proveedor
    assert detalle["kpis"]["cuotas"] == 3
    assert detalle["kpis"]["estado_cartera"] == "VENCIDA"
    assert detalle["pagos_aplicados"] == []
    assert len(detalle["cuotas"]) == 3 and detalle["editable"] is True
    assert all(a["creado_por"] for a in detalle["auditoria"])
    assert cliente.get(f"/cuentas-por-pagar/documentos/COM/{compra}/cambios").json()["total"] == 0
    assert cliente.get("/cuentas-por-pagar/documentos/NVC/777").status_code == 404
    auditoria = cliente.get("/cuentas-por-pagar/auditoria?size=5").json()
    assert auditoria["total"] >= 3 and "creado_en" in auditoria["data"][0]


def test_cronograma_cascada_de_monto_y_historial(cliente, db, tenants):
    _, compra = _cronograma(db, tenants.a)
    primera, segunda, tercera = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    ruta = f"/cuentas-por-pagar/documentos/COM/{compra}/cronograma"
    respuesta = cliente.put(ruta, json={"cuota_id": primera.id, "monto": "150"})
    assert respuesta.status_code == 200, respuesta.text
    cuotas = respuesta.json()["cuotas"]
    assert [c["monto"] for c in cuotas] == ["150.00", "75.00", "75.00"]
    assert sum(Decimal(c["monto"]) for c in cuotas) == Decimal("300.00")

    historial = cliente.get(f"/cuentas-por-pagar/documentos/COM/{compra}/cambios?size=50").json()
    assert historial["total"] == 3 and all(h["campo"] == "monto" for h in historial["data"])

    respuesta = cliente.put(ruta, json={"cuota_id": segunda.id, "fecha_vencimiento": "2026-03-15"})
    assert respuesta.status_code == 200, respuesta.text
    fechas = [c["fecha_vencimiento"] for c in respuesta.json()["cuotas"]]
    assert fechas == ["2026-01-31", "2026-03-15", "2026-04-15"]
    assert cliente.get(f"/cuentas-por-pagar/documentos/COM/{compra}/cambios?size=50").json()["total"] == 5

    assert cliente.put(ruta, json={"cuota_id": primera.id}).status_code == 422
    assert cliente.put(ruta, json={"cuota_id": 999999999, "monto": "10"}).status_code == 404


def test_cronograma_no_cambia_cuota_pagada(cliente, db, tenants):
    _, compra = _cronograma(db, tenants.a)
    primera, *_ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    db.run(cxp.abonar(_sesion(db), tenants.a, [(primera.id, Decimal("100"))]))
    respuesta = cliente.put(
        f"/cuentas-por-pagar/documentos/COM/{compra}/cronograma", json={"cuota_id": primera.id, "monto": "120"}
    )
    assert respuesta.status_code == 409


def test_cronograma_no_edita_documento_anulado(cliente, db, tenants):
    _, compra = _cronograma(db, tenants.a)
    primera, *_ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra))
    respuesta = cliente.put(
        f"/cuentas-por-pagar/documentos/COM/{compra}/cronograma", json={"cuota_id": primera.id, "monto": "120"}
    )
    assert respuesta.status_code == 409


def test_exportacion_xlsx_con_totales(cliente, db, tenants):
    proveedor, _ = _cronograma(db, tenants.a)
    respuesta = cliente.get(f"/cuentas-por-pagar/exportar?formato=xlsx&proveedor_id={proveedor}")
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("application/vnd.openxmlformats")
    hoja = load_workbook(io.BytesIO(respuesta.content)).active
    textos = [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "CUENTAS POR PAGAR" in textos and "NOMBRE" in textos and "$ SALDO" in textos
    fila_total = next(f for f in hoja.iter_rows() if any(c.value == "TOTALES" for c in f))
    valores = [c.value for c in fila_total if isinstance(c.value, (int, float))]
    assert 300.0 in valores


def test_exportacion_pdf(cliente, db, tenants):
    proveedor, _ = _cronograma(db, tenants.a)
    respuesta = cliente.get(f"/cuentas-por-pagar/exportar?formato=pdf&proveedor_id={proveedor}")
    assert respuesta.status_code == 200
    assert respuesta.content.startswith(b"%PDF")
    assert cliente.get("/cuentas-por-pagar/exportar?formato=csv").status_code == 422


def _crear_con_retencion(db, tenant, total, cuotas, retencion):
    proveedor = _proveedor(db, tenant)
    compra = _compra(db, tenant, proveedor, total)
    creadas = db.run(
        cxp.crear_cuotas(
            _sesion(db), tenant, proveedor_id=proveedor, tipo_documento="COM", documento_id=compra,
            total=Decimal(total), fecha_emision=FECHA_EMISION, fecha_base=FECHA_BASE, cuotas=cuotas,
            periodicidad="MENSUAL", retencion=Decimal(retencion),
        )
    )
    return proveedor, compra, creadas


def test_retencion_se_resta_del_saldo_y_se_reparte_en_orden(cliente, db, tenants):
    proveedor, compra, creadas = _crear_con_retencion(db, tenants.a, "1150.00", 3, "20.00")
    assert [c.monto for c in creadas] == [Decimal("383.33"), Decimal("383.33"), Decimal("383.34")]
    assert [c.retencion for c in creadas] == [Decimal("20.00"), Decimal("0.00"), Decimal("0.00")]
    assert [c.saldo for c in creadas] == [Decimal("363.33"), Decimal("383.33"), Decimal("383.34")]
    assert [c.pagado for c in creadas] == [Decimal("0.00")] * 3
    assert [c.estado for c in creadas] == ["PENDIENTE"] * 3
    assert db.run(cxp.totales_por_documento(_sesion(db), tenants.a, "COM", [compra]))[compra] == (
        Decimal("0.00"),
        Decimal("1130.00"),
    )

    uno, *_ = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    with pytest.raises(errores.AbonoInvalido):
        db.run(cxp.abonar(_sesion(db), tenants.a, [(uno.id, Decimal("363.34"))]))
    db.run(cxp.abonar(_sesion(db), tenants.a, [(uno.id, Decimal("363.33"))]))
    cuota_uno = next(c for c in db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra)) if c.id == uno.id)
    assert (cuota_uno.saldo, cuota_uno.estado, cuota_uno.pagado, cuota_uno.retencion) == (
        Decimal("0.00"), "PAGADA", Decimal("363.33"), Decimal("20.00"),
    )

    listado = cliente.get(f"/cuentas-por-pagar?proveedor_id={proveedor}").json()
    assert Decimal(listado["totales"]["retencion"]) == Decimal("20.00")
    assert Decimal(listado["totales"]["pagado"]) == Decimal("363.33")
    assert Decimal(listado["totales"]["saldo"]) == Decimal("766.67")
    fila_uno = next(f for f in listado["data"] if f["id"] == uno.id)
    assert fila_uno["retencion"] == "20.00" and fila_uno["pagado"] == "363.33"


def test_retencion_mayor_que_la_cuota_1_desborda_a_la_2(db, tenants):
    _, compra, creadas = _crear_con_retencion(db, tenants.a, "1150.00", 3, "400.00")
    assert [c.retencion for c in creadas] == [Decimal("383.33"), Decimal("16.67"), Decimal("0.00")]
    assert [c.saldo for c in creadas] == [Decimal("0.00"), Decimal("366.66"), Decimal("383.34")]
    assert [c.estado for c in creadas] == ["PAGADA", "PENDIENTE", "PENDIENTE"]
    assert db.run(cxp.totales_por_documento(_sesion(db), tenants.a, "COM", [compra]))[compra] == (
        Decimal("0.00"),
        Decimal("750.00"),
    )


def test_retencion_igual_al_total_nace_pagada(db, tenants):
    _, _, creadas = _crear_con_retencion(db, tenants.a, "300.00", 1, "300.00")
    assert (creadas[0].retencion, creadas[0].saldo, creadas[0].estado) == (Decimal("300.00"), Decimal("0.00"), "PAGADA")


def test_anular_cuotas_con_retencion_conserva_la_retencion(db, tenants):
    _, compra, _ = _crear_con_retencion(db, tenants.a, "1150.00", 3, "20.00")
    assert db.run(cxp.anular_cuotas(_sesion(db), tenants.a, "COM", compra)) == 3
    anuladas = db.run(cxp.listar_cuotas(_sesion(db), tenants.a, "COM", compra))
    assert [(c.estado, c.saldo, c.retencion, c.pagado) for c in anuladas] == [
        ("ANULADA", Decimal("0"), Decimal("20.00"), Decimal("0")),
        ("ANULADA", Decimal("0"), Decimal("0.00"), Decimal("0")),
        ("ANULADA", Decimal("0"), Decimal("0.00"), Decimal("0")),
    ]


def test_editar_monto_de_cuota_con_retencion_respeta_la_retencion(cliente, db, tenants):
    _, compra, creadas = _crear_con_retencion(db, tenants.a, "1150.00", 3, "20.00")
    uno = creadas[0]
    url = f"/cuentas-por-pagar/documentos/COM/{compra}/cronograma"
    r = cliente.put(url, json={"cuota_id": uno.id, "monto": "10.00"})
    assert r.status_code == 400, r.text

    r = cliente.put(url, json={"cuota_id": uno.id, "monto": "25.00"})
    assert r.status_code == 200, r.text
    fila = db.filas(
        "SELECT monto, retencion, saldo, estado FROM cuentas_por_pagar WHERE compra_id = :c ORDER BY numero_cuota",
        {"c": compra},
    )
    assert (fila[0][0], fila[0][1], fila[0][2], fila[0][3]) == (
        Decimal("25.00"), Decimal("20.00"), Decimal("5.00"), "PENDIENTE",
    )
    assert sum(f[0] for f in fila) == Decimal("1150.00")

