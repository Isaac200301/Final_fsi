"""Traducción de errores de validación de Pydantic a mensajes comprensibles en español."""

MESSAGES = {
    "missing": "es obligatorio",
    "greater_than": "debe ser mayor que {gt}",
    "greater_than_equal": "debe ser mayor o igual que {ge}",
    "less_than": "debe ser menor que {lt}",
    "less_than_equal": "debe ser menor o igual que {le}",
    "string_too_short": "debe tener al menos {min_length} caracteres",
    "string_too_long": "debe tener como máximo {max_length} caracteres",
    "string_pattern_mismatch": "no tiene el formato esperado",
    "too_short": "debe tener al menos {min_length} elemento(s)",
    "too_long": "debe tener como máximo {max_length} elementos",
    "int_parsing": "debe ser un número entero",
    "decimal_parsing": "debe ser un número",
    "float_parsing": "debe ser un número",
    "date_from_datetime_parsing": "debe ser una fecha válida (AAAA-MM-DD)",
    "date_parsing": "debe ser una fecha válida (AAAA-MM-DD)",
    "enum": "debe ser uno de: {expected}",
    "decimal_max_places": "admite como máximo {decimal_places} decimales",
    "bool_parsing": "debe ser verdadero o falso",
    "extra_forbidden": "no es un campo permitido",
}


def field_name(location: tuple) -> str:
    return ".".join(str(part) for part in location if part not in {"body", "query", "path"})


def translate(error: dict) -> str:
    template = MESSAGES.get(error["type"])
    if template is None:
        return error["msg"].replace("Value error, ", "")
    try:
        return template.format(**error.get("ctx", {}))
    except (KeyError, IndexError):
        return template
