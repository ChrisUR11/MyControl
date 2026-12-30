"""Exportación de movimientos del mes a archivo CSV compatible con Excel."""

from __future__ import annotations

import csv
import io

from app.services.transaction_service import Transaction


def build_transactions_csv_bytes(transactions: list[Transaction]) -> bytes:
    """Genera un CSV con BOM UTF-8 incluyendo moneda original y tipo de cambio."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Fecha",
            "Tipo",
            "Categoría",
            "Detalle",
            "Medio de pago",
            "Moneda registrada",
            "Monto registrado",
            "Tipo de cambio Hacienda",
            "Monto en colones (CRC)",
        ]
    )

    for tx in transactions:
        tipo_lbl = "Entrada" if tx.kind == "income" else "Gasto"
        signed_crc = tx.amount if tx.kind == "income" else -tx.amount
        crc_str = (
            f"{int(signed_crc)}"
            if float(signed_crc).is_integer()
            else f"{signed_crc:.2f}"
        )
        orig_curr = tx.original_currency or "CRC"
        orig_val = tx.original_amount if tx.original_amount > 0 else tx.amount
        orig_str = (
            f"{orig_val:.2f}"
            if orig_curr == "USD" or not float(orig_val).is_integer()
            else f"{int(orig_val)}"
        )
        rate_str = f"{tx.exchange_rate:.2f}" if orig_curr == "USD" else "1"

        writer.writerow(
            [
                tx.tx_date,
                tipo_lbl,
                tx.category,
                tx.description or tx.category,
                tx.payment_method,
                orig_curr,
                orig_str,
                rate_str,
                crc_str,
            ]
        )

    return buffer.getvalue().encode("utf-8-sig")
