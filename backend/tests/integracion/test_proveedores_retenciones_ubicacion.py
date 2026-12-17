"""Retenciones asignadas, ubicación DPA y campos de contacto del proveedor, contra la app con rollback."""

import uuid

import pytest

pytestmark = pytest.mark.integracion


def _ident(longitud: int = 10) -> str:
    return str(uuid.uuid4().int % 10**longitud).zfill(longitud)


def _tipo_retencion(cliente, porcentaje: int = 1) -> int:
    codigo = "T" + uuid.uuid4().hex[:8].upper()
    r = cliente.post(
        "/tipos-retencion/",
        json={"tipo": "RENTA", "codigo_sri": codigo, "porcentaje": porcentaje, "nombre": f"RET {codigo} PRUEBA"},
    )
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _crear(cliente, **extra) -> dict:
    payload = {"identificacion": _ident(), "nombres": "PROVEEDOR PRUEBA RETENCIONES"}
    payload.update(extra)
    r = cliente.post("/proveedores/", json=payload)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_alta_con_retenciones_devuelve_tipos(cliente):
    r1 = _tipo_retencion(cliente, 1)
    r2 = _tipo_retencion(cliente, 30)
    data = _crear(cliente, tipos_retencion_ids=[r1, r2])
    assert sorted(t["id"] for t in data["tipos_retencion"]) == sorted([r1, r2])
    for tipo in data["tipos_retencion"]:
        assert set(tipo) == {"id", "tipo", "codigo_sri", "porcentaje", "nombre"}


def test_edicion_reemplaza_retenciones_y_omitir_campo_no_cambia(cliente):
    r1 = _tipo_retencion(cliente, 1)
    r2 = _tipo_retencion(cliente, 2)
    r3 = _tipo_retencion(cliente, 3)
    prov = _crear(cliente, tipos_retencion_ids=[r1, r2])
    r = cliente.put(f"/proveedores/{prov['id']}", json={"telefono": "0991234567"})
    assert r.status_code == 200, r.text
    assert sorted(t["id"] for t in r.json()["data"]["tipos_retencion"]) == sorted([r1, r2])
    r = cliente.put(f"/proveedores/{prov['id']}", json={"tipos_retencion_ids": [r3]})
    assert r.status_code == 200, r.text
    assert [t["id"] for t in r.json()["data"]["tipos_retencion"]] == [r3]
    r = cliente.get(f"/proveedores/{prov['id']}")
    assert [t["id"] for t in r.json()["data"]["tipos_retencion"]] == [r3]
    r = cliente.put(f"/proveedores/{prov['id']}", json={"tipos_retencion_ids": []})
    assert r.status_code == 200 and r.json()["data"]["tipos_retencion"] == []


def test_retencion_de_otra_empresa_devuelve_400_y_no_guarda(cliente, tenants):
    ajena = _tipo_retencion(cliente.con(tenants.b), 1)
    total_antes = cliente.get("/proveedores/").json()["total"]
    r = cliente.post(
        "/proveedores/",
        json={"identificacion": _ident(), "nombres": "PROVEEDOR AJENO", "tipos_retencion_ids": [ajena]},
    )
    assert r.status_code == 400, r.text
    assert cliente.get("/proveedores/").json()["total"] == total_antes


def test_mas_de_20_retenciones_devuelve_400(cliente):
    r = cliente.post(
        "/proveedores/",
        json={"identificacion": _ident(), "nombres": "PROVEEDOR LIMITE", "tipos_retencion_ids": list(range(1, 22))},
    )
    assert r.status_code == 400, r.text
    assert "20" in r.json()["detail"]


def test_ubicacion_valida_se_guarda_con_nombres(cliente):
    data = _crear(cliente, provincia_codigo="09", canton_codigo="0901", parroquia_codigo="090101")
    assert data["provincia_codigo"] == "09" and data["provincia_nombre"] == "GUAYAS"
    assert data["canton_codigo"] == "0901" and data["canton_nombre"] == "GUAYAQUIL"
    assert data["parroquia_codigo"] == "090101" and data["parroquia_nombre"]


