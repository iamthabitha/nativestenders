"""One-off: check which PFMA Schedule 1/2/3A/3B/3C/3D public entities
already appear as a `buyer` somewhere in the OCDS feed we already use, vs.
which never show up in the sampled window -- the latter are candidates for
"maybe they run a separate tender portal we don't cover yet", the former
need no extra scraper at all.

Entity list transcribed from National Treasury's "Public Institutions
Listed in PFMA Schedules 1, 2, 3A, 3B, 3C and 3D" (as at 21 November 2025).

Matching is deliberately lenient (normalized substring match, plus a small
alias map for well-known acronyms/short names) since the OCDS feed's buyer
names don't always match the PFMA register's exact wording (e.g. a buyer
field of "ESKOM HOLDINGS SOC LTD" vs the register's "ESKOM").

A 30-day window is a SAMPLE, not proof an entity never uses the central
system -- an entity "not found" may simply not have published anything in
that window. Treat "not found" as "worth checking by hand", not "confirmed
absent".

Usage: python debug_buyer_coverage.py  (reads DEBUG_LOOKBACK_DAYS like other debug scripts)
"""
from __future__ import annotations

import os
import re

from config import load_settings
from ocds_client import fetch_releases
from parser import parse_release

# (schedule/part label, entity name) -- transcribed from the PDF, in order.
ENTITIES: list[tuple[str, str]] = [
    # Schedule 1: Constitutional Institutions
    ("Sch1", "Independent Communications Authority of South Africa"),
    ("Sch1", "The Commission for Gender Equality"),
    ("Sch1", "The Commission for the Promotion and Protection of the Rights of Cultural, Religious and Linguistic Communities"),
    ("Sch1", "The Financial and Fiscal Commission"),
    ("Sch1", "The Human Rights Commission"),
    ("Sch1", "The Independent Electoral Commission"),
    ("Sch1", "The Municipal Demarcation Board"),
    ("Sch1", "The Pan South African Language Board"),
    ("Sch1", "The Public Protector of South Africa"),
    # Schedule 2: Major Public Entities
    ("Sch2", "Air Traffic and Navigation Services Company"),
    ("Sch2", "Airports Company"),
    ("Sch2", "Alexkor Limited"),
    ("Sch2", "Armaments Corporation of South Africa"),
    ("Sch2", "Broadband Infrastructure Company (Pty) Ltd"),
    ("Sch2", "CEF (Pty) Ltd"),
    ("Sch2", "DENEL"),
    ("Sch2", "Development Bank of Southern Africa"),
    ("Sch2", "ESKOM"),
    ("Sch2", "Independent Development Trust"),
    ("Sch2", "Industrial Development Corporation of South Africa Limited"),
    ("Sch2", "Land and Agricultural Bank of South Africa"),
    ("Sch2", "SA Broadcasting Corporation Limited"),
    ("Sch2", "SA Forestry Company Limited"),
    ("Sch2", "SA Nuclear Energy Corporation"),
    ("Sch2", "SA Post Office Limited"),
    ("Sch2", "South African Airways Limited"),
    ("Sch2", "South African Express (Pty) Limited"),
    ("Sch2", "Telkom SA Limited"),
    ("Sch2", "Trans-Caledon Tunnel Authority"),
    ("Sch2", "Transnet Limited"),
    # Schedule 3 Part A: National Public Entities
    ("Sch3A", "Accounting Standards Board"),
    ("Sch3A", "African Renaissance and International Cooperation Fund"),
    ("Sch3A", "Afrikaanse Taalmuseum, Paarl"),
    ("Sch3A", "Agrement South Africa"),
    ("Sch3A", "Agricultural Research Council"),
    ("Sch3A", "AGRISETA"),
    ("Sch3A", "Amazwi South African Museum of Literature"),
    ("Sch3A", "Artscape NPC"),
    ("Sch3A", "Banking Sector Education and Training Authority"),
    ("Sch3A", "Border Management Authority"),
    ("Sch3A", "Boxing South Africa"),
    ("Sch3A", "Brand SA"),
    ("Sch3A", "Breede-Olifants Catchment Management Agency"),
    ("Sch3A", "Castle Control Board"),
    ("Sch3A", "Chemical Industries Education and Training Authority"),
    ("Sch3A", "Commission for Conciliation, Mediation & Arbitration"),
    ("Sch3A", "Community Schemes Ombud Service"),
    ("Sch3A", "Companies and Intellectual Property Commission"),
    ("Sch3A", "Companies Tribunal"),
    ("Sch3A", "Compensation Fund, including Reserve Fund"),
    ("Sch3A", "Competition Commission"),
    ("Sch3A", "Competition Tribunal"),
    ("Sch3A", "Construction Education and Training Authority"),
    ("Sch3A", "Construction Industry Development Board"),
    ("Sch3A", "Council for Geoscience"),
    ("Sch3A", "Council for Medical Schemes"),
    ("Sch3A", "Council for the Built Environment"),
    ("Sch3A", "Council on Higher Education"),
    ("Sch3A", "Cross-Border Road Transport Agency"),
    ("Sch3A", "Culture, Arts, Tourism, Hospitality and Sports Education and Training Authority"),
    ("Sch3A", "Ditsong: Museums of South Africa"),
    ("Sch3A", "Education, Training and Development Practices SETA"),
    ("Sch3A", "Electricity Distribution Industry Holdings (Pty) Ltd"),
    ("Sch3A", "Energy and Water Sector Education and Training Authority"),
    ("Sch3A", "Fibre Processing Manufacturing Sector Education and Training Authority"),
    ("Sch3A", "Film and Publication Board"),
    ("Sch3A", "Financial and Accounting Services SETA"),
    ("Sch3A", "Financial Intelligence Centre"),
    ("Sch3A", "Financial Sector Conduct Authority"),
    ("Sch3A", "Food and Beverages Manufacturing Industry SETA"),
    ("Sch3A", "Freedom Park Trust"),
    ("Sch3A", "Health and Welfare Sector Education and Training Authority"),
    ("Sch3A", "Housing Development Agency"),
    ("Sch3A", "Human Sciences Research Council"),
    ("Sch3A", "Independent Regulatory Board for Auditors"),
    ("Sch3A", "Information Regulator"),
    ("Sch3A", "Information Systems, Electronics and Telecommunications Technologies Training Authority"),
    ("Sch3A", "Ingonyama Trust Board"),
    ("Sch3A", "Inkomati-Usuthu Catchment Management Agency"),
    ("Sch3A", "Insurance Sector Education and Training Authority"),
    ("Sch3A", "International Trade Administration Commission"),
    ("Sch3A", "iSimangaliso Wetland Park"),
    ("Sch3A", "Iziko Museums of South Africa"),
    ("Sch3A", "KwaZulu-Natal Museum"),
    ("Sch3A", "Legal Aid South Africa"),
    ("Sch3A", "Limpopo-Olifants Catchment Management Agency"),
    ("Sch3A", "Local Government Education and Training Authority"),
    ("Sch3A", "Luthuli Museum"),
    ("Sch3A", "Mandela Bay Theatre Complex"),
    ("Sch3A", "Manufacturing, Engineering and Related Services Education and Training Authority"),
    ("Sch3A", "Marine Living Resources Fund"),
    ("Sch3A", "Media Development and Diversity Agency"),
    ("Sch3A", "Media, Information and Communication Technologies Sector Education and Training Authority"),
    ("Sch3A", "Mine Health & Safety Council"),
    ("Sch3A", "Mines and Works Compensation Fund"),
    ("Sch3A", "Mining Qualifications Authority (Pty) Ltd"),
    ("Sch3A", "Mzimvubu-Tsitsikamma Catchment Management Agency"),
    ("Sch3A", "National Agricultural Marketing Council"),
    ("Sch3A", "National Arts Council NPC"),
    ("Sch3A", "National Consumer Commission"),
    ("Sch3A", "National Consumer Tribunal"),
    ("Sch3A", "National Credit Regulator"),
    ("Sch3A", "National Development Agency"),
    ("Sch3A", "National Economic, Development and Labour Council"),
    ("Sch3A", "National Electronic Media Institute of SA"),
    ("Sch3A", "National Empowerment Fund Corporation SOC Ltd"),
    ("Sch3A", "National Energy Regulator of South Africa"),
    ("Sch3A", "National Film and Video Foundation"),
    ("Sch3A", "National Gambling Board of SA"),
    ("Sch3A", "National Health Laboratory Service"),
    ("Sch3A", "National Heritage Council"),
    ("Sch3A", "National Home Builders Registration Council"),
    ("Sch3A", "National Housing Finance Corporation SOC Ltd"),
    ("Sch3A", "National Library, Pretoria/Cape Town"),
    ("Sch3A", "National Lotteries Commission"),
    ("Sch3A", "National Metrology Institute of South Africa"),
    ("Sch3A", "National Museum, Bloemfontein"),
    ("Sch3A", "National Nuclear Regulator"),
    ("Sch3A", "National Radioactive Waste Disposal Institute"),
    ("Sch3A", "National Regulator for Compulsory Specifications"),
    ("Sch3A", "National Research Foundation"),
    ("Sch3A", "National Skills Fund"),
    ("Sch3A", "National Student Financial Aid Scheme"),
    ("Sch3A", "National Urban Reconstruction and Housing Agency"),
    ("Sch3A", "National Youth Development Agency"),
    ("Sch3A", "Nelson Mandela Museum, Umtata"),
    ("Sch3A", "Office of Health Standards Compliance"),
    ("Sch3A", "Office of the Ombudsman for Financial Services Providers"),
    ("Sch3A", "Office of the Pension Funds Adjudicator"),
    ("Sch3A", "Office of the Valuer-General"),
    ("Sch3A", "Ombud Council"),
    ("Sch3A", "Performance Arts Council of the Free State"),
    ("Sch3A", "Perishable Products Export Control Board"),
    ("Sch3A", "Pongola-Umzimkulu Catchment Management Agency"),
    ("Sch3A", "Ports Regulator of South Africa"),
    ("Sch3A", "Private Security Industry Regulatory Authority"),
    ("Sch3A", "Productivity SA"),
    ("Sch3A", "Property Practitioners Regulatory Authority"),
    ("Sch3A", "Public Service Sector Education and Training Authority"),
    ("Sch3A", "Quality Council for Trades and Occupations"),
    ("Sch3A", "Railway Safety Regulator"),
    ("Sch3A", "Road Accident Fund"),
    ("Sch3A", "Road Traffic Infringement Agency"),
    ("Sch3A", "Road Traffic Management Corporation"),
    ("Sch3A", "Robben Island Museum, Cape Town"),
    ("Sch3A", "Rural Housing Loan Fund"),
    ("Sch3A", "Safety and Security Education and Training Authority"),
    ("Sch3A", "Servcon Housing Solutions (Pty) Ltd"),
    ("Sch3A", "Services Sector Education and Training Authority"),
    ("Sch3A", "South African Civil Aviation Authority"),
    ("Sch3A", "South African Council for Educators"),
    ("Sch3A", "South African Diamond and Precious Metals Regulator"),
    ("Sch3A", "South African Health Products Regulatory Authority"),
    ("Sch3A", "South African Heritage Resources Agency"),
    ("Sch3A", "South African Institute for Drug-Free Sport"),
    ("Sch3A", "South African Library for the Blind"),
    ("Sch3A", "South African Maritime Safety Authority"),
    ("Sch3A", "South African Medical Research Council"),
    ("Sch3A", "South African National Accreditation System"),
    ("Sch3A", "South African National Biodiversity Institute"),
    ("Sch3A", "South African National Energy Development Institute"),
    ("Sch3A", "South African National Parks"),
    ("Sch3A", "South African National Space Agency"),
    ("Sch3A", "South African Qualifications Authority"),
    ("Sch3A", "South African Revenue Service"),
    ("Sch3A", "South African Social Security Agency"),
    ("Sch3A", "South African Tourism Board"),
    ("Sch3A", "South African Weather Service"),
    ("Sch3A", "Special Investigating Unit"),
    ("Sch3A", "State Information Technology Agency SOC Ltd"),
    ("Sch3A", "Takeover Regulation Panel"),
    ("Sch3A", "Technology Innovation Agency"),
    ("Sch3A", "The Market Theatre Foundation NPC"),
    ("Sch3A", "The Playhouse Company, Durban"),
    ("Sch3A", "The Social Housing Regulatory Authority"),
    ("Sch3A", "The South African National Roads Agency SOC Ltd"),
    ("Sch3A", "The State Theatre NPC"),
    ("Sch3A", "Thubelisha Homes NPC"),
    ("Sch3A", "Transport Economic Regulator"),
    ("Sch3A", "Transport Education and Training Authority"),
    ("Sch3A", "Umalusi Council for Quality Assurance in General and Further Education and Training"),
    ("Sch3A", "uMsunduzi Museum"),
    ("Sch3A", "Unemployment Insurance Fund"),
    ("Sch3A", "Universal Service and Access Agency of South Africa"),
    ("Sch3A", "Universal Service and Access Fund"),
    ("Sch3A", "Urban Transport Fund"),
    ("Sch3A", "Vaal-Orange Catchment Management Agency"),
    ("Sch3A", "War Museum of the Boer Republics, Bloemfontein"),
    ("Sch3A", "Water Research Commission"),
    ("Sch3A", "Wholesale and Retail Sector Education and Training Authority"),
    ("Sch3A", "William Humphreys Art Gallery"),
    # Schedule 3 Part B: National Government Business Enterprises
    ("Sch3B", "Amatola Water Board"),
    ("Sch3B", "Council for Scientific and Industrial Research"),
    ("Sch3B", "Export Credit Insurance Corporation of South Africa SOC Ltd"),
    ("Sch3B", "Lepelle Northern Water"),
    ("Sch3B", "Magalies Water"),
    ("Sch3B", "Mintek"),
    ("Sch3B", "Onderstepoort Biological Products"),
    ("Sch3B", "Overberg Water"),
    ("Sch3B", "Passenger Rail Agency of South Africa"),
    ("Sch3B", "Public Investment Corporation SOC Ltd"),
    ("Sch3B", "Rand Water"),
    ("Sch3B", "SA Bureau of Standards"),
    ("Sch3B", "SASRIA SOC Ltd"),
    ("Sch3B", "Sentech SOC Ltd"),
    ("Sch3B", "Small Enterprise Development Finance Agency SOC Ltd"),
    ("Sch3B", "State Diamond Trader"),
    ("Sch3B", "uMngeni-uThukela Water"),
    ("Sch3B", "Vaal Central Water Board"),
    # Schedule 3 Part C: Provincial Public Entities
    ("Sch3C-EC", "Eastern Cape Gambling and Betting Board"),
    ("Sch3C-EC", "Eastern Cape Liquor Board"),
    ("Sch3C-EC", "Eastern Cape Parks and Tourism Agency"),
    ("Sch3C-EC", "Eastern Cape Provincial Arts and Culture Council"),
    ("Sch3C-EC", "Eastern Cape Provincially Aided Libraries"),
    ("Sch3C-EC", "Eastern Cape Rural Development Agency"),
    ("Sch3C-EC", "Eastern Cape Socio-Economic Consultative Council"),
    ("Sch3C-FS", "Free State Gambling, Liquor and Tourism Authority"),
    ("Sch3C-GP", "Gauteng Enterprise Propeller NPC"),
    ("Sch3C-GP", "Gauteng Gambling Board"),
    ("Sch3C-GP", "Gauteng Growth and Development Agency"),
    ("Sch3C-GP", "Gauteng Partnership Fund"),
    ("Sch3C-GP", "Gauteng Tourism Authority"),
    ("Sch3C-GP", "Gauteng Transport Authority"),
    ("Sch3C-GP", "Gautrain Management Agency"),
    ("Sch3C-KZN", "Agri-Business Development Agency"),
    ("Sch3C-KZN", "Dube TradePort Corporation"),
    ("Sch3C-KZN", "Ezemvelo Kwazulu-Natal Wildlife"),
    ("Sch3C-KZN", "KwaZulu-Natal Amafa and Research Institute"),
    ("Sch3C-KZN", "KwaZulu-Natal Economic Regulatory Authority"),
    ("Sch3C-KZN", "KwaZulu-Natal Provincial Planning and Development Commission"),
    ("Sch3C-KZN", "KwaZulu-Natal Sharks Board"),
    ("Sch3C-KZN", "KwaZulu-Natal Tourism and Film Authority"),
    ("Sch3C-KZN", "Moses Kotane Research Institute"),
    ("Sch3C-KZN", "Trade and Investment KwaZulu-Natal"),
    ("Sch3C-KZN", "Zulu Royal House Trust"),
    ("Sch3C-LIM", "Limpopo Gambling Board"),
    ("Sch3C-LIM", "Limpopo Tourism Agency"),
    ("Sch3C-LIM", "Roads Agency Limpopo SOC Ltd"),
    ("Sch3C-MP", "Mpumalanga Economic Regulator"),
    ("Sch3C-MP", "Mpumalanga Regional Training Trust NPC"),
    ("Sch3C-MP", "Mpumalanga Tourism and Parks Agency"),
    ("Sch3C-NC", "McGregor Museum"),
    ("Sch3C-NC", "Northern Cape Economic Development, Trade and Investment Promotion Agency"),
    ("Sch3C-NC", "Northern Cape Gambling and Liquor Board"),
    ("Sch3C-NW", "Mmabana Arts Culture and Sport Foundation"),
    ("Sch3C-NW", "North West Parks and Tourism Board"),
    ("Sch3C-NW", "North West Youth Entrepreneurship Services Fund"),
    ("Sch3C-NW", "NW Gambling Board"),
    ("Sch3C-NW", "NW Housing Corporation"),
    ("Sch3C-NW", "Provincial Arts and Culture Council"),
    ("Sch3C-WC", "Commissioner for the Environment"),
    ("Sch3C-WC", "WC Gambling and Racing Board"),
    ("Sch3C-WC", "Western Cape Cultural Commission"),
    ("Sch3C-WC", "Western Cape Language Committee"),
    ("Sch3C-WC", "Western Cape Liquor Authority"),
    ("Sch3C-WC", "Western Cape Nature Conservation Board"),
    ("Sch3C-WC", "Western Cape Tourism, Trade and Investment Promotion Agency"),
    # Schedule 3 Part D: Provincial Government Business Enterprises
    ("Sch3D-EC", "Coega Development Corporation (Pty) Ltd"),
    ("Sch3D-EC", "East London Industrial Development Zone"),
    ("Sch3D-EC", "Eastern Cape Development Corporation Ltd"),
    ("Sch3D-EC", "Mayibuye Transport Corporation"),
    ("Sch3D-FS", "Free State Development Corporation"),
    ("Sch3D-KZN", "Cowslip Investments (Pty) Ltd"),
    ("Sch3D-KZN", "Ithala Development Finance Corporation"),
    ("Sch3D-KZN", "KwaZulu-Natal Growth Fund Agency"),
    ("Sch3D-KZN", "Mjindi Farming (Pty) Ltd"),
    ("Sch3D-KZN", "Richards Bay Industrial Development Zone Company SOC Ltd"),
    ("Sch3D-LIM", "Gateway Airport Authority Limited"),
    ("Sch3D-LIM", "Limpopo Economic Development Agency"),
    ("Sch3D-MP", "Mpumalanga Economic Growth Agency"),
    ("Sch3D-NW", "North West Development Corporation SOC Ltd"),
    ("Sch3D-NW", "Northwest Transport Investments SOC Ltd"),
    ("Sch3D-WC", "Atlantis Special Economic Zone Company SOC Ltd"),
    ("Sch3D-WC", "Casidra (Pty) Ltd"),
    ("Sch3D-WC", "Saldanha Bay IDZ Licencing Company SOC Ltd"),
]

