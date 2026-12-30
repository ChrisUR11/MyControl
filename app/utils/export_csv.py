"""Exportación de movimientos del mes a archivo CSV compatible con Excel."""

from __future__ import annotations

import csv
import io

from app.services.transaction_service import Transaction


def build_transactions_csv_bytes(transactions: list[Transaction]) -> bytes:
    """Genera un CSV con BOM UTF-8 para que Excel en Windows respete tildes y ñ."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Fecha",
            "Tipo",
            "Categoría",
            "Detalle",
            "Medio de pago",
            "Monto (CRC)",
        ]
    )

    for tx in transactions:
        tipo_lbl = "Entrada" if tx.kind == "income" else "Gasto"
        signed_amount = tx.amount if tx.kind == "income" else -tx.amount
        amt_str = (
            f"{int(signed_amount)}"
            if float(signed_amount).is_integer()
            else f"{signed_amount:.2f}"
        )
        writer.writerow(
            [
                tx.tx_date,
                tipo_lbl,
                tx.category,
                tx.description or tx.category,
                tx.payment_method,
                amt_str,
            ]
        )

    # 'utf-8-sig' agrega el encabezado BOM para que Excel abra acentos directamente
    return buffer.getvalue().encode("utf-8-sig")