def test_canton_de_otra_provincia_devuelve_400(cliente):
    r = cliente.post(
        "/proveedores/",
        json={"identificacion": _ident(), "nombres": "UBICACION MALA", "provincia_codigo": "09", "canton_codigo": "0101"},
    )
    assert r.status_code == 400, r.text


def test_parroquia_de_otro_canton_devuelve_400(cliente):
    r = cliente.post(
        "/proveedores/",
        json={
            "identificacion": _ident(),
            "nombres": "UBICACION MALA",
            "provincia_codigo": "09",
            "canton_codigo": "0901",
            "parroquia_codigo": "010101",
        },
    )
    assert r.status_code == 400, r.text


def test_edicion_cascada_y_null_limpia_ubicacion(cliente):
    prov = _crear(cliente, provincia_codigo="09", canton_codigo="0901", parroquia_codigo="090101")
    r = cliente.put(f"/proveedores/{prov['id']}", json={"provincia_codigo": "01", "canton_codigo": "0101"})
    assert r.status_code == 400, r.text
    r = cliente.put(
        f"/proveedores/{prov['id']}",
        json={"provincia_codigo": None, "canton_codigo": None, "parroquia_codigo": None},
    )
    assert r.status_code == 200, r.text
    assert r.json()["data"]["provincia_codigo"] is None
    assert r.json()["data"]["canton_nombre"] is None


def test_telefono_se_normaliza_y_invalido_devuelve_400(cliente):
    data = _crear(cliente, telefono="+593 99 123 4567")
    assert data["telefono"] == "0991234567"
    r = cliente.post("/proveedores/", json={"identificacion": _ident(), "nombres": "TEL MALO", "telefono": "12"})
    assert r.status_code == 400, r.text


def test_respuesta_no_expone_campos_fiscales(cliente):
    data = _crear(cliente, direccion="CALLE PRINCIPAL 123")
    assert "direccion_fiscal" not in data
    assert "telefono_fiscal" not in data
    assert "correo_fiscal" not in data
    assert data["direccion"] == "CALLE PRINCIPAL 123"


def test_geo_provincias(cliente):
    r = cliente.get("/catalogos/geo/provincias")
    assert r.status_code == 200, r.text
    provincias = r.json()
    assert len(provincias) == 24
    assert {"codigo": "09", "nombre": "GUAYAS"} in provincias


def test_geo_cantones_por_provincia(cliente):
    r = cliente.get("/catalogos/geo/cantones", params={"provincia": "09"})
    assert r.status_code == 200, r.text
    cantones = r.json()
    assert cantones and all(c["codigo"].startswith("09") and c["provincia_codigo"] == "09" for c in cantones)
    assert {"codigo": "0901", "nombre": "GUAYAQUIL", "provincia_codigo": "09"} in cantones


def test_geo_parroquias_por_canton(cliente):
    r = cliente.get("/catalogos/geo/parroquias", params={"canton": "0901"})
    assert r.status_code == 200, r.text
    parroquias = r.json()
    assert parroquias and all(p["codigo"].startswith("0901") and p["canton_codigo"] == "0901" for p in parroquias)


@pytest.mark.parametrize(
    "ruta, params",
    [
        ("/catalogos/geo/cantones", {}),
        ("/catalogos/geo/cantones", {"provincia": "99"}),
        ("/catalogos/geo/cantones", {"provincia": "9"}),
        ("/catalogos/geo/parroquias", {}),
        ("/catalogos/geo/parroquias", {"canton": "9999"}),
    ],
)
def test_geo_parametros_invalidos_devuelven_400(cliente, ruta, params):
    assert cliente.get(ruta, params=params).status_code == 400


def test_geo_requiere_token(cliente):
    assert cliente.sin_token().get("/catalogos/geo/provincias").status_code == 401
