from django import template

register = template.Library()


@register.filter
def dictkey(d: dict, key):
    return d.get(key)


@register.filter
def get_item(d: dict, key):
    """Get item from dictionary by key"""
    if isinstance(d, dict):
        return d.get(key)
    return None