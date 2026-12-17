from app.shared.domain.exceptions import ErrorDeDominio


class RegistroNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "Registro no encontrado") -> None:
        super().__init__(mensaje)


class RegistroDuplicado(ErrorDeDominio):
    def __init__(self, mensaje: str = "Ya existe un registro con esos datos en este punto de emisión") -> None:
        super().__init__(mensaje)


class RegistroEnUso(ErrorDeDominio):
    def __init__(self, mensaje: str = "No se puede eliminar porque tiene registros asociados") -> None:
        super().__init__(mensaje)


class DatosInvalidos(ErrorDeDominio):
    def __init__(self, mensaje: str = "Los datos enviados no son válidos") -> None:
        super().__init__(mensaje)


class ReferenciaInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "La referencia no existe en este punto de emisión") -> None:
        super().__init__(mensaje)


class GeoFiltroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El código geográfico no es válido o no existe") -> None:
        super().__init__(mensaje)
