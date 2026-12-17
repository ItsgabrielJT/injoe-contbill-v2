from app.shared.domain.exceptions import ErrorDeDominio


class FacturaNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "Factura no encontrada") -> None:
        super().__init__(mensaje)


class FacturaNoEditable(ErrorDeDominio):
    def __init__(self, mensaje: str = "Solo se pueden editar facturas en borrador") -> None:
        super().__init__(mensaje)


class FacturaSinItems(ErrorDeDominio):
    def __init__(self, mensaje: str = "La factura debe tener al menos un ítem") -> None:
        super().__init__(mensaje)


class CertificadoNoConfigurado(ErrorDeDominio):
    def __init__(self, mensaje: str = "Suba el certificado en Configuración antes de enviar al SRI") -> None:
        super().__init__(mensaje)


class ReceptorInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "Debe indicar el cliente o consumidor final") -> None:
        super().__init__(mensaje)


class FormaPagoNoEncontrada(ErrorDeDominio):
    def __init__(self, mensaje: str = "Forma de pago no encontrada") -> None:
        super().__init__(mensaje)


class EnvioSriFallido(ErrorDeDominio):
    def __init__(self, mensaje: str = "No se pudo enviar la factura al SRI") -> None:
        super().__init__(mensaje)


class FacturaYaCancelada(ErrorDeDominio):
    def __init__(self, mensaje: str = "La factura ya está cancelada") -> None:
        super().__init__(mensaje)


class FacturaNoCancelable(ErrorDeDominio):
    def __init__(self, mensaje: str = "Esta factura no se puede cancelar") -> None:
        super().__init__(mensaje)


class BodegaRequerida(ErrorDeDominio):
    def __init__(self, mensaje: str = "El producto requiere bodega para descontar stock") -> None:
        super().__init__(mensaje)


class TipoCreditoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str = "EL TIPO DE CRÉDITO NO EXISTE O NO APLICA A VENTAS") -> None:
        super().__init__(mensaje)


class FiltroAvanzadoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
