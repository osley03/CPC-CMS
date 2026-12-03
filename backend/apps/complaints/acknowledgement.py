from io import BytesIO
from xml.sax.saxutils import escape

from django.http import FileResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework.decorators import action

from apps.accounts.access import has_administrator_permission
from .models import AcknowledgementDownload, ComplaintSummaryDownload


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


def complaint_summary_pdf(case):
    """A compact case brief for authorised operational use, never a public record."""
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#142B45")
    document = SimpleDocTemplate(buffer, pagesize=A4, title=f"ICPCMS complaint summary {case.reference}")
    rows = [
        ("Complaint reference", str(case.reference)),
        ("Status", case.get_status_display()),
        ("Consumer", case.consumer.username),
        ("Supplier", case.supplier),
        ("Province", case.get_province_display()),
        ("Assigned administrator", case.officer.username if case.officer else "Unassigned"),
        ("Submitted", timezone.localtime(case.created_at).strftime("%d %B %Y %H:%M")),
        ("Target date", case.due_at.strftime("%d %B %Y") if case.due_at else "Not set"),
    ]
    details = [
        Paragraph("ICPCMS", styles["Heading2"]),
        Paragraph("Controlled complaint summary", styles["Title"]),
        Paragraph("For authorised Consumer Protection Commission operational use only.", styles["BodyText"]), Spacer(1, 12),
        Table([[Paragraph(escape(label), styles["BodyText"]), Paragraph(escape(value), styles["BodyText"])] for label, value in rows], colWidths=(150, 305), hAlign="LEFT"), Spacer(1, 12),
        Paragraph("Complaint subject", styles["Heading3"]), Paragraph(escape(case.subject), styles["BodyText"]),
        Paragraph("Complaint description", styles["Heading3"]), Paragraph(escape(case.description).replace("\n", "<br/>"), styles["BodyText"]),
        Paragraph("Requested remedy", styles["Heading3"]), Paragraph(escape(case.requested_remedy).replace("\n", "<br/>"), styles["BodyText"]),
    ]
    details[4].setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F1EC")),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#D2DED8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    document.build(details)
    buffer.seek(0)
    return buffer


class ComplaintSummaryActions:
    @action(detail=True, methods=["get"], url_path="summary-document")
    def summary_document(self, request, reference=None):
        if not has_administrator_permission(request.user, "complaint_operations"):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Complaint operations permission is required.")
        complaint = self.get_object()
        ComplaintSummaryDownload.objects.create(complaint=complaint, actor=request.user)
        return FileResponse(complaint_summary_pdf(complaint), as_attachment=True,
                            filename=f"CPC-CASE-{complaint.reference}.pdf", content_type="application/pdf")
