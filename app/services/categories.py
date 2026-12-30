"""Catálogo base de categorías y medios de pago cotidianos.

Diseñado para extenderse fácilmente en la Fase 7 (Personalización),
cuando cada persona pueda agregar sus propias categorías.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CategoryItem:
    """Categoría con nombre visible e ícono."""

    name: str
    icon: str


EXPENSE_CATEGORIES: list[CategoryItem] = [
    CategoryItem("Supermercado", "shopping_cart"),
    CategoryItem("Alimentación", "restaurant"),
    CategoryItem("Transporte", "directions_car"),
    CategoryItem("Vivienda y servicios", "home"),
    CategoryItem("Salud", "medical_services"),
    CategoryItem("Educación", "school"),
    CategoryItem("Entretenimiento", "movie"),
    CategoryItem("Compras personales", "shopping_bag"),
    CategoryItem("Otros gastos", "more_horiz"),
]

INCOME_CATEGORIES: list[CategoryItem] = [
    CategoryItem("Salario", "payments"),
    CategoryItem("Trabajo independiente", "work"),
    CategoryItem("Ventas o negocios", "storefront"),
    CategoryItem("Regalos o ayudas", "card_giftcard"),
    CategoryItem("Ahorros o intereses", "savings"),
    CategoryItem("Otras entradas", "add_card"),
]

PAYMENT_METHODS: list[str] = [
    "SINPE Móvil",
    "Tarjeta",
    "Transferencia",
    "Efectivo",
]


def get_categories_for_kind(kind: str) -> list[CategoryItem]:
    """Devuelve la lista de categorías según el tipo ('expense' o 'income')."""
    if kind == "income":
        return INCOME_CATEGORIES
    return EXPENSE_CATEGORIES


def get_category_icon(kind: str, category_name: str) -> str:
    """Busca el ícono correspondiente a una categoría."""
    for item in get_categories_for_kind(kind):
        if item.name == category_name:
            return item.icon
    return "trending_up" if kind == "income" else "trending_down"
