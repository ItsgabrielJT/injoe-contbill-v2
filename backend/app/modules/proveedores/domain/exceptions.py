from app.shared.domain.exceptions import ErrorDeDominio


class FiltroAvanzadoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ProveedorNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "Proveedor no encontrado") -> None:
        super().__init__(mensaje)


class IdentificacionRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "El RUC o cédula es obligatorio") -> None:
        super().__init__(mensaje)


class IdentificacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "La identificación debe tener 10 dígitos (cédula) o 13 dígitos (RUC)") -> None:
        super().__init__(mensaje)


class IdentificacionDuplicada(ErrorDeDominio):
    def __init__(self, mensaje: str = "La identificación ya está registrada en este punto de emisión") -> None:
        super().__init__(mensaje)


class NombreRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El nombre del proveedor es obligatorio") -> None:
        super().__init__(mensaje)


class PrecioCompraInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El precio de compra no puede ser negativo") -> None:
        super().__init__(mensaje)


class RelacionNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "No existe esa relación con el proveedor") -> None:
        super().__init__(mensaje)


class RelacionDuplicada(ErrorDeDominio):
    def __init__(self, mensaje: str = "Ese proveedor ya está asociado") -> None:
        super().__init__(mensaje)


class RecursoEnUso(ErrorDeDominio):
    def __init__(self, mensaje: str = "No se puede eliminar porque tiene registros asociados") -> None:
        super().__init__(mensaje)


class GrupoProveedorInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El grupo de proveedor no existe en este punto de emisión") -> None:
        super().__init__(mensaje)


class TelefonoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El teléfono debe ser un número ecuatoriano válido o tener entre 7 y 15 dígitos") -> None:
        super().__init__(mensaje)


class CorreoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "El correo electrónico no tiene un formato válido") -> None:
        super().__init__(mensaje)


class TiposRetencionExcedidos(ErrorDeDominio):
    def __init__(self, mensaje: str = "Se pueden asignar como máximo 20 tipos de retención") -> None:
        super().__init__(mensaje)


class TiposRetencionInvalidos(ErrorDeDominio):
    def __init__(
        self,
        mensaje: str = "Uno o más tipos de retención seleccionados no pertenecen a la empresa o están inactivos",
    ) -> None:
        super().__init__(mensaje)


class UbicacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "La ubicación del proveedor no es válida") -> None:
        super().__init__(mensaje)
