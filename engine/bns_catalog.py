"""Bharatiya Nyaya Sanhita (BNS), 2023 and allied legal section knowledge base."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BnsRule:
    section_code: str
    act: str
    title: str
    punishment: str
    cognizable: str
    bailable: str
    triable_by: str
    keywords: tuple[str, ...]
    strong_keywords: tuple[str, ...]
    ingredients: tuple[str, ...]
    offence_label: str
    severity: str


BNS_CATALOG: tuple[BnsRule, ...] = (
    BnsRule(
        section_code="BNS 318(4)",
        act="BNS 2023",
        title="Cheating and dishonestly inducing delivery of property",
        punishment="Imprisonment up to 7 years and fine",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Magistrate of First Class",
        keywords=(
            "cheat", "cheated", "fraud", "scam", "upi", "transferred", "lakh",
            "fake", "deceived", "induced", "job offer", "refund", "kyc", "otp",
            "phishing", "impersonat", "payment link",
        ),
        strong_keywords=(
            "upi", "transferred", "fraud", "cheated", "scam", "otp", "kyc",
            "fake job", "refund scam", "payment link",
        ),
        ingredients=(
            "Deception or fraudulent representation made to the victim",
            "Dishonest inducement causing delivery of money or property",
            "Wrongful loss to complainant or wrongful gain to suspect",
        ),
        offence_label="Financial Cheating / Cyber Fraud",
        severity="High",
    ),
    BnsRule(
        section_code="IT Act 66D",
        act="IT Act 2000",
        title="Punishment for cheating by personation by using computer resource",
        punishment="Imprisonment up to 3 years and fine up to Rs. 1 lakh",
        cognizable="Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "whatsapp", "telegram", "instagram", "email", "website", "app",
            "upi", "online", "phone", "link", "caller", "profile", "impersonat",
            "bank official", "hr manager", "cyber",
        ),
        strong_keywords=(
            "impersonat", "fake profile", "whatsapp", "telegram", "phishing",
            "cyber", "bank official",
        ),
        ingredients=(
            "Use of a communication device or computer resource",
            "Cheating by personation (false identity/authority)",
            "Digital identifiers linking suspect account or handle",
        ),
        offence_label="Online Personation / Digital Fraud",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 316(2)",
        act="BNS 2023",
        title="Criminal breach of trust",
        punishment="Imprisonment up to 5 years, or fine, or both",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Magistrate of First Class",
        keywords=(
            "entrusted", "deposit", "advance", "custody", "misappropriated",
            "agent", "employee", "accountant", "collection", "refused to return",
            "kept the cash", "goldsmith",
        ),
        strong_keywords=("entrusted", "misappropriated", "refused to return"),
        ingredients=(
            "Property or money lawfully entrusted to the accused",
            "Dishonest misappropriation or conversion to own use",
            "Violation of legal or contractual trust",
        ),
        offence_label="Criminal Breach of Trust",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 303(2)",
        act="BNS 2023",
        title="Theft",
        punishment="Imprisonment up to 3 years, or fine, or both (enhanced on repeat)",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "stole", "stolen", "theft", "snatched", "pickpocket",
            "shoplift", "took away", "gold chain", "wallet", "earbuds",
            "jewellery", "concealed",
        ),
        strong_keywords=("stole", "stolen", "theft", "shoplift", "snatched"),
        ingredients=(
            "Dishonest intention to take movable property",
            "Property moved out of possession of complainant without consent",
            "Identifiable movable item or value stated",
        ),
        offence_label="Theft of Movable Property",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 304",
        act="BNS 2023",
        title="Snatching",
        punishment="Imprisonment up to 3 years and fine",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Any Magistrate",
        keywords=("snatch", "snatched", "pulled", "grabbed", "fled on bike", "chain"),
        strong_keywords=("snatch", "snatched", "fled on bike"),
        ingredients=(
            "Sudden, quick, or forcible seizing of movable property",
            "Taking from person or immediate possession of victim",
        ),
        offence_label="Forcible Snatching",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 305",
        act="BNS 2023",
        title="Theft in a dwelling house, or means of transportation or place of worship",
        punishment="Imprisonment up to 7 years and fine",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "lock broken", "broke into", "dwelling", "showroom",
            "stole", "stolen", "theft", "from the display",
        ),
        strong_keywords=("lock broken", "broke into", "showroom", "dwelling"),
        ingredients=(
            "Commission of theft inside a dwelling house, shop, or vehicle",
            "Unlawful entry or breach of premises",
        ),
        offence_label="Theft in Dwelling / Commercial Premises",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 115(2)",
        act="BNS 2023",
        title="Voluntarily causing hurt",
        punishment="Imprisonment up to 1 year, or fine up to Rs. 10,000, or both",
        cognizable="Non-Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "hit", "slapped", "punched", "beaten", "assault", "assaulted", "pushed",
            "hurt", "injured", "injury", "bruise", "bleeding", "scuffle", "kicked",
        ),
        strong_keywords=("slapped", "punched", "beaten", "assaulted", "bleeding"),
        ingredients=(
            "Bodily pain, disease, or infirmity caused to victim",
            "Voluntary physical act with knowledge/intention to cause hurt",
        ),
        offence_label="Physical Assault / Voluntarily Causing Hurt",
        severity="Medium",
    ),
    BnsRule(
        section_code="BNS 118(1)",
        act="BNS 2023",
        title="Voluntarily causing hurt or grievous hurt by dangerous weapons or means",
        punishment="Imprisonment up to 3 years, or fine up to Rs. 20,000, or both",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "knife", "rod", "iron rod", "stick", "blade", "glass bottle",
            "weapon", "fracture", "deep cut", "stitches", "hospitalized",
        ),
        strong_keywords=("knife", "iron rod", "weapon", "fracture", "deep cut"),
        ingredients=(
            "Use of instrument for shooting, stabbing, cutting, or lethal weapon",
            "Hurt or grievous hurt corroborated by injury/medical context",
        ),
        offence_label="Assault with Weapon / Grievous Injury",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 351(2)",
        act="BNS 2023",
        title="Criminal intimidation",
        punishment="Imprisonment up to 2 years, or fine, or both (up to 7 years if threat to cause death)",
        cognizable="Non-Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "threat", "threatened", "kill", "burn", "consequences", "warned",
            "extort", "viral", "intimidat", "harm my family", "finish you",
        ),
        strong_keywords=("threatened", "kill", "harm my family", "viral"),
        ingredients=(
            "Threat of injury to person, reputation, or property",
            "Intent to cause alarm or compel an unlawful act/omission",
        ),
        offence_label="Criminal Intimidation / Threats",
        severity="Medium",
    ),
    BnsRule(
        section_code="BNS 308(2)",
        act="BNS 2023",
        title="Extortion",
        punishment="Imprisonment up to 7 years, or fine, or both",
        cognizable="Cognizable",
        bailable="Non-Bailable",
        triable_by="Magistrate of First Class",
        keywords=(
            "extort", "blackmail", "demanded money", "leak", "video",
            "private photo", "pay otherwise", "ransom", "protection money",
        ),
        strong_keywords=("blackmail", "demanded money", "leak", "ransom"),
        ingredients=(
            "Intentionally putting a person in fear of injury",
            "Dishonestly inducing delivery of money, property, or valuable security",
        ),
        offence_label="Extortion / Blackmail",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 126(2)",
        act="BNS 2023",
        title="Wrongful restraint",
        punishment="Simple imprisonment up to 1 month, or fine up to Rs. 5,000, or both",
        cognizable="Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=("blocked", "stopped", "obstructed", "prevented from leaving", "locked"),
        strong_keywords=("blocked", "prevented from leaving", "locked"),
        ingredients=(
            "Voluntary obstruction of a person",
            "Preventing movement in a direction they have a right to proceed",
        ),
        offence_label="Wrongful Restraint / Obstruction",
        severity="Low",
    ),
    BnsRule(
        section_code="BNS 78",
        act="BNS 2023",
        title="Stalking",
        punishment="Imprisonment up to 3 years and fine (first conviction)",
        cognizable="Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "stalking", "followed", "following me", "repeatedly messaging",
            "harassing", "blocked number", "waiting outside", "monitoring",
        ),
        strong_keywords=("stalking", "followed", "waiting outside", "repeatedly messaging"),
        ingredients=(
            "Repeatedly following or contacting a woman despite clear disinterest",
            "Or monitoring use of internet, email, or electronic communication",
        ),
        offence_label="Stalking / Persistent Harassment",
        severity="High",
    ),
    BnsRule(
        section_code="BNS 324(4)",
        act="BNS 2023",
        title="Mischief causing damage to property",
        punishment="Imprisonment up to 2 years, or fine, or both",
        cognizable="Non-Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "smashed", "damaged", "broke", "vandalized", "windshield",
            "shattered", "destroyed", "scratched car", "glass",
        ),
        strong_keywords=("smashed", "vandalized", "windshield", "destroyed"),
        ingredients=(
            "Intentional or knowing destruction/damage of property",
            "Diminution in value or utility of the property",
        ),
        offence_label="Property Damage / Mischief",
        severity="Medium",
    ),
    BnsRule(
        section_code="BNS 352",
        act="BNS 2023",
        title="Intentional insult with intent to provoke breach of peace",
        punishment="Imprisonment up to 2 years, or fine, or both",
        cognizable="Non-Cognizable",
        bailable="Bailable",
        triable_by="Any Magistrate",
        keywords=(
            "abused", "abusive", "insulted", "shouted", "quarrel",
            "verbal", "argument", "parking", "noise", "neighbour",
        ),
        strong_keywords=("verbal", "quarrel", "abused", "insulted"),
        ingredients=(
            "Intentional insult or provocation directed at another person",
            "No physical injury or cognizable property offence established",
        ),
        offence_label="Verbal Abuse / Breach of Peace",
        severity="Low",
    ),
    BnsRule(
        section_code="BNSS 194",
        act="BNSS 2023",
        title="Police to enquire and report on suicide / sudden or suspicious death",
        punishment="Procedural inquiry & post-mortem inquest mandate (not punitive)",
        cognizable="Inquest Mandate",
        bailable="N/A",
        triable_by="Executive Magistrate",
        keywords=(
            "dead body", "found dead", "unconscious", "deceased", "suicide",
            "hanging", "drowned", "unnatural death", "suspicious death", "mortuary",
        ),
        strong_keywords=("dead body", "found dead", "unnatural death", "suspicious death", "suicide"),
        ingredients=(
            "Information of suicide, unnatural, or suspicious death",
            "Inquest panchnama and medical cause-of-death examination required prior to criminal attribution",
        ),
        offence_label="Unnatural / Suspicious Death Report",
        severity="High",
    ),
)
