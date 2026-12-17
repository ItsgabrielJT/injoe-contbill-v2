from app.shared.domain.exceptions import ErrorDeDominio


class CompraNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "COMPRA NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class CompraNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE EDITAR UNA COMPRA EN BORRADOR") -> None:
        super().__init__(mensaje)


class CompraNoProcesable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE PROCESAR UNA COMPRA EN BORRADOR") -> None:
        super().__init__(mensaje)


class CompraNoEliminable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE ELIMINAR UNA COMPRA EN BORRADOR") -> None:
        super().__init__(mensaje)


class NumeroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "NÚMERO DE DOCUMENTO INVÁLIDO: USE EEE-PPP-SSSSSSSSS") -> None:
        super().__init__(mensaje)


class NumeroDuplicado(ErrorDeDominio):
    def __init__(self, mensaje: str = "YA EXISTE UNA COMPRA CON ESE NÚMERO PARA EL PROVEEDOR") -> None:
        super().__init__(mensaje)


class AutorizacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "AUTORIZACIÓN SRI INVÁLIDA: DEBE TENER 10, 37 O 49 DÍGITOS") -> None:
        super().__init__(mensaje)


class FechaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN ES OBLIGATORIA") -> None:
        super().__init__(mensaje)


class FechaEmisionFutura(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN NO PUEDE SER FUTURA") -> None:
        super().__init__(mensaje)


class LineasInvalidas(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ReferenciaInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class MotivoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL MOTIVO DE ANULACIÓN ES OBLIGATORIO") -> None:
        super().__init__(mensaje)


class CronogramaNoGenerado(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class FiltroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class CompraNoAnulable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE ANULA UNA COMPRA PROCESADA") -> None:
        super().__init__(mensaje)


class CompraConAbonos(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA COMPRA TIENE PAGOS O NOTAS DE CRÉDITO VIGENTES") -> None:
        super().__init__(mensaje)


class ItemNoIngresable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE INGRESAN PRODUCTOS CON INVENTARIO DE UNA COMPRA PROCESADA") -> None:
        super().__init__(mensaje)


class ArchivoNoSoportado(ErrorDeDominio):
    def __init__(self, mensaje: str = "ARCHIVO NO SOPORTADO: SUBA UN XML DE FACTURA SRI O EL PDF DEL RIDE") -> None:
        super().__init__(mensaje)


class ArchivoExcedeLimite(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL ARCHIVO SUPERA EL LÍMITE DE 2 MB") -> None:
        super().__init__(mensaje)


class XmlInseguro(ErrorDeDominio):
    def __init__(self, mensaje: str = "XML NO PERMITIDO: CONTIENE DOCTYPE O ENTIDADES") -> None:
        super().__init__(mensaje)


class XmlInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "XML INVÁLIDO O NO ES UNA FACTURA ELECTRÓNICA SRI") -> None:
        super().__init__(mensaje)


class RideIlegible(ErrorDeDominio):
    def __init__(self, mensaje: str = "NO SE PUDO LEER EL PDF DEL RIDE") -> None:
        super().__init__(mensaje)


class ComprobanteNoCoincide(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CLAVE DE ACCESO NO COINCIDE CON EL XML CARGADO") -> None:
        super().__init__(mensaje)


class ProveedorRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "INDIQUE UN PROVEEDOR EXISTENTE O LOS DATOS DE UNO NUEVO (NO AMBOS)") -> None:
        super().__init__(mensaje)


class HomologacionNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "HOMOLOGACIÓN NO ENCONTRADA") -> None:
        super().__init__(mensaje)
