import io
import csv
from datetime import datetime
from typing import Optional
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from . import core


HEADER_FILL = PatternFill("solid", fgColor="1E293B")
SUBHEADER_FILL = PatternFill("solid", fgColor="334155")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
TOTAL_FILL = PatternFill("solid", fgColor="E2E8F0")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
META_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
DATA_FONT = Font(name="Calibri", size=10, bold=False, color="0F172A")
TOTAL_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")

THIN_SIDE = Side(style="thin", color="CBD5E1")
DOUBLE_BOTTOM = Side(style="double", color="0F172A")
CELL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
TOTAL_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=DOUBLE_BOTTOM)


def _style_sheet(ws, title: str, headers: list[str], rows: list[list], money_cols: set[int] | None = None, add_total_row: bool = False):
    money_cols = money_cols or set()
    ws.views.sheetView[0].showGridLines = True

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(headers), 1))
    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(len(headers), 1))
    ws["A2"] = f"Сформовано: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ws["A2"].font = META_FONT
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[2].height = 18

    header_row = 4
    ws.row_dimensions[header_row].height = 22
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center" if col_idx in money_cols else "left", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER

    start_data_row = header_row + 1
    for r_offset, row_data in enumerate(rows):
        row_num = start_data_row + r_offset
        ws.row_dimensions[row_num].height = 20
        is_even = r_offset % 2 == 1
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = DATA_FONT
            cell.border = CELL_BORDER
            if is_even:
                cell.fill = ZEBRA_FILL
            if col_idx in money_cols:
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    last_data_row = start_data_row + len(rows) - 1
    if add_total_row and len(rows) > 0:
        total_row = last_data_row + 1
        ws.row_dimensions[total_row].height = 22
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=total_row, column=col_idx)
            cell.font = TOTAL_FONT
            cell.fill = TOTAL_FILL
            cell.border = TOTAL_BORDER
            if col_idx == 1:
                cell.value = "Разом"
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif col_idx in money_cols:
                col_letter = get_column_letter(col_idx)
                cell.value = f"=SUM({col_letter}{start_data_row}:{col_letter}{last_data_row})"
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")

    for col_idx in range(1, len(headers) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = len(str(headers[col_idx - 1]))
        for r in range(header_row + 1, ws.max_row + 1):
            v = ws.cell(row=r, column=col_idx).value
            if v is not None:
                s = str(v)
                if s.startswith("="):
                    s = "999,999.00"
                max_len = max(max_len, min(len(s), 45))
        ws.column_dimensions[col_letter].width = max_len + 5


async def build_xlsx_bytes(days: Optional[int] = None) -> bytes:
    wb = openpyxl.Workbook()

    clients = await core.q("SELECT * FROM clients ORDER BY id DESC")
    ws_clients = wb.active
    ws_clients.title = "Клієнти"
    client_headers = ["ID", "ПІБ", "Username", "Телефон", "Місто", "Відділення", "ТТН", "Статус", "Товар", "Сума", "Виплата", "Створено"]
    client_rows = [
        [
            c["id"],
            c["fio"] or "",
            c["username"] or "",
            c["phone"] or "",
            c["city"] or "",
            c["branch"] or "",
            c["ttn"] or "",
            c["status"] or "",
            c["product_id"] or "",
            float(c["price"] or 0),
            float(c["payout"] or 0),
            c["created"] or "",
        ]
        for c in clients
    ]
    _style_sheet(ws_clients, "Заявки та клієнти", client_headers, client_rows, money_cols={10, 11}, add_total_row=True)

    products = await core.q("SELECT * FROM products ORDER BY id ASC")
    ws_prod = wb.create_sheet(title="Товари")
    prod_headers = ["ID", "Назва", "Ціна", "Виплата", "Залишок"]
    prod_rows = [
        [
            p["id"],
            p["name"] or "",
            float(p["price"] or 0),
            float(p["payout"] or 0),
            int(p["stock"] or 0),
        ]
        for p in products
    ]
    _style_sheet(ws_prod, "Каталог товарів", prod_headers, prod_rows, money_cols={3, 4}, add_total_row=False)

    ledger = await core.q("SELECT * FROM ledger ORDER BY id DESC")
    ws_ledger = wb.create_sheet(title="Баланс")
    ledger_headers = ["ID", "Співробітник ID", "Клієнт ID", "Тип", "Сума", "Коментар", "Час"]
    ledger_rows = [
        [
            l["id"],
            l["staff_id"] or "",
            l["client_id"] or "",
            l["kind"] or "",
            float(l["amount"] or 0),
            l["comment"] or "",
            l["ts"] or "",
        ]
        for l in ledger
    ]
    _style_sheet(ws_ledger, "Операції по балансу", ledger_headers, ledger_rows, money_cols={5}, add_total_row=True)

    staff = await core.q("SELECT * FROM users ORDER BY id ASC")
    ws_staff = wb.create_sheet(title="Команда")
    staff_headers = ["ID", "Ім'я", "Username", "Роль", "Ставка"]
    staff_rows = [
        [
            u["id"],
            u["name"] or "",
            u["username"] or "",
            u["role"] or "",
            float(u["rate"] or 0),
        ]
        for u in staff
    ]
    _style_sheet(ws_staff, "Учасники команди", staff_headers, staff_rows, money_cols={5}, add_total_row=False)

    stats = await core.stats(days=days)
    ws_stats = wb.create_sheet(title="Звіт")
    ws_stats.views.sheetView[0].showGridLines = True
    ws_stats["A1"] = f"Зведена статистика ({f'за {days} дн.' if days else 'за весь час'})"
    ws_stats["A1"].font = TITLE_FONT
    ws_stats["A2"] = f"Сформовано: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ws_stats["A2"].font = META_FONT

    summary_rows = [
        ["Клієнтів усього", stats.get("clients", 0)],
        ["Успішних продажів", stats.get("sales", 0)],
        ["Конверсія (%)", stats.get("conv", 0)],
        ["Прибуток", stats.get("profit", 0)],
    ]
    ws_stats["A4"] = "Показник"
    ws_stats["B4"] = "Значення"
    for col_idx in (1, 2):
        c = ws_stats.cell(row=4, column=col_idx)
        c.font = HEADER_FONT
        c.fill = HEADER_FILL
        c.border = CELL_BORDER
    for idx, (k, v) in enumerate(summary_rows, start=5):
        c1 = ws_stats.cell(row=idx, column=1, value=k)
        c2 = ws_stats.cell(row=idx, column=2, value=v)
        c1.font = DATA_FONT
        c2.font = DATA_FONT
        c1.border = CELL_BORDER
        c2.border = CELL_BORDER
        if idx == 8:
            c2.number_format = "#,##0.00"
    ws_stats.column_dimensions["A"].width = 28
    ws_stats.column_dimensions["B"].width = 20

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def build_csv_bytes() -> bytes:
    clients = await core.q("SELECT * FROM clients ORDER BY id DESC")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "fio", "username", "phone", "city", "branch", "ttn", "status", "product_id", "price", "payout", "created"])
    for c in clients:
        writer.writerow([
            c["id"],
            c["fio"] or "",
            c["username"] or "",
            c["phone"] or "",
            c["city"] or "",
            c["branch"] or "",
            c["ttn"] or "",
            c["status"] or "",
            c["product_id"] or "",
            c["price"] or 0,
            c["payout"] or 0,
            c["created"] or "",
        ])
    return buf.getvalue().encode("utf-8-sig")
