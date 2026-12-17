"""Errores de dominio de cobros a clientes. Mensajes en MAYÚSCULAS: se muestran tal cual al usuario."""

from app.shared.domain.exceptions import ErrorDeDominio


class CobroNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "COBRO NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class CobroNoAnulable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE ANULA UN COBRO PROCESADO") -> None:
        super().__init__(mensaje)


class CobroMotivoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL MOTIVO DE ANULACIÓN ES OBLIGATORIO") -> None:
        super().__init__(mensaje)


class CobroFechaFutura(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DEL COBRO NO PUEDE SER FUTURA") -> None:
        super().__init__(mensaje)


class CobroClienteNoEncontrado(ErrorDeDominio):
    def __init__(self, mensaje: str = "CLIENTE NO ENCONTRADO") -> None:
        super().__init__(mensaje)


class CobroCuotasRequeridas(ErrorDeDominio):
    def __init__(self, mensaje: str = "SELECCIONE AL MENOS UNA CUOTA") -> None:
        super().__init__(mensaje)


class CobroCuotaRepetida(ErrorDeDominio):
    def __init__(self, mensaje: str = "UNA CUOTA ESTÁ REPETIDA EN EL COBRO") -> None:
        super().__init__(mensaje)


class CobroCuotaNoDelCliente(ErrorDeDominio):
    def __init__(self, mensaje: str = "UNA CUOTA NO PERTENECE AL CLIENTE SELECCIONADO") -> None:
        super().__init__(mensaje)


class CobroCuotaSinSaldo(ErrorDeDominio):
    def __init__(self, numero_cuota: int) -> None:
        super().__init__(f"LA CUOTA {numero_cuota} NO TIENE SALDO PENDIENTE")


class CobroCuotaNoCubierta(ErrorDeDominio):
    def __init__(self, numero_cuota: int) -> None:
        super().__init__(f"QUITE LA CUOTA {numero_cuota}: EL COBRO NO ALCANZA PARA APLICARLA")


class CobroExcedeSaldo(ErrorDeDominio):
    def __init__(self, total: str, saldo: str) -> None:
        super().__init__(f"EL TOTAL COBRADO ({total}) SUPERA EL SALDO DE LAS CUOTAS SELECCIONADAS ({saldo})")


class CobroTotalInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL TOTAL DEBE SER MAYOR QUE CERO") -> None:
        super().__init__(mensaje)


class CobroFormasRequeridas(ErrorDeDominio):
    def __init__(self, mensaje: str = "AGREGUE AL MENOS UNA FORMA DE COBRO") -> None:
        super().__init__(mensaje)


class CobroFormasNoCuadran(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA SUMA DE LAS FORMAS DE COBRO DEBE SER IGUAL AL TOTAL") -> None:
        super().__init__(mensaje)


class CobroFormaNoAplicable(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FORMA DE PAGO NO ES VÁLIDA PARA COBROS A CLIENTES") -> None:
        super().__init__(mensaje)


class CobroCuentaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CUENTA BANCARIA ES OBLIGATORIA PARA ESTA FORMA DE PAGO") -> None:
        super().__init__(mensaje)


class CobroCuentaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CUENTA BANCARIA NO PERTENECE A LA EMPRESA") -> None:
        super().__init__(mensaje)


class CobroDocumentoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL NÚMERO DE DOCUMENTO ES OBLIGATORIO PARA ESTA FORMA DE PAGO") -> None:
        super().__init__(mensaje)


class CobroDocumentoRepetido(ErrorDeDominio):
    def __init__(self, valor: str) -> None:
        super().__init__(f"EL NÚMERO DE DOCUMENTO {valor} ESTÁ REPETIDO EN EL COBRO")


class CobroDocumentoDuplicado(ErrorDeDominio):
    def __init__(self, valor: str) -> None:
        super().__init__(f"EL NÚMERO DE DOCUMENTO {valor} YA EXISTE")


class CobroGuardadoConflicto(ErrorDeDominio):
    def __init__(self, mensaje: str = "NO SE PUDO GUARDAR EL COBRO: LOS DATOS CAMBIARON, INTENTE DE NUEVO") -> None:
        super().__init__(mensaje)


class CobroExportacionExcedeLimite(ErrorDeDominio):
    def __init__(self, limite: int) -> None:
        super().__init__(f"LA EXPORTACIÓN SUPERA LAS {limite} FILAS: APLIQUE MÁS FILTROS")
