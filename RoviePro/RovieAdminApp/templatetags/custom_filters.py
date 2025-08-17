from django import template

register = template.Library()

@register.filter
def to_int(value):
    """
    Converts a string value to an integer.
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        return 0
