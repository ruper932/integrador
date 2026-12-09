"""Validación común de los rangos de fechas de los filtros (listados, reportes y análisis)."""

from datetime import date

from app.core.errors import BusinessRuleError


def ensure_date_range(date_from: date | None, date_to: date | None, *, allow_equal: bool = False) -> None:
    """Rechaza un rango invertido: «Desde» posterior a «Hasta» (o igual, salvo que se permita un solo día)."""
    if date_from is None or date_to is None:
        return
    if date_from > date_to or (date_from == date_to and not allow_equal):
        raise BusinessRuleError("La fecha inicial debe ser anterior a la final.", code="rango_invalido")
