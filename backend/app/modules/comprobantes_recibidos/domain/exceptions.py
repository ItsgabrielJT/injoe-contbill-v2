"""Errores de dominio de comprobantes recibidos. Mensajes con mayúscula inicial (presentación los traduce a HTTP)."""

from __future__ import annotations

from app.shared.domain.exceptions import ErrorDeDominio


class ComprobanteRecibidoError(ErrorDeDominio):
    """Base del módulo. `status_code` lo usa el handler de presentación/api/errors.py."""

    default_message = "Error del módulo comprobantes recibidos"
    status_code = 422

    def __init__(self, mensaje: str | None = None, *, fila: int | None = None) -> None:
        self.fila = fila
        super().__init__(mensaje or self.default_message)


class ComprobanteNoEncontrado(ComprobanteRecibidoError):
    default_message = "Comprobante no encontrado"
    status_code = 404


class ItemNoEncontrado(ComprobanteRecibidoError):
    default_message = "Ítem no encontrado"
    status_code = 404


class JobNoEncontrado(ComprobanteRecibidoError):
    default_message = "Job de carga no encontrado"
    status_code = 404


class ComprobanteRegistrado(ComprobanteRecibidoError):
    default_message = "El comprobante ya fue enviado a Compras"
    status_code = 409


class SoloPendientesEliminables(ComprobanteRecibidoError):
    default_message = "Solo se pueden eliminar comprobantes pendientes"
    status_code = 409


class CargaEnCurso(ComprobanteRecibidoError):
    default_message = "Ya hay una carga en curso"
    status_code = 409


class TxtInvalido(ComprobanteRecibidoError):
    default_message = "El archivo no es un TXT de comprobantes recibidos del SRI"
    status_code = 422


class TxtDemasiadasLineas(ComprobanteRecibidoError):
    default_message = "El archivo supera el máximo de 5000 líneas de comprobantes"
    status_code = 422


class DemasiadasSolicitudes(ComprobanteRecibidoError):
    default_message = "Demasiadas solicitudes, intente más tarde"
    status_code = 429


class ArchivoSuperaLimite(ComprobanteRecibidoError):
    default_message = "El archivo supera el tamaño máximo de 2 MB"
    status_code = 422


class XmlNoFactura(ComprobanteRecibidoError):
    """Línea ERROR en la carga XML (la respuesta sigue siendo 201)."""

    default_message = "El XML no es una factura válida"


class ClaveInvalida(ComprobanteRecibidoError):
    """Línea ERROR en la carga por clave (la respuesta sigue siendo 201)."""

    default_message = "La clave de acceso debe tener 49 dígitos"


class ClaveNoCoincideXml(ComprobanteRecibidoError):
    """La clave de acceso no coincide con los datos del XML subido (línea ERROR)."""

    default_message = "La clave de acceso no coincide con el contenido del XML"


class LimiteExcedido(ComprobanteRecibidoError):
    default_message = "Máximo 20 archivos XML por solicitud"


class SriNoDisponible(ComprobanteRecibidoError):
    default_message = "No se pudo consultar el SRI"
    status_code = 502


class XmlNoCorrespondeComprobante(ComprobanteRecibidoError):
    default_message = "El XML del SRI no corresponde a este comprobante"
    status_code = 409


class SriNoVerificado(ComprobanteRecibidoError):
    """Línea ERROR en la carga XML: el SRI no confirmó la autorización (fail-closed)."""

    default_message = "No se pudo verificar con el SRI"


class XmlNoCoincideAutorizacion(ComprobanteRecibidoError):
    """Línea ERROR en la carga XML: el XML subido no coincide con el autorizado por el SRI."""

    default_message = "El XML no coincide con el autorizado por el SRI"


class ItemsNoHomologados(ComprobanteRecibidoError):
    default_message = "Todos los ítems deben estar homologados"


class TarifaIvaNoCompatible(ComprobanteRecibidoError):
    default_message = "La tarifa de IVA del ítem no es compatible con compras"


class ProveedorNoRegistrado(ComprobanteRecibidoError):
    default_message = "El proveedor no está registrado"


class TipoCreditoContadoInactivo(ComprobanteRecibidoError):
    default_message = "No hay tipo de crédito de contado activo para compras"


class YaEnviadoACompras(ComprobanteRecibidoError):
    default_message = "Ya enviado a Compras"


class HomologacionInvalida(ComprobanteRecibidoError):
    default_message = "La homologación no es válida"
    status_code = 422


class ReceptorNoCorresponde(ComprobanteRecibidoError):
    default_message = "Receptor no corresponde a la empresa"


class TipoNoSoportado(ComprobanteRecibidoError):
    """Línea OMITIDO en la carga TXT."""

    default_message = "Tipo de comprobante no soportado"


class YaCreada(ComprobanteRecibidoError):
    """Línea OMITIDO: la clave ya existe en la empresa."""

    default_message = "Ya creada"
