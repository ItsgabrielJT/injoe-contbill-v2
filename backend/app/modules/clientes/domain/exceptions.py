from app.shared.domain.exceptions import ErrorDeDominio


class ClienteNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "Cliente no encontrado") -> None:
        super().__init__(mensaje)


class IdentificacionDuplicada(ErrorDeDominio):
    def __init__(self, mensaje: str = "La identificación ya está registrada en este punto de emisión") -> None:
        super().__init__(mensaje)


class IdentificacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)") -> None:
        super().__init__(mensaje)


class CorreoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "Debe registrar al menos un correo válido") -> None:
        super().__init__(mensaje)


class FiltroAvanzadoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NombresRequeridos(ErrorDeDominio):
    def __init__(self, mensaje: str = "Los nombres son obligatorios") -> None:
        super().__init__(mensaje)
