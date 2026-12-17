"""Errores de dominio de cuentas por pagar. Mensajes en MAYÚSCULAS: se muestran tal cual al usuario."""

from app.shared.domain.exceptions import ErrorDeDominio
from app.shared.domain.retencion import RetencionInvalida  # noqa: F401  (re-exportado para el módulo)


class DocumentoNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "DOCUMENTO NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class DocumentoNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL DOCUMENTO NO PERMITE EDITAR SU CRONOGRAMA") -> None:
        super().__init__(mensaje)


class CuotaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "CUOTA NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class ProveedorNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "PROVEEDOR NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class TieneAbonos(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CUENTA TIENE ABONOS: NO SE PUEDE ANULAR") -> None:
        super().__init__(mensaje)


class AbonoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class DevolucionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class TipoDocumentoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "TIPO DE DOCUMENTO NO VÁLIDO") -> None:
        super().__init__(mensaje)


class ExportacionExcedeLimite(ErrorDeDominio):
    def __init__(self, limite: int) -> None:
        super().__init__(f"LA EXPORTACIÓN SUPERA LAS {limite} FILAS: APLIQUE MÁS FILTROS")
        self.limite = limite