# Known acronym/short-name aliases where the register's wording and the
# OCDS feed's likely buyer-name wording diverge enough that substring
# matching alone would miss it.
ALIASES: dict[str, list[str]] = {
    "south african revenue service": ["sars"],
    "south african broadcasting corporation limited": ["sabc"],
    "sa broadcasting corporation limited": ["sabc"],
    "unemployment insurance fund": ["uif"],
    "road accident fund": ["raf"],
    "south african social security agency": ["sassa"],
    "passenger rail agency of south africa": ["prasa"],
    "the south african national roads agency soc ltd": ["sanral"],
    "south african national roads agency": ["sanral"],
    "south african national parks": ["sanparks"],
    "national lotteries commission": ["lotteries"],
    "south african civil aviation authority": ["civil aviation authority", "sacaa"],
    "state information technology agency soc ltd": ["sita"],
    "council for scientific and industrial research": ["csir"],
}

_SUFFIX_RE = re.compile(
    r"\b(soc ltd|pty ltd|proprietary limited|limited|ltd|npc|inc|\(pty\))\b"
)


def _normalize(name: str) -> str:
    text = name.lower()
    text = re.sub(r"[^\w\s]", " ", text)  # drop punctuation (commas, parens, &, /)
    text = _SUFFIX_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _candidates(entity_name: str) -> list[str]:
    normalized = _normalize(entity_name)
    candidates = [normalized]
    candidates.extend(ALIASES.get(normalized, []))
    return [c for c in candidates if len(c) > 3]  # skip too-short/noisy normalized forms


