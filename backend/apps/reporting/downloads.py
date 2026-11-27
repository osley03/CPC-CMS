import csv
from io import BytesIO

from django.http import FileResponse, HttpResponse
from openpyxl import Workbook
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer


def export(report, output):
    rows = [("Metric", "Value"), *report["totals"].items(),
            ("Active cases with past due task dates", report["cases_with_past_due_task_dates"]),
            ("Satisfaction responses", report["surveys"]["responses"]),
            ("Overall satisfaction mean", report["surveys"]["overall"]),
            ("Communication mean", report["surveys"]["communication"]),
            ("Resolution mean", report["surveys"]["resolution"]),
            ("Province", "Complaints received"), *((row["province"], row["received"]) for row in report["provincial"]),
            ("Date", "Complaints received"), *((str(row["day"]), row["received"]) for row in report["daily"])]
    prefix = f"operations-{report['start']}-{report['end']}"
    if output == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{prefix}.csv"'
        csv.writer(response).writerows(rows)
        return response
    buffer = BytesIO()
    if output == "xlsx":
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Operations"
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = "A2"
        sheet.column_dimensions["A"].width = 46
        workbook.save(buffer)
        content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        styles = getSampleStyleSheet()
        document = SimpleDocTemplate(buffer, title="ICPCMS operations report")
        document.build([
            Paragraph("ICPCMS operations report", styles["Title"]),
            Paragraph(f"Complaints received {report['start']} through {report['end']} (Harare time).", styles["Normal"]),
            Spacer(1, 12), LongTable(rows, colWidths=(290, 120), repeatRows=1),
        ])
        content_type = "application/pdf"
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=f"{prefix}.{output}", content_type=content_type)
