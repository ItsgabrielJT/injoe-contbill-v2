"""Errores de dominio de pagos a proveedores. Mensajes en MAYÚSCULAS: se muestran tal cual al usuario."""

from app.shared.domain.exceptions import ErrorDeDominio


class PagoNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "PAGO NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class PagoNoAnulable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE ANULA UN PAGO PROCESADO") -> None:
        super().__init__(mensaje)


class PagoMotivoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL MOTIVO DE ANULACIÓN ES OBLIGATORIO") -> None:
        super().__init__(mensaje)


class PagoFechaFutura(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DEL PAGO NO PUEDE SER FUTURA") -> None:
        super().__init__(mensaje)


class PagoProveedorNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "PROVEEDOR NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class PagoCuotasRequeridas(ErrorDeDominio):
    def __init__(self, mensaje: str = "SELECCIONE AL MENOS UNA CUOTA") -> None:
        super().__init__(mensaje)


class PagoCuotaRepetida(ErrorDeDominio):
    def __init__(self, mensaje: str = "UNA CUOTA ESTÁ REPETIDA EN EL PAGO") -> None:
        super().__init__(mensaje)


class PagoCuotaNoDelProveedor(ErrorDeDominio):
    def __init__(self, mensaje: str = "UNA CUOTA NO PERTENECE AL PROVEEDOR SELECCIONADO") -> None:
        super().__init__(mensaje)


class PagoCuotaSinSaldo(ErrorDeDominio):
    def __init__(self, numero_cuota: int) -> None:
        super().__init__(f"LA CUOTA {numero_cuota} NO TIENE SALDO PENDIENTE")


class PagoCuotaNoCubierta(ErrorDeDominio):
    def __init__(self, numero_cuota: int) -> None:
        super().__init__(f"QUITE LA CUOTA {numero_cuota}: EL PAGO NO ALCANZA PARA APLICARLA")


class PagoExcedeSaldo(ErrorDeDominio):
    def __init__(self, total: str, saldo: str) -> None:
        super().__init__(f"EL TOTAL PAGADO ({total}) SUPERA EL SALDO DE LAS CUOTAS SELECCIONADAS ({saldo})")


class PagoTotalInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL TOTAL DEBE SER MAYOR QUE CERO") -> None:
        super().__init__(mensaje)


class PagoFormasRequeridas(ErrorDeDominio):
    def __init__(self, mensaje: str = "AGREGUE AL MENOS UNA FORMA DE PAGO") -> None:
        super().__init__(mensaje)


class PagoFormasNoCuadran(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA SUMA DE LAS FORMAS DE PAGO DEBE SER IGUAL AL TOTAL") -> None:
        super().__init__(mensaje)


class PagoFormaNoAplicable(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FORMA DE PAGO NO ES VÁLIDA PARA PAGOS A PROVEEDORES") -> None:
        super().__init__(mensaje)


class PagoCuentaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CUENTA BANCARIA ES OBLIGATORIA PARA ESTA FORMA DE PAGO") -> None:
        super().__init__(mensaje)


class PagoCuentaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CUENTA BANCARIA NO PERTENECE A LA EMPRESA") -> None:
        super().__init__(mensaje)


class PagoDocumentoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL NÚMERO DE DOCUMENTO ES OBLIGATORIO PARA ESTA FORMA DE PAGO") -> None:
        super().__init__(mensaje)


class PagoDocumentoRepetido(ErrorDeDominio):
    def __init__(self, valor: str) -> None:
        super().__init__(f"EL NÚMERO DE DOCUMENTO {valor} ESTÁ REPETIDO EN EL PAGO")


class PagoDocumentoDuplicado(ErrorDeDominio):
    def __init__(self, valor: str) -> None:
        super().__init__(f"EL NÚMERO DE DOCUMENTO {valor} YA EXISTE")


class PagoGuardadoConflicto(ErrorDeDominio):
    def __init__(self, mensaje: str = "NO SE PUDO GUARDAR EL PAGO: LOS DATOS CAMBIARON, INTENTE DE NUEVO") -> None:
        super().__init__(mensaje)


class PagoExportacionExcedeLimite(ErrorDeDominio):
    def __init__(self, limite: int) -> None:
        super().__init__(f"LA EXPORTACIÓN SUPERA LAS {limite} FILAS: APLIQUE MÁS FILTROS")
