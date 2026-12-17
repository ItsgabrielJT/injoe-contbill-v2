"""Errores de dominio de cuentas por cobrar. Mensajes en MAYÚSCULAS: se muestran tal cual al usuario."""

from app.shared.domain.exceptions import ErrorDeDominio


class DocumentoNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "FACTURA NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class DocumentoNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FACTURA NO PERMITE EDITAR SU CRONOGRAMA") -> None:
        super().__init__(mensaje)


class CuotaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "CUOTA NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class ClienteNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "CLIENTE NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class TieneCobros(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FACTURA TIENE COBROS VIGENTES: NO SE PUEDE ANULAR") -> None:
        super().__init__(mensaje)


class TipoDocumentoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "TIPO DE DOCUMENTO NO VÁLIDO") -> None:
        super().__init__(mensaje)


class ExportacionExcedeLimite(ErrorDeDominio):
    def __init__(self, limite: int) -> None:
        super().__init__(f"LA EXPORTACIÓN SUPERA LAS {limite} FILAS: APLIQUE MÁS FILTROS")
        self.limite = limite


class AbonoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class DevolucionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
