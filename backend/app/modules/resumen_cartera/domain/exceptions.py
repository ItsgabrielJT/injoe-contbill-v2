"""Errores de dominio del resumen de cartera. Mensajes en MAYÚSCULAS: se muestran tal cual al usuario."""

from app.shared.domain.exceptions import ErrorDeDominio


class FechasInvalidas(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DESDE NO PUEDE SER MAYOR QUE LA FECHA HASTA") -> None:
        super().__init__(mensaje)


class TerceroNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "TERCERO NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class ExportacionExcedeLimite(ErrorDeDominio):
    def __init__(self, limite: int) -> None:
        super().__init__(f"LA EXPORTACIÓN SUPERA LAS {limite} FILAS: APLIQUE MÁS FILTROS")
        self.limite = limite