def main() -> None:
    settings = load_settings()
    lookback_days = int(os.environ.get("DEBUG_LOOKBACK_DAYS", "30"))

    print(f"Checking {len(ENTITIES)} PFMA-listed entities against the live OCDS feed")
    print(f"Lookback window: {lookback_days} days")
    print("=" * 70)

    entity_candidates = {name: _candidates(name) for _, name in ENTITIES}
    found: dict[str, set[str]] = {name: set() for _, name in ENTITIES}

    total_releases = 0
    for release in fetch_releases(settings.ocds_api_base, lookback_days):
        total_releases += 1
        tender = parse_release(release)
        if tender is None or not tender.buyer_name:
            continue
        buyer_normalized = _normalize(tender.buyer_name)

        for _, name in ENTITIES:
            if found[name]:
                continue
            for candidate in entity_candidates[name]:
                if candidate in buyer_normalized or buyer_normalized in candidate:
                    found[name].add(tender.buyer_name)
                    break

    print(f"\nScanned {total_releases} release(s).\n")

    found_count = sum(1 for v in found.values() if v)
    print(f"FOUND in feed: {found_count}/{len(ENTITIES)}")
    print(f"NOT found in this {lookback_days}-day sample: {len(ENTITIES) - found_count}")

    print("\n" + "=" * 70)
    print("NOT FOUND (candidates to check for a separate tender portal):")
    for schedule, name in ENTITIES:
        if not found[name]:
            print(f"  [{schedule}] {name}")

    print("\n" + "=" * 70)
    print("FOUND (already covered by the existing OCDS pipeline, as these buyer names):")
    for schedule, name in ENTITIES:
        if found[name]:
            print(f"  [{schedule}] {name} -> {sorted(found[name])}")


if __name__ == "__main__":
    main()
