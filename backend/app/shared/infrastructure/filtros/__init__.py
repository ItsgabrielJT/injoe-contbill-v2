"""Filtro avanzado reutilizable: condiciones campo + operador + valor combinadas con AND.

Contrato de query: parámetro `filters` con una lista JSON de condiciones. Campos y operadores se validan
contra la lista blanca del módulo; cualquier error de filtro responde HTTP 400.
"""
