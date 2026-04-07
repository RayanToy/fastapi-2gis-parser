# -*- coding: utf-8 -*-
"""Сервис экспорта данных в Excel."""

import os
from typing import List
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
from fastapi.responses import FileResponse

from app.config import settings
from app.models.domain import FirmData


class ExcelExporter:
    """Класс для экспорта данных в Excel."""
    
    HEADERS = [
        'Город', 'Адрес', 'Расписание', 'Телефоны', 'Почта',
        'Сайт', 'VK', 'Youtube', 'OK', 'Telegram', 'Whatsapp',
        'Информация'
    ]
    
    COLUMN_WIDTHS = {
        'Город': 18, 'Адрес': 35, 'Расписание': 25,
        'Телефоны': 25, 'Почта': 30, 'Сайт': 40,
        'VK': 35, 'Youtube': 40, 'OK': 35,
        'Telegram': 35, 'Whatsapp': 40, 'Информация': 50
    }
    
    def __init__(self):
        self.export_dir = Path(settings.EXCEL_DIR)
        self.export_dir.mkdir(exist_ok=True)
    
    def export_to_file(self, task_id: str, firms: List[FirmData]) -> str:
        """Экспорт фирм в Excel файл."""
        filename = f"2gis_export_{task_id}.xlsx"
        filepath = self.export_dir / filename
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Данные"
        
        # Заголовки
        ws.append(self.HEADERS)
        
        # Установка ширины столбцов
        for idx, header in enumerate(self.HEADERS, 1):
            col_letter = ws.cell(row=1, column=idx).column_letter
            width = self.COLUMN_WIDTHS.get(header, 20)
            ws.column_dimensions[col_letter].width = width
        
        # Данные
        for firm in firms:
            values = [firm.to_dict().get(h, '') for h in self.HEADERS]
            ws.append(values)
            
            row_idx = ws.max_row
            for col_idx in range(1, len(self.HEADERS) + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.alignment = Alignment(
                    wrap_text=False,
                    vertical='center',
                    shrink_to_fit=False
                )
            ws.row_dimensions[row_idx].height = 15
        
        # Создание умной таблицы
        if ws.max_row > 1:
            last_col = ws.cell(row=1, column=len(self.HEADERS)).column_letter
            table_range = f"A1:{last_col}{ws.max_row}"
            
            table = Table(displayName="DataTable", ref=table_range)
            table.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium9",
                showFirstColumn=False,
                showLastColumn=False,
                showRowStripes=True,
                showColumnStripes=False
            )
            ws.add_table(table)
        
        wb.save(filepath)
        return str(filepath)
    
    def get_file_response(self, filepath: str) -> FileResponse:
        """Получение FileResponse для скачивания."""
        return FileResponse(
            path=filepath,
            filename=os.path.basename(filepath),
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    
    def delete_file(self, filepath: str) -> None:
        """Удаление файла."""
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
        except Exception:
            pass


# Глобальный экземпляр экспортера
exporter = ExcelExporter()

