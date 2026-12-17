from app.shared.domain.exceptions import ErrorDeDominio


class NotaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "NOTA DE VENTA NO ENCONTRADA") -> None:
        super().__init__(mensaje)


class NotaNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE EDITAR UNA NOTA DE VENTA EN BORRADOR") -> None:
        super().__init__(mensaje)


class NotaNoProcesable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE PROCESAR UNA NOTA DE VENTA EN BORRADOR") -> None:
        super().__init__(mensaje)


class NotaNoEliminable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE PUEDE ELIMINAR UNA NOTA DE VENTA EN BORRADOR") -> None:
        super().__init__(mensaje)


class NotaNumeroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "NÚMERO DE NOTA INVÁLIDO: USE EEE-PPP-SSSSSSSSS") -> None:
        super().__init__(mensaje)


class NotaNumeroDuplicado(ErrorDeDominio):
    def __init__(self, mensaje: str = "YA EXISTE UNA NOTA DE VENTA CON ESE NÚMERO PARA EL PROVEEDOR") -> None:
        super().__init__(mensaje)


class NotaAutorizacionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str = "AUTORIZACIÓN SRI INVÁLIDA: DEBE TENER 10, 37 O 49 DÍGITOS") -> None:
        super().__init__(mensaje)


class NotaFechaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN ES OBLIGATORIA") -> None:
        super().__init__(mensaje)


class NotaFechaFutura(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA FECHA DE EMISIÓN NO PUEDE SER FUTURA") -> None:
        super().__init__(mensaje)


class NotaLineasInvalidas(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NotaReferenciaInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NotaMotivoRequerido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL MOTIVO DE ANULACIÓN ES OBLIGATORIO") -> None:
        super().__init__(mensaje)


class NotaFiltroInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class NotaNoAnulable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE ANULA UNA NOTA DE VENTA PROCESADA") -> None:
        super().__init__(mensaje)


class NotaConAbonos(ErrorDeDominio):
    def __init__(self, mensaje: str = "LA NOTA DE VENTA TIENE PAGOS VIGENTES") -> None:
        super().__init__(mensaje)


class NotaItemNoIngresable(ErrorDeDominio):
    def __init__(self, mensaje: str = "SOLO SE INGRESAN PRODUCTOS CON INVENTARIO DE UNA NOTA DE VENTA PROCESADA") -> None:
        super().__init__(mensaje)
