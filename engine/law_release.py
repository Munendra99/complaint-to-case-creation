"""Versioned Law Releases (BNS 2023, BNSS 2023, BSA 2023, IT Act 2000, State Packs) with pinpoint citations."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LawProvision:
    section_code: str
    act: str
    title: str
    page_ref: str
    exact_quote: str
    punishment: str
    classification: str
    ingredients: tuple[str, ...]
    aliases: tuple[str, ...] = ()


LAW_RELEASES: dict[str, dict[str, object]] = {
    "national_2026_11": {
        "id": "national_2026_11",
        "label": "National Release (BNS / BNSS / BSA 2023 · v2026.11)",
        "edition": "Central Gazette of India, 2023 (Effective 01 Jul 2024)",
        "provisions": {
            "BNS 318(4)": LawProvision(
                section_code="BNS 318(4)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Cheating and dishonestly inducing delivery of property",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 94, s. 318(4)",
                exact_quote=(
                    "Whoever cheats and thereby dishonestly induces the person deceived to deliver any property "
                    "to any person... shall be punished with imprisonment of either description for a term which "
                    "may extend to seven years, and shall also be liable to fine."
                ),
                punishment="Imprisonment up to 7 years and fine",
                classification="Cognizable · Non-Bailable · Magistrate of First Class",
                ingredients=(
                    "Deception or fraudulent representation made to the victim",
                    "Dishonest inducement causing delivery of money or property",
                    "Wrongful loss to complainant or wrongful gain to suspect",
                ),
                aliases=("318", "318(4)", "bns 318", "cheating"),
            ),
            "BNS 316(2)": LawProvision(
                section_code="BNS 316(2)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Criminal breach of trust",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 93, s. 316(2)",
                exact_quote=(
                    "Whoever commits criminal breach of trust shall be punished with imprisonment of either "
                    "description for a term which may extend to five years, or with fine, or with both."
                ),
                punishment="Imprisonment up to 5 years, or fine, or both",
                classification="Cognizable · Non-Bailable · Magistrate of First Class",
                ingredients=(
                    "Property or money lawfully entrusted to the accused",
                    "Dishonest misappropriation or conversion to own use",
                    "Violation of legal or contractual trust",
                ),
                aliases=("316", "316(2)", "bns 316", "breach of trust"),
            ),
            "IT Act 66D": LawProvision(
                section_code="IT Act 66D",
                act="Information Technology Act, 2000",
                title="Cheating by personation by using computer resource",
                page_ref="IT (Amendment) Act, 2008, Gazette p. 16, s. 66D",
                exact_quote=(
                    "Whoever, by means of any communication device or computer resource cheats by personation, "
                    "shall be punished with imprisonment of either description for a term which may extend to "
                    "three years and shall also be liable to fine which may extend to one lakh rupees."
                ),
                punishment="Imprisonment up to 3 years and fine up to Rs. 1 lakh",
                classification="Cognizable · Bailable · Any Magistrate",
                ingredients=(
                    "Use of a communication device or computer resource",
                    "Cheating by personation (false identity or authority)",
                    "Digital identifiers linking suspect account or handle",
                ),
                aliases=("66d", "it act 66d", "personation"),
            ),
            "IT Act 66C": LawProvision(
                section_code="IT Act 66C",
                act="Information Technology Act, 2000",
                title="Punishment for identity theft",
                page_ref="IT (Amendment) Act, 2008, Gazette p. 15, s. 66C",
                exact_quote=(
                    "Whoever, fraudulently or dishonestly make use of the electronic signature, password or any "
                    "other unique identification feature of any other person, shall be punished with imprisonment "
                    "up to three years and fine up to one lakh rupees."
                ),
                punishment="Imprisonment up to 3 years and fine up to Rs. 1 lakh",
                classification="Cognizable · Bailable · Any Magistrate",
                ingredients=(
                    "Fraudulent or dishonest use of another person's password, electronic signature, or unique ID",
                    "Absence of lawful authorization",
                ),
                aliases=("66c", "it act 66c", "identity theft"),
            ),
            "BNS 303(2)": LawProvision(
                section_code="BNS 303(2)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Theft",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 89, s. 303(2)",
                exact_quote=(
                    "Whoever commits theft shall be punished with imprisonment of either description for a term "
                    "which may extend to three years, or with fine, or with both."
                ),
                punishment="Imprisonment up to 3 years, or fine, or both",
                classification="Cognizable · Non-Bailable · Any Magistrate",
                ingredients=(
                    "Dishonest intention to take movable property",
                    "Property moved out of possession of complainant without consent",
                    "Identifiable movable item or value stated",
                ),
                aliases=("303", "303(2)", "bns 303", "theft"),
            ),
            "BNS 308(2)": LawProvision(
                section_code="BNS 308(2)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Extortion",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 91, s. 308(2)",
                exact_quote=(
                    "Whoever commits extortion shall be punished with imprisonment of either description for a "
                    "term which may extend to seven years, or with fine, or with both."
                ),
                punishment="Imprisonment up to 7 years, or fine, or both",
                classification="Cognizable · Non-Bailable · Magistrate of First Class",
                ingredients=(
                    "Intentionally putting a person in fear of injury",
                    "Dishonestly inducing delivery of money, property, or valuable security",
                ),
                aliases=("308", "308(2)", "bns 308", "extortion"),
            ),
            "BNS 351(2)": LawProvision(
                section_code="BNS 351(2)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Criminal intimidation",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 103, s. 351(2)",
                exact_quote=(
                    "Whoever commits the offence of criminal intimidation shall be punished with imprisonment "
                    "of either description for a term which may extend to two years, or with fine, or with both."
                ),
                punishment="Imprisonment up to 2 years, or fine, or both",
                classification="Non-Cognizable · Bailable · Any Magistrate",
                ingredients=(
                    "Threat of injury to person, reputation, or property",
                    "Intent to cause alarm or compel an unlawful act/omission",
                ),
                aliases=("351", "351(2)", "bns 351", "intimidation"),
            ),
            "BNS 115(2)": LawProvision(
                section_code="BNS 115(2)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Voluntarily causing hurt",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 36, s. 115(2)",
                exact_quote=(
                    "Whoever, except in the case provided for by sub-section (1) of section 122, voluntarily causes "
                    "hurt, shall be punished with imprisonment up to one year, or fine up to ten thousand rupees, or both."
                ),
                punishment="Imprisonment up to 1 year, or fine up to Rs. 10,000, or both",
                classification="Non-Cognizable · Bailable · Any Magistrate",
                ingredients=(
                    "Bodily pain, disease, or infirmity caused to victim",
                    "Voluntary physical act with knowledge/intention to cause hurt",
                ),
                aliases=("115", "115(2)", "bns 115", "hurt"),
            ),
            "BNS 118(1)": LawProvision(
                section_code="BNS 118(1)",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Voluntarily causing hurt by dangerous weapons or means",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 37, s. 118(1)",
                exact_quote=(
                    "Whoever voluntarily causes hurt by means of any instrument for shooting, stabbing or cutting, "
                    "or any instrument which, used as a weapon of offence, is likely to cause death, shall be punished "
                    "with imprisonment up to three years, or fine up to twenty thousand rupees, or both."
                ),
                punishment="Imprisonment up to 3 years, or fine up to Rs. 20,000, or both",
                classification="Cognizable · Non-Bailable · Any Magistrate",
                ingredients=(
                    "Use of instrument for shooting, stabbing, cutting, or lethal weapon",
                    "Hurt or grievous hurt corroborated by injury/medical context",
                ),
                aliases=("118", "118(1)", "bns 118", "weapon"),
            ),
            "BNS 352": LawProvision(
                section_code="BNS 352",
                act="Bharatiya Nyaya Sanhita, 2023",
                title="Intentional insult with intent to provoke breach of peace",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 104, s. 352",
                exact_quote=(
                    "Whoever intentionally insults, and thereby gives provocation to any person, intending or "
                    "knowing it to be likely that such provocation will cause him to break the public peace, shall "
                    "be punished with imprisonment up to two years, or fine, or both."
                ),
                punishment="Imprisonment up to 2 years, or fine, or both",
                classification="Non-Cognizable · Bailable · Any Magistrate",
                ingredients=(
                    "Intentional insult or provocation directed at another person",
                    "No physical injury or cognizable property offence established",
                ),
                aliases=("352", "bns 352", "insult"),
            ),
            "BNSS 173": LawProvision(
                section_code="BNSS 173",
                act="Bharatiya Nagarik Suraksha Sanhita, 2023",
                title="Information in cognizable cases (FIR / Zero FIR)",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 62, s. 173",
                exact_quote=(
                    "Every information relating to the commission of a cognizable offence, irrespective of the area "
                    "where the offence is committed, may be given orally or by electronic communication to an officer "
                    "in charge of a police station."
                ),
                punishment="Procedural registration mandate",
                classification="Mandatory FIR Registration on Cognizable Disclosure",
                ingredients=(
                    "Information discloses a cognizable offence",
                    "Recorded and read over to informant with free copy provided",
                ),
                aliases=("173", "bnss 173", "fir"),
            ),
            "BNSS 194": LawProvision(
                section_code="BNSS 194",
                act="Bharatiya Nagarik Suraksha Sanhita, 2023",
                title="Police to enquire and report on suicide / sudden or suspicious death",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 71, s. 194",
                exact_quote=(
                    "When the officer in charge of a police station receives information that a person has committed "
                    "suicide, or has been killed by another or by an animal or by machinery or by an accident, or has "
                    "died under circumstances raising a reasonable suspicion, he shall immediately give intimation thereof "
                    "to the nearest Executive Magistrate empowered to hold inquests."
                ),
                punishment="Procedural inquest & post-mortem mandate",
                classification="Inquest Mandate · Executive Magistrate",
                ingredients=(
                    "Information of suicide, unnatural, or suspicious death",
                    "Inquest panchnama and medical cause-of-death examination required",
                ),
                aliases=("194", "bnss 194", "inquest"),
            ),
            "BSA 63": LawProvision(
                section_code="BSA 63",
                act="Bharatiya Sakshya Adhiniyam, 2023",
                title="Admissibility of electronic records",
                page_ref="Gazette of India Extraordinary Part II, Sec. 1, p. 25, s. 63",
                exact_quote=(
                    "Any information contained in an electronic record which is printed on paper, stored, recorded "
                    "or copied in optical or magnetic media or semiconductor memory shall be deemed to be a document "
                    "subject to certificate of authenticity under sub-section (4)."
                ),
                punishment="Evidentiary admissibility rule (Hash + Certificate)",
                classification="Mandatory Electronic Evidence Certificate",
                ingredients=(
                    "Digital evidence present (CDR, bank logs, emails, chats, CCTV)",
                    "Section 63(4) hash & custodian certificate required before filing",
                ),
                aliases=("63", "bsa 63", "65b", "electronic evidence"),
            ),
        },
    },
    "maharashtra_2026_11": {
        "id": "maharashtra_2026_11",
        "label": "Maharashtra State Pack (BNS / BNSS / BSA + State Rules · v2026.11)",
        "edition": "Maharashtra Police Manual & Central BNS/BNSS/BSA Edition 2026.11",
        "provisions": {},  # Inherits national provisions + adds Maharashtra state circulars below
    },
}

# Populate Maharashtra State Pack with National provisions + State Cyber / Financial SOPs
_MH_PROVISIONS: dict[str, LawProvision] = dict(LAW_RELEASES["national_2026_11"]["provisions"])  # type: ignore[arg-type]
_MH_PROVISIONS["MH Cyber SOP 1930"] = LawProvision(
    section_code="MH Cyber SOP 1930",
    act="Maharashtra Cyber Financial Fraud SOP",
    title="Immediate NCRP 1930 Lien & Bank Freeze Protocol",
    page_ref="Maharashtra Police Cyber Circular 2025, Sec. 4, p. 11",
    exact_quote=(
        "Upon receipt of financial cyber fraud information involving bank accounts or UPI handles, the station "
        "writer/IO shall immediately log transaction UTRs on the 1930 NCRP portal and issue lien notices to the "
        "nodal bank officer within golden-hour windows."
    ),
    punishment="Operational Asset-Freeze Protocol",
    classification="State Procedural Directive · Golden Hour Freeze",
    ingredients=(
        "Disclosed online financial fraud with UPI ID, Bank Account, or IFSC",
        "Transaction dates and amount documented for nodal bank lien",
    ),
    aliases=("1930", "ncrp", "lien", "freeze", "maharashtra"),
)
LAW_RELEASES["maharashtra_2026_11"]["provisions"] = _MH_PROVISIONS


def get_release(release_id: str) -> dict[str, object]:
    return LAW_RELEASES.get(release_id, LAW_RELEASES["national_2026_11"])


def lookup_provision(query_or_code: str, release_id: str) -> LawProvision | None:
    rel = get_release(release_id)
    provisions: dict[str, LawProvision] = rel["provisions"]  # type: ignore[assignment]
    q = (query_or_code or "").strip().lower()
    for code, prov in provisions.items():
        if code.lower() == q or any(alias == q for alias in prov.aliases):
            return prov
    for code, prov in provisions.items():
        if code.lower() in q or any(alias in q for alias in prov.aliases):
            return prov
    return None
