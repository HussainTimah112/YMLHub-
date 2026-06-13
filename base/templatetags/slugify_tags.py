from django import template
from django.utils.text import slugify

register = template.Library()

@register.filter
def slugify_filter(value):
    return slugify(value,allow_unicode=True)

@register.filter
def split_by_semicolon(value):
    """Split a string by semicolons and return a list"""
    if not value:
        return []
    return [item.strip() for item in str(value).split(';') if item.strip()]