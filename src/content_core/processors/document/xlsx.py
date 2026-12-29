import asyncio
from functools import partial

from openpyxl import load_workbook  # type: ignore

from content_core.common.exceptions import FileOperationError
from content_core.logging import logger


async def extract_xlsx_content(file_path, max_rows=10000, max_cols=100):
    """Extract content from XLSX file"""

    def _extract():
        try:
            wb = load_workbook(file_path, data_only=True)
            content = []

            # A chart sheet holds a chart and no cells.
            for chart_sheet in wb.chartsheets:
                logger.warning(f"Skipping XLSX chart sheet {chart_sheet.title!r}")
            if not wb.worksheets:
                raise ValueError("no worksheet to read")

            for ws in wb.worksheets:
                content.append(f"\n# Sheet: {ws.title}\n")

                # Get the maximum row and column with data
                max_row = min(ws.max_row, max_rows)
                max_col = min(ws.max_column, max_cols)

                # Create markdown table header
                headers = []
                for col in range(1, max_col + 1):
                    cell_value = ws.cell(row=1, column=col).value
                    headers.append(str(cell_value) if cell_value is not None else "")

                content.append("| " + " | ".join(headers) + " |")
                content.append("| " + " | ".join(["---"] * len(headers)) + " |")

                # Add table content
                for row in range(2, max_row + 1):
                    row_data = []
                    for col in range(1, max_col + 1):
                        cell_value = ws.cell(row=row, column=col).value
                        row_data.append(
                            str(cell_value) if cell_value is not None else ""
                        )
                    content.append("| " + " | ".join(row_data) + " |")

            return "\n".join(content)

        except FileNotFoundError:
            raise
        except Exception as e:
            raise FileOperationError(
                f"XLSX extraction failed for {file_path}: {e}"
            ) from e

    return await asyncio.get_event_loop().run_in_executor(None, partial(_extract))


async def get_xlsx_info(file_path):
    """Get XLSX metadata and content"""

    async def _get_info():
        try:
            wb = load_workbook(file_path, data_only=True)

            # Extract basic properties
            props = {
                "sheet_count": len(wb.sheetnames),
                "sheets": wb.sheetnames,
                "title": wb.properties.title,
                "creator": wb.properties.creator,
                "created": wb.properties.created,
                "modified": wb.properties.modified,
            }

            # Get document content
            content = await extract_xlsx_content(file_path)

            # Get workbook statistics
            stats = {
                "sheet_count": len(wb.sheetnames),
                "total_rows": sum(sheet.max_row for sheet in wb.worksheets),
                "total_columns": sum(sheet.max_column for sheet in wb.worksheets),
            }

            return {"metadata": props, "content": content, "statistics": stats}

        except Exception as e:
            logger.error(f"Failed to get XLSX info: {e}")
            return None

    return await _get_info()
