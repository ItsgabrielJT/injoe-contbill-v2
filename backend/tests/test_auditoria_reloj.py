from datetime import timedelta

from sqlalchemy import Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.shared.infrastructure.persistencia.auditoria import AuditoriaMixin
from app.shared.infrastructure.reloj import ahora, hoy


class _Base(DeclarativeBase):
    pass


class _Documento(AuditoriaMixin, _Base):
    __tablename__ = "documentos_prueba"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)


def test_mixin_agrega_columnas_de_auditoria():
    columnas = set(_Documento.__table__.c.keys())
    esperadas = {
        "creado_en", "actualizado_en", "creado_por", "actualizado_por",
        "eliminado_en", "eliminado_por",
    }
    assert esperadas <= columnas
    assert {fk.target_fullname for fk in _Documento.__table__.c.creado_por.foreign_keys} == {"usuarios.id"}


def test_creado_en_es_not_null_con_default_del_servidor():
    columna = _Documento.__table__.c.creado_en
    assert columna.nullable is False
    assert columna.server_default is not None
    assert _Documento.__table__.c.actualizado_en.nullable is True


def test_reloj_usa_zona_de_guayaquil():
    actual = ahora()
    assert actual.utcoffset() == timedelta(hours=-5)
    assert hoy() == actual.date()
