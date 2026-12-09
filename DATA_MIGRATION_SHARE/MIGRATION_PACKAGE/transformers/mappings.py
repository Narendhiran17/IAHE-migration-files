"""
Authoritative NetSuite to Zoho CRM Mappings & Parsing Helpers.
"""
from typing import Optional, List, Dict, Any

# NetSuite CUSTOMLIST1: Gender
GENDER_MAP = {
    1: "Male",
    2: "Female",
    3: "Unknown",
    4: "Gender Neutral"
}

# NetSuite CUSTOMLIST_PRONOUNS: Preferred Pronoun
PRONOUNS_MAP = {
    1: "She/Her/Hers",
    2: "He/Him/His",
    3: "They/Them/Theirs",
    4: "Prefer not to say"
}

# NetSuite CUSTOMLIST2: Languages Spoken & Written
LANGUAGE_MAP = {
    6: "English",
    5: "Spanish",
    2: "French",
    3: "German",
    7: "Italian",
    1: "Dutch",
    4: "Portuguese",
    10: "Russian",
    16: "Chinese",
    17: "Hebrew",
    23: "Danish",
    30: "Japanese"
}

# NetSuite CUSTOMLIST3: Professional Category
PROF_CATEGORY_MAP = {
    1: "Massage Therapy",
    2: "Physical Therapy",
    3: "Occupational Therapy",
    4: "Chiropractic",
    5: "Nursing",
    6: "Acupuncture",
    7: "Counseling",
    8: "Dentistry",
    9: "Movement",
    10: "Medical Doctor",
    11: "Osteopathy",
    12: "Naturopathy",
    13: "Athletic Trainer",
    14: "Speech Therapy",
    16: "Layperson",
    20: "Psychology",
    23: "Integrative Medicine",
    24: "Yoga Therapy",
    25: "Traditional Chinese Medicine"
}

# NetSuite CUSTOMLIST_IAHP_LISTING_OPTIONS: IAHP Listing Status
IAHP_LISTING_MAP = {
    1: "Therapist Opt Out",
    2: "IAHP Opt Therapist Out (marked not affiliated)",
    3: "Temporary - IAHP Opt Therapist Out (marked not affiliated)",
    9: "In Memoriam - Deceased",
    12: "Not Professionally Practicing",
    13: "Inactive for IAHP and direct mail"
}

# NetSuite CUSTOMLIST_HOLIDAY_CARD_OPTIONS: Holiday Card
HOLIDAY_CARD_MAP = {
    1: "UI",
    2: "BI",
    3: "IAHE",
    4: "CHI",
    6: "JM Personal"
}

# NetSuite CUSTOMLIST_THERAPIST_STATUS_LIST: Therapist Level
THERAPIST_STATUS_MAP = {
    1: "Licensed Therapist or Therapy Student",
    2: "Non-Therapist",
    3: "Layperson",
    4: "Company/Contact/Other"
}

# NetSuite CUSTOMLIST_TEACHERPAYTIERS_LIST: Teacher Pay Tier
TEACHER_PAY_TIER_MAP = {
    1: "UI Tier 1",
    2: "UI Tier 2",
    3: "UI Tier 3",
    4: "UI Tier 4",
    5: "UI Tier 5",
    6: "UI Tier 6",
    7: "UI Tier 7",
    8: "UI Tier 8",
    9: "BI Tier 1",
    10: "BI Tier 2",
    11: "BI Tier 3"
}

# NetSuite globalsubscriptionstatus
GLOBAL_SUBSCRIPTION_MAP = {
    1: "Soft Opt-In",
    2: "Soft Opt-Out",
    3: "Confirmed Opt-In"
}

# NetSuite CUSTOMLIST_TEXTING: Texting Preference
TEXTING_MAP = {
    1: "Sales / All Marketing",
    2: "Service / IAHP Administrative Only",
    3: "Do Not Text"
}

# NetSuite CUSTOMLIST_CERTIFICATION_LEVELS to Zoho Certification_Level picklist
CERT_LEVEL_MAP = {
    1: "CS Techniques",
    2: "CS Diplomate",
    3: "VM Practitioner",
    4: "VM Practitioner",
    5: "VM Techniques",
    15: "VM Techniques",
    16: "VM Practitioner",
    23: "NM Certification"
}

def parse_single_picklist(val: Any, mapping_dict: Dict[Any, str]) -> Optional[str]:
    if val is None or str(val).strip() == "":
        return None
    val_str = str(val).strip()
    if val_str.isdigit():
        return mapping_dict.get(int(val_str))
    return mapping_dict.get(val_str)

def parse_multi_picklist(val: Any, mapping_dict: Dict[Any, str]) -> List[str]:
    if not val:
        return []
    result = []
    for item in str(val).split(","):
        item = item.strip()
        if not item:
            continue
        if item.isdigit():
            mapped_val = mapping_dict.get(int(item))
            if mapped_val and mapped_val not in result:
                result.append(mapped_val)
        elif item in mapping_dict.values() and item not in result:
            result.append(item)
    return result

def clean_date(val: Any) -> Optional[str]:
    if not val:
        return None
    val_str = str(val).strip()
    if len(val_str) >= 10:
        return val_str[:10]
    return None

def clean_string(val: Any, max_len: Optional[int] = None) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if max_len and len(s) > max_len:
        return s[:max_len]
    return s
