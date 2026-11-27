import csv
import hashlib
from io import BytesIO, StringIO
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import Role
from .models import ImportBatch, Organisation, StakeholderRecord

COLUMNS = ("external_reference", "province", "category", "supplier", "description")
MAX_BYTES = 1024 * 1024
MAX_ROWS = 250


def extract_rows(content, suffix):
    if suffix == ".csv":
        yield from csv.reader(StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
        return
    if suffix != ".xlsx":
        raise ValidationError("Use a UTF-8 CSV or XLSX workbook.")
    with ZipFile(BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > 90 or sum(entry.file_size for entry in entries) > 12 * MAX_BYTES:
            raise ValidationError("The workbook exceeds the uncompressed file limits.")
    workbook = load_workbook(BytesIO(content), read_only=True, data_only=False, keep_links=False)
    try:
        if len(workbook.worksheets) != 1:
            raise ValidationError("The workbook must contain one worksheet.")
        for cells in workbook.worksheets[0].iter_rows(max_col=len(COLUMNS) + 1):
            if any(cell.data_type == "f" for cell in cells if hasattr(cell, "data_type")):
                raise ValidationError("Replace formulas with plain text values before importing.")
            values = ["" if cell.value is None else str(cell.value) for cell in cells]
            yield values if values[-1] else values[:-1]
    finally:
        workbook.close()


class PartnerImports:
    @action(detail=False, methods=["get"], url_path="template")
    def template(self, request):
        if not request.user.grants.filter(role=Role.STAKEHOLDER).exists():
            raise PermissionDenied()
        kind = request.query_params.get("download", "csv")
        if kind == "csv":
            output = HttpResponse(content_type="text/csv; charset=utf-8")
            output["Content-Disposition"] = 'attachment; filename="stakeholder-records.csv"'
            csv.writer(output).writerow(COLUMNS)
            return output
        if kind != "xlsx":
            raise ValidationError("Select CSV or XLSX.")
        buffer = BytesIO()
        workbook = Workbook()
        workbook.active.append(COLUMNS)
        workbook.save(buffer)
        buffer.seek(0)
        return FileResponse(buffer, as_attachment=True, filename="stakeholder-records.xlsx",
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser, FormParser], url_path="import")
    def import_records(self, request):
        from .api import memberships

        organisation_id = str(request.data.get("organisation", ""))
        if not organisation_id.isascii() or not organisation_id.isdecimal() or len(organisation_id) > 18:
            raise ValidationError("Select your organisation.")
        if not memberships(request.user, Role.STAKEHOLDER).filter(organisation_id=organisation_id).exists():
            raise PermissionDenied()
        upload = request.FILES.get("file")
        if upload is None or not 0 < upload.size <= MAX_BYTES:
            raise ValidationError("Select a non-empty spreadsheet no larger than 1 MiB.")
        content = upload.read(MAX_BYTES + 1)
        digest = hashlib.sha256(content).hexdigest()
        commit = request.data.get("confirm") == "true"
        if commit and request.data.get("digest") != digest:
            raise ValidationError("Preview this exact file before submitting.")
        errors = []
        validated = []
        references = set()
        try:
            rows = extract_rows(content, Path(upload.name).suffix.lower())
            header = next(rows, None)
            if header is None or tuple(header) != COLUMNS:
                raise ValidationError("Use the supplied spreadsheet template and keep its header row.")
            for number, row in enumerate(rows, start=2):
                if number > MAX_ROWS + 1:
                    raise ValidationError(f"Each batch can contain at most {MAX_ROWS} records.")
                if not any(row):
                    continue
                if len(row) != len(COLUMNS):
                    errors.append({"row": number, "message": "Unexpected number of columns."})
                    continue
                values = dict(zip(COLUMNS, row))
                reference = values["external_reference"].strip()
                if reference in references:
                    errors.append({"row": number, "message": "Duplicate external reference."})
                    continue
                if StakeholderRecord.objects.filter(organisation_id=organisation_id, external_reference=reference).exists():
                    errors.append({"row": number, "message": "Reference already submitted."})
                    continue
                serializer = self.get_serializer(data={**values, "organisation": organisation_id})
                if not serializer.is_valid():
                    messages = [f"{field}: {', '.join(items)}" for field, items in serializer.errors.items()]
                    errors.append({"row": number, "message": " ".join(messages)})
                    continue
                validated.append(serializer.validated_data)
                references.add(reference)
        except (UnicodeError, csv.Error, BadZipFile, InvalidFileException, KeyError, OSError, ParseError, ValueError) as error:
            raise ValidationError("The file could not be opened as a valid spreadsheet.") from error
        result = {"valid": len(validated), "errors": errors, "digest": digest}
        if not commit:
            return Response(result)
        if errors or not validated:
            raise ValidationError("Correct the preview errors and include at least one valid row.")
        try:
            with transaction.atomic():
                organisation = Organisation.objects.select_for_update().get(pk=organisation_id)
                if not memberships(request.user, Role.STAKEHOLDER).filter(organisation=organisation).exists():
                    raise PermissionDenied()
                batch = ImportBatch.objects.create(organisation=organisation, author=request.user, digest=digest,
                                                   total=len(validated))
                StakeholderRecord.objects.bulk_create([
                    StakeholderRecord(author=request.user, **values) for values in validated
                ])
        except IntegrityError as error:
            raise ValidationError("A reference was already submitted. Preview the file again.") from error
        return Response({**result, "batch": batch.pk}, status=201)
