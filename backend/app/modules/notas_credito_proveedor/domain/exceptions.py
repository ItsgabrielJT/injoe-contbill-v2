from app.shared.domain.exceptions import ErrorDeDominio


class NcNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "NOTA DE CRÉDITO NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class NcNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE EDITAR UNA NOTA DE CRÉDITO EN BORRADOR") -> None:
        super().__init__(mensaje)


class NcNoProcesable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE PROCESAR UNA NOTA DE CRÉDITO EN BORRADOR") -> None:
        super().__init__(mensaje)


class NcNoEliminable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE ELIMINAR UNA NOTA DE CRÉDITO EN BORRADOR") -> None:
        super().__init__(mensaje)


class NcNoAnulable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE ANULA UNA NOTA DE CRÉDITO PROCESADA") -> None:
        super().__init__(mensaje)


class NcNoReasignable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE REASIGNAN APLICACIONES DE UNA NOTA DE CRÉDITO PROCESADA") -> None:
        super().__init__(mensaje)


class NcCompraNoProcesada(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA COMPRA DEBE ESTAR PROCESADA") -> None:
        super().__init__(mensaje)


class NcCompraAnulada(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA COMPRA ESTÁ ANULADA: NO SE PUEDE ANULAR LA NOTA DE CRÉDITO") -> None:
        super().__init__(mensaje)


class NcCuotaAnulada(ErrorDeDominio):
    def __init__(self, mensaje: str = "UNA CUOTA DE LA COMPRA ESTÁ ANULADA: NO SE PUEDE ANULAR LA NOTA DE CRÉDITO") -> None:
        super().__init__(mensaje)


class NcNumeroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "NÚMERO DE NOTA DE CRÉDITO INVÁLIDO: USE EEE-PPP-SSSSSSSSS") -> None:
        super().__init__(mensaje)


class NcNumeroDuplicado(ErrorDeDominio):
    def __init__(self, mensaje: str = "YA EXISTE UNA NOTA DE CRÉDITO CON ESE NÚMERO PARA EL PROVEEDOR") -> None:
        super().__init__(mensaje)


class NcAutorizacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "AUTORIZACIÓN SRI INVÁLIDA: DEBE TENER 10, 37 O 49 DÍGITOS") -> None:
        super().__init__(mensaje)


class NcFechaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN ES OBLIGATORIA") -> None:
        super().__init__(mensaje)


class NcFechaFutura(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN NO PUEDE SER FUTURA") -> None:
        super().__init__(mensaje)


class NcTipoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "TIPO DE NOTA DE CRÉDITO NO VÁLIDO: VALORADA O DEVOLUCION") -> None:
        super().__init__(mensaje)


class NcLineasInvalidas(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NcCantidadExcedida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA CANTIDAD SUPERA LO COMPRADO MENOS LO YA DEVUELTO") -> None:
        super().__init__(mensaje)


class NcTotalExcedeSaldo(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL TOTAL SUPERA EL SALDO PENDIENTE DE LA COMPRA") -> None:
        super().__init__(mensaje)


class NcBodegaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "INDIQUE LA BODEGA DE LA LÍNEA DE DEVOLUCIÓN CON PRODUCTO") -> None:
        super().__init__(mensaje)


class NcReasignacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NcReferenciaInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NcMotivoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL MOTIVO DE ANULACIÓN ES OBLIGATORIO") -> None:
        super().__init__(mensaje)


class NcFiltroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
