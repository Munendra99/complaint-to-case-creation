"""Generate realistic sample complaint PDF for testing complaint-to-case intake."""

from __future__ import annotations

import pathlib
import sys

import pymupdf

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from engine import analyze_complaint, parse_uploaded_complaint


def build_sample_pdf(output_path: pathlib.Path) -> None:
    doc = pymupdf.open()

    page1_html = """
    <div style="font-family: Helvetica, Arial, sans-serif; font-size: 10.5pt; line-height: 1.48; color: #111;">
      <h2 style="margin:0 0 4px 0;">WRITTEN COMPLAINT &mdash; CYBER &amp; FINANCIAL FRAUD</h2>
      <p style="margin:0 0 12px 0; color:#444;">
        <strong>To:</strong> The Station House Officer, Andheri West Police Station, Mumbai &nbsp;|&nbsp;
        <strong>Date:</strong> 06-Apr-2025
      </p>
      <p>
        <strong>Subject:</strong> Complaint regarding fake technical support impersonation, remote-access cheating,
        and extortion demand of 950 USD after fraudulent transfer of Rs. 33,600 (400 USD).
      </p>
      <p>
        I, Suresh Deshpande, aged 31 years, IT Professional, residing at Flat 504, Surabhi Apartment, Lokhandwala
        Complex, Andheri West, Mumbai, Mobile: +91 9876543210, Aadhaar: 654387529135, PAN: ABCPD9254F, state as follows:
      </p>
      <p>
        On 02-Apr-2025 at around 11:00 AM, I received a phone call from +91 8556198369 by a person identifying himself
        as Michael Williams (claimed Employee ID: MS-42657), impersonating a Microsoft Certified Security Technician.
        He claimed my laptop was flagged for unauthorized foreign server connections and infected with
        Trojan.BankingStealerPro malware.
      </p>
      <p>
        He instructed me to message his Telegram handle Security_Specialist_Mike and connected remotely via TeamViewer.
        Showing fabricated banking security alerts, he induced me to purchase a fake Standard Security Recovery Package
        worth 400 USD (Rs. 33,600). Fearing immediate loss of my savings, I transferred Rs. 33,600 to Bank Account No.
        92399810381883 (IFSC: HSBC0400002) held in the name of TechSecure Solutions Ltd. and UPI ID techsec.pay@okicici.
      </p>
      <p>
        Afterwards, I received a payment receipt email from tecsecsol30@gmail.com listing website www.mstechsol.com.
        Three days later, on 05-Apr-2025, the suspect called again from +91 8556198369 and threatened that my banking
        credentials would be compromised and leaked unless I paid an additional 950 USD for an Enterprise Network
        Protection Suite. Witness Rajesh Kulkarni (+91 9820445566), my colleague, verified the call logs and email
        receipt with me.
      </p>
      <p>
        Kindly register an FIR under BNS 2023 and IT Act 2000, freeze the suspect bank account, and take necessary legal action.
      </p>
      <p style="margin-top:18px;">Yours faithfully,<br/><strong>Suresh Deshpande</strong> (+91 9876543210)</p>
    </div>
    """

    page2_html = """
    <div style="font-family: Helvetica, Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #111;">
      <h3 style="margin:0 0 8px 0;">ANNEXURE A &mdash; DIGITAL IDENTIFIERS &amp; TRANSACTION LOG</h3>
      <table border="1" cellspacing="0" cellpadding="6" style="width:100%; border-collapse:collapse; font-size:9.5pt;">
        <tr style="background:#f0f4f8;">
          <th align="left">Attribute</th>
          <th align="left">Extracted Detail</th>
          <th align="left">Context</th>
        </tr>
        <tr><td>Complainant</td><td>Suresh Deshpande (Age 31)</td><td>+91 9876543210 | Aadhaar: 654387529135 | PAN: ABCPD9254F</td></tr>
        <tr><td>Suspect</td><td>Michael Williams (MS-42657)</td><td>Caller +91 8556198369 | Telegram: Security_Specialist_Mike</td></tr>
        <tr><td>Witness</td><td>Rajesh Kulkarni</td><td>+91 9820445566 (verified call logs and email)</td></tr>
        <tr><td>Bank Account</td><td>92399810381883 (HSBC Bank)</td><td>IFSC: HSBC0400002 | Beneficiary: TechSecure Solutions Ltd.</td></tr>
        <tr><td>UPI / Email / Web</td><td>techsec.pay@okicici</td><td>Email: tecsecsol30@gmail.com | Web: www.mstechsol.com</td></tr>
        <tr><td>Financial Loss</td><td>Rs. 33,600 (400 USD)</td><td>Additional 950 USD extortion demand on 05-Apr-2025</td></tr>
      </table>
      <p style="margin-top:14px;">
        <strong>Attached Supporting Evidence:</strong> Screenshot of Telegram chat, TeamViewer session log,
        bank transfer receipt, and email header from tecsecsol30@gmail.com.
      </p>
    </div>
    """

    p1 = doc.new_page()
    p1.insert_htmlbox(pymupdf.Rect(42, 42, 553, 790), page1_html)
    p2 = doc.new_page()
    p2.insert_htmlbox(pymupdf.Rect(42, 42, 553, 790), page2_html)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)


if __name__ == "__main__":
    out = ROOT_DIR / "samples" / "sample_cyber_fraud_complaint.pdf"
    build_sample_pdf(out)
    raw = out.read_bytes()
    text, fmt, qual = parse_uploaded_complaint(file_bytes=raw, filename=out.name)
    prop = analyze_complaint(raw_text=text, source_format=fmt, quality=qual, use_llm=False)
    print("saved:", out, "bytes:", len(raw))
    print("readable:", qual.readable, "completeness:", qual.completeness_score)
    print("text_len:", len(text))
    print("people:", [(p.name, p.role) for p in prop.people])
    print("identifiers:", [(i.kind, i.value) for i in prop.identifiers])
    print("sections:", [(s.section_code, s.bucket, s.probability) for s in prop.legal_sections])
    print("outcome:", prop.outcome.recommended_outcome)
