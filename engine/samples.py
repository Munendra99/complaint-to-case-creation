"""Sample case brief facts covering key complaint intake workflows and outcomes."""

from __future__ import annotations

SAMPLE_COMPLAINTS: list[dict[str, str]] = [
    {
        "id": "upi_job_fraud",
        "title": "UPI & Fake HR Job Offer Scam",
        "format": "text",
        "intake_mode": "new_complaint",
        "expected_outcome": "Register FIR",
        "text": (
            "To, The Station House Officer, Andheri West Police Station, Mumbai.\n"
            "Subject: Complaint regarding online job fraud and cheating of Rs. 1,45,000.\n\n"
            "I, Rohan Deshmukh, aged 29 years, residing at Flat 402, Versova Link Road, Andheri West, "
            "Mobile: +91 9820411223, Email: rohan.deshmukh@gmail.com, state that on 18-Nov-2026 I received a WhatsApp "
            "message from phone number 9167889900 by a person identifying himself as Vikram Malhotra, claiming to be "
            "an HR Manager at TechNova Logistics.\n\n"
            "He impersonated a company official and sent a fake offer letter and phishing payment link, dishonestly inducing "
            "me to pay registration, laptop deposit, and KYC verification fees. Between 19-Nov-2026 and 22-Nov-2026, I "
            "transferred Rs. 1,45,000 across three transactions to UPI ID vikram.hrpay@okicici and Bank Account No. "
            "50100488291044 (IFSC: HDFC0001245). Witness Neha Kulkarni (my sister, +91 9820411224) was present during the "
            "final call.\n\n"
            "When I questioned the delay, the suspect threatened me on WhatsApp that he would misuse my submitted PAN "
            "ABCDE1234F and block my refund unless I paid another Rs. 25,000. His mobile is now switched off. Kindly "
            "register an FIR and freeze the suspect bank account."
        ),
    },
    {
        "id": "jewellery_theft_scuffle",
        "title": "Jewellery Showroom Theft & Weapon Scuffle",
        "format": "scanned_document",
        "intake_mode": "new_complaint",
        "expected_outcome": "Register FIR",
        "text": (
            "Complaint submitted by Meera Jewels Pvt Ltd through Manager Suresh Nair (aged 44, +91 9819554321) "
            "at Lokhandwala Market, Andheri.\n\n"
            "On 28-Nov-2026 at around 7:40 PM, two unknown suspects entered our showroom. One suspect, later identified "
            "by staff witness Deepak Verma (+91 9769001122) as Imran Shaikh, distracted the counter salesperson while the "
            "second suspect stole two gold chains worth Rs. 2,80,000 from the display tray.\n\n"
            "When security guard Ramesh Yadav tried to stop them at the exit, Imran Shaikh pushed him and hit his left "
            "arm with an iron rod, causing bleeding and a suspected fracture, before both suspects fled on a black "
            "motorcycle bearing registration MH-02-DZ-4819. CCTV footage of the shop entrance is preserved. Please take "
            "necessary legal action."
        ),
    },
    {
        "id": "juvenile_shoplifting",
        "title": "Minor / Juvenile Electronic Store Theft",
        "format": "word_document",
        "intake_mode": "new_complaint",
        "expected_outcome": "Juvenile Justice Board",
        "text": (
            "Complainant: Rajeshwari Patel, Store Supervisor, PixelMart Electronics, Bandra (+91 9821123456).\n\n"
            "On 30-Nov-2026 at 4:15 PM, a boy aged 15 years, Master Aarav K. (school ID verified as 15-year-old minor, "
            "child in conflict with law), was caught near the exit with two wireless earbuds worth Rs. 14,500 concealed "
            "in his school backpack without billing. Store security witness Sanjay More (+91 9821100998) recovered the "
            "items at the gate. His father Mahesh K. (+91 9821998877) was informed and reached the station. Requesting "
            "lawful action as per juvenile procedure."
        ),
    },
    {
        "id": "neighbour_verbal_nc",
        "title": "Neighbourhood Parking Verbal Dispute (NC)",
        "format": "text",
        "intake_mode": "new_complaint",
        "expected_outcome": "NC report",
        "text": (
            "Complainant: Anita Joshi, aged 52, Flat 101, Gulmohar CHS, Dadar (+91 9833001122).\n\n"
            "On 01-Dec-2026 at 9:10 AM, my neighbour Mr. Prakash Sawant (+91 9833445566) shouted at me in the society "
            "parking area over parking my scooter near his pillar. He used abusive words and intentionally insulted me "
            "in front of society watchman Mohan Lal, causing a verbal quarrel. No physical assault took place, no injury "
            "was caused, and no property was damaged or stolen. I want this incident placed on police record so it does "
            "not escalate."
        ),
    },
    {
        "id": "suspicious_death_inquest",
        "title": "Unexplained / Suspicious Death Report",
        "format": "recording",
        "intake_mode": "new_complaint",
        "expected_outcome": "Inquest first",
        "text": (
            "Transcript of emergency call by Complainant: Dr. Kavita Menon, Duty Medical Officer / Society Secretary, "
            "Powai (+91 9920112233).\n\n"
            "At 6:30 AM today, 02-Dec-2026, resident Harish Tiwari (male, aged 38) was found dead inside his locked "
            "bedroom at Flat 904, Lakeview Residency. There is no suicide note visible so far, and no external witness "
            "saw anyone enter the flat overnight. Cause of death is currently unknown and appears to be an unnatural "
            "or suspicious death. Immediate police presence, inquest panchnama, and post-mortem examination are requested."
        ),
    },
    {
        "id": "unreadable_incomplete_scan",
        "title": "Incomplete / Partially Unreadable Handwritten Scan",
        "format": "image",
        "intake_mode": "new_complaint",
        "expected_outcome": "More facts needed",
        "text": (
            "Handwritten complaint scan (low contrast): ...some money issue happened last month near station... "
            "[illegible handwriting 3 lines] ...person maybe named Raju took something... no phone number or date "
            "legible... please check..."
        ),
    },
]
