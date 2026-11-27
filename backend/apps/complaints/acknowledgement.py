from io import BytesIO
from xml.sax.saxutils import escape

from django.http import FileResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework.decorators import action

from .models import AcknowledgementDownload


def acknowledgement_pdf(case):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#142B45")
    document = SimpleDocTemplate(buffer, pagesize=A4, title="ICPCMS complaint acknowledgement")
    date = timezone.localtime(case.created_at).strftime("%d %B %Y")
    rows = [
        ("Complaint reference", str(case.reference)),
        ("Acknowledgement reference", f"ACK-{case.reference}"),
        ("Date received", date),
        ("Subject", case.subject),
        ("Supplier", case.supplier),
        ("Province", case.get_province_display()),
        ("Intake channel", case.get_source_display()),
    ]
    table = Table([[Paragraph(escape(label), styles["BodyText"]), Paragraph(escape(value), styles["BodyText"])]
                   for label, value in rows], colWidths=(145, 310), hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F1EC")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#D2DED8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    document.build([
        Paragraph("ICPCMS", styles["Heading2"]),
        Paragraph("Complaint acknowledgement", styles["Title"]),
        Paragraph("Keep the complaint reference to follow updates in your account.", styles["BodyText"]),
        Spacer(1, 12), table, Spacer(1, 12),
        Paragraph("This document confirms receipt within the ICPCMS platform.", styles["BodyText"]),
    ])
    buffer.seek(0)
    return buffer


class AcknowledgementActions:
    @action(detail=True, methods=["get"])
    def acknowledgement(self, request, reference=None):
        complaint = self.get_object()
        content = acknowledgement_pdf(complaint)
        AcknowledgementDownload.objects.create(complaint=complaint, actor=request.user)
        return FileResponse(content, as_attachment=True, filename=f"ACK-{complaint.reference}.pdf",
                            content_type="application/pdf")
