"""Run the primary HTTP workflow against a running fictional-data development instance."""

import json
import os
from http.cookiejar import CookieJar
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = "http://127.0.0.1:" + os.getenv("ICPCMS_UI_PORT", "5173")
DEMO_PASSWORD = "Fictional-ICPCMS-2026!"


class BrowserSession:
    def __init__(self, role):
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))
        self.call("session/")
        self.call("login/", {"email": f"{role}@demo.example", "password": DEMO_PASSWORD})

    def stage_pdf(self):
        csrf = next(cookie.value for cookie in self.cookies if cookie.name == "csrftoken")
        boundary = "ICPCMSFictionalSmokeBoundary"
        content = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"smoke-receipt.pdf\"\r\n"
            f"Content-Type: application/pdf\r\n\r\n%PDF-1.7\nFictional attachment\r\n--{boundary}--\r\n"
        ).encode()
        request = Request(BASE + "/api/v1/complaints/draft-evidence/", data=content,
                          headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                                   "X-CSRFToken": csrf, "Origin": BASE})
        with self.opener.open(request, timeout=15) as response:
            assert json.loads(response.read())["state"] == "pending"

    def call(self, path, body=None, *, binary=False):
        headers = {"Accept": "application/json"}
        if body is not None:
            csrf = next(cookie.value for cookie in self.cookies if cookie.name == "csrftoken")
            headers.update({"Content-Type": "application/json", "X-CSRFToken": csrf, "Origin": BASE})
            body = json.dumps(body).encode()
        with self.opener.open(Request(BASE + "/api/v1/" + path, data=body, headers=headers), timeout=15) as response:
            content = response.read()
            if binary:
                return content
            return json.loads(content) if content else None


def main():
    consumer = BrowserSession("consumer")
    intake = BrowserSession("intake")
    supervisor = BrowserSession("supervisor")
    officer = BrowserSession("officer")
    compliance = BrowserSession("compliance")

    draft = consumer.call("complaints/draft/", {
        "contact_email": "consumer@demo.example", "preferred_contact": "email", "supplier": "Fictional Test Supplier",
        "province": "harare", "category": "Product quality", "subject": "Fictional acceptance test",
        "description": "Illustrative toaster broke after one use.", "contacted_supplier": False, "remedy_type": "refund",
        "requested_remedy": "USD 25 refund", "privacy_acknowledged": True, "accuracy_declared": True,
        "amount": "25.00", "currency": "USD",
    })
    consumer.stage_pdf()
    submitted = consumer.call("complaints/submit-draft/", {"id": draft["id"]})
    assert consumer.call("complaints/submit-draft/", {"id": draft["id"]}) == submitted
    reference = submitted["reference"]
    case = f"complaints/{reference}/"
    assert consumer.call(case + "evidence/")["results"][0]["filename"] == "smoke-receipt.pdf"
    assert consumer.call(case + "acknowledgement/", binary=True).startswith(b"%PDF-")

    information = intake.call(case + "activity/", {
        "kind": "information_request", "subject": "Verify amount", "body": "What price was paid?",
    })
    consumer.call(case + "activity/", {"kind": "information_response", "subject": "Price verified",
                                       "body": "25 USD", "reply_to": information["id"]})
    intake.call(case + "advance/", {"target": "accepted"})
    officer_id = next(
        candidate["id"] for candidate in supervisor.call(case)["officers"]
        if candidate["username"] == "officer@demo.example"
    )
    supervisor.call(case + "advance/", {"target": "assigned", "officer": officer_id})
    officer.call(case + "advance/", {"target": "investigating"})
    remedy = officer.call(case + "remedies/", {
        "kind": "refund", "description": "Refund the fictional payment",
        "amount": "25", "currency": "USD", "deadline": "2027-01-15",
    })
    officer.call(case + "advance/", {"target": "proposed", "note": "Fictional purchase confirmed"})
    supervisor.call(case + "advance/", {"target": "approved"})
    compliance.call(case + f"remedies/{remedy['id']}/assess/", {"finding": "verified", "note": "Fictional test evidence"})
    compliance.call(case + "advance/", {"target": "verified", "note": "All obligations verified"})
    consumer.call(case + "activity/", {"kind": "remedy_confirmation", "subject": "Fictional payment received", "body": "Confirmed"})
    consumer.call(case + "survey/", {"overall": 5, "communication": 5, "resolution": 5})
    supervisor.call(case + "advance/", {"target": "closed", "note": "Fictional closure approval"})
    assert consumer.call(case)["status"] == "closed"
    assert consumer.call("notices/")["count"] > 0
    assert supervisor.call("reports/operations/")["totals"]["closed"] > 0
    assert supervisor.call("reports/operations/?download=xlsx", binary=True).startswith(b"PK")
    assert supervisor.call("reports/operations/?download=pdf", binary=True).startswith(b"%PDF-")
    assert b"remedy_verified" in supervisor.call("reports/operations/?download=csv", binary=True)
    print(f"Verified development complaint flow through closure, reporting and exports. Reference {reference}")


if __name__ == "__main__":
    main()
