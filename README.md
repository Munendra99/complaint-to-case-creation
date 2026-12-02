# AI-Powered Complaint-to-Case Creation

Isolated Enterprise GovTech MVP for **AI-powered complaint intake, BNS 2023 legal section recommendation, and human-in-the-loop case creation**.

## Implemented Capabilities
- **Multi-Format Intake (`engine/ingest.py`):** Supports text, Word (`.docx`), PDF, image scans, and audio recordings, with readability & completeness checks.
- **Grounded Extraction (`engine/analyzer.py`):** Extracts complainants, suspects, witnesses, minors/juveniles, phone numbers, UPI IDs, bank accounts, IFSC, PAN, vehicle numbers, and case facts anchored to exact source character offsets.
- **BNS 2023 Legal Recommendation (`engine/bns_catalog.py`):** Categorizes sections into `Going In`, `May Also Apply`, `May Be Added Later`, and `Considered but Not Applied` with probability labels, ingredients, punishment, and cognizable/bailable classification.
- **8-Outcome Decision Matrix:** Evaluates `Register FIR`, `FIR after one check`, `Enquiry first`, `NC report`, `Close`, `Juvenile Justice Board`, `Inquest first`, and `More facts needed` with counter-reasoning for all 7 non-selected options.
- **Human-in-the-Loop Governance (`storage.py`, `static/`):** Officers must verify, edit/reject with reasons, and sign off before case creation. Generates a Case Creation Summary (added vs. excluded items), full Audit Trail, and live PM KPIs (`/api/metrics`).

## Run Locally
```bash
cd complaint-to-case-creation
pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8010
```
Then open `http://127.0.0.1:8010`.

## Run Tests
```bash
cd complaint-to-case-creation
python -m pytest tests/test_case_intake.py -v
```
