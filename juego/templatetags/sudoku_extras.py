from django import template

register = template.Library()


@register.filter
def mmss(segundos):
    """Formatea segundos como m:ss (por ejemplo, 312 -> 5:12)."""
    if segundos is None or segundos == "":
        return "—"
    segundos = int(round(float(segundos)))
    return f"{segundos // 60}:{segundos % 60:02d}"


@register.filter
def clase_estado(estado):
    return {
        "GANADA": "insignia-ganada",
        "EN_CURSO": "insignia-curso",
    }.get(estado, "insignia-perdida")
