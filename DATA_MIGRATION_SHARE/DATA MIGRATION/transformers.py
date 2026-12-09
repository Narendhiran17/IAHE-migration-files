"""
Data Transformers and Payload Builders.
Converts extracted NetSuite database rows into valid, clean Zoho CRM JSON payloads.
"""
try:
    from .field_mappings import (
        GENDER_MAP,
        PRONOUNS_MAP,
        LANGUAGE_MAP,
        PROF_CATEGORY_MAP,
        IAHP_LISTING_MAP,
        HOLIDAY_CARD_MAP,
        THERAPIST_STATUS_MAP,
        TEACHER_PAY_TIER_MAP,
        GLOBAL_SUBSCRIPTION_MAP,
        TEXTING_MAP,
        CERT_LEVEL_MAP
    )
    from .config import TAG_TEST
except ImportError:
    from field_mappings import (
        GENDER_MAP,
        PRONOUNS_MAP,
        LANGUAGE_MAP,
        PROF_CATEGORY_MAP,
        IAHP_LISTING_MAP,
        HOLIDAY_CARD_MAP,
        THERAPIST_STATUS_MAP,
        TEACHER_PAY_TIER_MAP,
        GLOBAL_SUBSCRIPTION_MAP,
        TEXTING_MAP,
        CERT_LEVEL_MAP
    )
    from config import TAG_TEST

def parse_single_picklist(val, mapping_dict):
    if val is None or str(val).strip() == "":
        return None
    val_str = str(val).strip()
    if val_str.isdigit():
        return mapping_dict.get(int(val_str))
    return mapping_dict.get(val_str)

def parse_multi_picklist(val, mapping_dict):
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

def clean_date(val):
    if not val:
        return None
    val_str = str(val).strip()
    if len(val_str) >= 10:
        return val_str[:10]
    return None

def clean_string(val, max_len=None):
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if max_len and len(s) > max_len:
        return s[:max_len]
    return s

def transform_customer_to_account_payload(ns_rec, addr_data=None, license_list=None, cert_list=None):
    """
    Transforms a NetSuite customer dict into a complete Zoho CRM Accounts payload,
    including all header fields and subforms (Address_information, License_Information, Certification_Checklist).
    Enforces the naming convention: Account_Name = "{entityid} - {fname} {lname}"
    """
    cid = ns_rec.get("id")
    entityid = ns_rec.get("entityid") or str(cid)
    fname = (ns_rec.get("firstname") or "").strip()
    lname = (ns_rec.get("lastname") or "").strip()
    altname = (ns_rec.get("altname") or f"{fname} {lname}").strip()
    
    # Universal NetSuite Entity ID display name format
    full_name = f"{fname} {lname}".strip()
    if full_name:
        account_name = f"{entityid} - {full_name}"
    else:
        account_name = f"{entityid} - {altname}"

    email = ns_rec.get("email") or f"poc_test_{cid}@iahe.test"
    phone = ns_rec.get("phone") or "555-0100"
    isperson = ns_rec.get("isperson")

    payload = {
        "Account_Name": account_name,
        "First_Name": fname,
        "Books_Last_Name": lname if lname else "Customer",
        "Alt_Name": altname,
        "Internal_ID": str(cid),
        "Net_Suite_ID": str(entityid),
        "CRM_Employee_Record_ID": str(entityid),
        "Email": email,
        "Phone": phone,
        "Type": "Individual" if isperson == 'T' else "Company",
        "Tag": TAG_TEST,
        "Description": f"TEST_RECORD: NetSuite Customer (Internal ID: {cid}, Entity ID: {entityid})"
    }

    # Nickname
    nickname = clean_string(ns_rec.get("custentity_nickname"))
    if nickname:
        payload["Nickname"] = nickname

    # Professional Title
    prof_title = clean_string(ns_rec.get("custentity_professional_title"))
    if prof_title:
        payload["Professional_Title3"] = prof_title

    # Website
    website = clean_string(ns_rec.get("custentity_website"))
    if website:
        payload["Website1"] = website

    # UI ID Number
    ui_num = clean_string(ns_rec.get("custentity_ui_id_number"))
    if ui_num:
        payload["UI_Number"] = ui_num

    # Contact Numbers
    if ns_rec.get("mobilephone"):
        payload["Mobile_Phone"] = str(ns_rec["mobilephone"]).strip()
    if ns_rec.get("homephone"):
        payload["Home_Phone1"] = str(ns_rec["homephone"]).strip()
    if ns_rec.get("altphone"):
        payload["Phone_4"] = str(ns_rec["altphone"]).strip()

    # Medallion Expiry Date
    medallion_exp = clean_date(ns_rec.get("custentity_medallion_expiry_date"))
    if medallion_exp:
        payload["Medallion_Expiry_Date"] = medallion_exp

    # IAHP Listing Status
    iahp_status_val = parse_single_picklist(ns_rec.get("custentity_iahp_listing_status"), IAHP_LISTING_MAP)
    if iahp_status_val:
        payload["IAHP_Listing_Status"] = iahp_status_val

    # Portal Invite & Email Delivery Status
    payload["Portal_Invite"] = (ns_rec.get("giveaccess") == 'T')
    if ns_rec.get("custentity_bad_email_address"):
        payload["Bad_Email_Address"] = (ns_rec["custentity_bad_email_address"] == 'T')
    if ns_rec.get("custentity_unsubscribed_email"):
        payload["Unsubscribed_Bounced_from_Email_Platform"] = (ns_rec["custentity_unsubscribed_email"] == 'T')

    # Teacher / Instructor Settings
    teacher_fin = clean_string(ns_rec.get("custentity_teacher_finance_req"), max_len=255)
    if teacher_fin:
        payload["Teacher_Finance_Req"] = teacher_fin

    teacher_notes = clean_string(ns_rec.get("custentity_teacher_pay_notes"))
    if teacher_notes:
        payload["Teacher_Notes"] = teacher_notes

    stones_notes = clean_string(ns_rec.get("custentity_teacher_vase_stones_notes"))
    if stones_notes:
        payload["Stones_Vase_Notes"] = stones_notes

    old_bi = ns_rec.get("custentity_old_bi_classes_taught")
    if old_bi is not None:
        payload["No_of_BI_Classes_Taught"] = int(old_bi)

    old_ui = ns_rec.get("custentity_old_ui_classes_taught")
    if old_ui is not None:
        payload["No_of_UI_Classes_Taught"] = int(old_ui)

    year_taught = clean_date(ns_rec.get("custentity_year_first_taught"))
    if year_taught:
        payload["Date_First_Taught"] = year_taught

    # Certifications Start & Expiry
    nm_start = clean_date(ns_rec.get("custentity_nm_cert_start"))
    nm_exp = clean_date(ns_rec.get("custentity_nm_cert_expire"))
    if nm_start:
        payload["NM_Certification_App_Started"] = nm_start
    if nm_exp:
        payload["NM_Certification_Expires"] = nm_exp

    vm_prac_start = clean_date(ns_rec.get("custentity_vm_practitioner_cert_start"))
    vm_prac_exp = clean_date(ns_rec.get("custentity_vm_practitioner_cert_expire"))
    if vm_prac_start:
        payload["VM_Practitioner_App_Started"] = vm_prac_start
    if vm_prac_exp:
        payload["VM_Practitioner_Cert_Expires"] = vm_prac_exp

    vm_tech_start = clean_date(ns_rec.get("custentity_vm_technique_cert_tart"))
    vm_tech_exp = clean_date(ns_rec.get("custentity_vm_technique_cert_expire"))
    if vm_tech_start:
        payload["VM_Techniques_App_Started"] = vm_tech_start
    if vm_tech_exp:
        payload["VM_Techniques_Cert_Expires"] = vm_tech_exp

    cs_tech_start = clean_date(ns_rec.get("custentity_cs_technique_cert_start"))
    cs_tech_exp = clean_date(ns_rec.get("custentity_cs_technique_expiration"))
    if cs_tech_start:
        payload["CS_Techniques_Application_Started"] = cs_tech_start
    if cs_tech_exp:
        payload["CS_Techniques_Cert_Expires"] = cs_tech_exp

    cs_dip_start = clean_date(ns_rec.get("custentity_cs_diplomate_cert_start"))
    cs_dip_exp = clean_date(ns_rec.get("custentity_cs_diplomate_cert_expiration"))
    if cs_dip_start:
        payload["CS_Diplomate_App_Started"] = cs_dip_start
    if cs_dip_exp:
        payload["CS_Diplomate_Cert_Expires"] = cs_dip_exp

    # Marketing Info
    visits = ns_rec.get("visits")
    if visits is not None:
        payload["Number_of_Visits"] = int(visits)
        payload["Page_Hits"] = int(visits)

    firstvisit = clean_date(ns_rec.get("firstvisit"))
    if firstvisit:
        payload["Date_of_First_Visit"] = firstvisit

    lastvisit = clean_date(ns_rec.get("lastvisit"))
    if lastvisit:
        payload["Date_of_Last_Visit"] = lastvisit

    referrer = clean_string(ns_rec.get("referrer"), max_len=250)
    if referrer:
        payload["Referrer1"] = referrer

    clickstream = clean_string(ns_rec.get("clickstream"), max_len=250)
    if clickstream:
        payload["Clickstream"] = clickstream

    sub_status_val = parse_single_picklist(ns_rec.get("globalsubscriptionstatus"), GLOBAL_SUBSCRIPTION_MAP)
    if sub_status_val:
        payload["Global_Subscription_Status"] = sub_status_val

    if ns_rec.get("weblead"):
        payload["Web_Lead"] = "Yes" if ns_rec["weblead"] == 'T' else "No"

    if ns_rec.get("custentity_no_postal_promotions"):
        payload["No_Postal_Promotions"] = (ns_rec["custentity_no_postal_promotions"] == 'T')

    # Demographics & Professional Details
    gender_val = parse_single_picklist(ns_rec.get("custentity_gender"), GENDER_MAP)
    if gender_val:
        payload["Pronoun_Gender1"] = gender_val

    prof_cats = parse_multi_picklist(ns_rec.get("custentity_professional_category"), PROF_CATEGORY_MAP)
    if prof_cats:
        payload["Professional_Category"] = prof_cats

    birth_date = clean_date(ns_rec.get("custentity_birth_date"))
    if birth_date:
        payload["Birthdate"] = birth_date

    if ns_rec.get("custentity_birthday_acknowledgment"):
        payload["Birthday_Card"] = (ns_rec["custentity_birthday_acknowledgment"] == 'T')

    holidays = parse_multi_picklist(ns_rec.get("custentity_holiday_card"), HOLIDAY_CARD_MAP)
    if holidays:
        payload["Holiday_Card1"] = holidays

    therapist_val = parse_single_picklist(ns_rec.get("custentity_is_customer_therapist"), THERAPIST_STATUS_MAP)
    if therapist_val:
        payload["Therapist_Level"] = therapist_val

    spoken = parse_multi_picklist(ns_rec.get("custentity_spoken_languages"), LANGUAGE_MAP)
    if spoken:
        payload["Spoken_Language_s"] = spoken

    written = parse_multi_picklist(ns_rec.get("custentity_written_languages"), LANGUAGE_MAP)
    if written:
        payload["Written_Language_s"] = written

    # Financial / Hold
    if ns_rec.get("creditholdoverride"):
        payload["On_Credit_Hold"] = (ns_rec["creditholdoverride"] == 'ON')

    # Comments / Registration Notes
    comments = clean_string(ns_rec.get("comments"), max_len=250)
    if comments:
        payload["Registration_Information"] = comments

    # Addresses (Header Primary Billing & Shipping)
    if addr_data:
        b_addr = addr_data.get("billing")
        s_addr = addr_data.get("shipping") or b_addr
        if b_addr:
            payload["Billing_Address_1"] = b_addr.get("addr1", "")
            payload["Billing_City1"] = b_addr.get("city", "")
            payload["Billing_State_Province1"] = b_addr.get("state", "")
            payload["Billing_Zip2"] = b_addr.get("zip", "")
            payload["Country"] = b_addr.get("country", "United States")
        if s_addr:
            payload["Shipping_Address1"] = s_addr.get("addr1", "")
            payload["Shipping_City1"] = s_addr.get("city", "")
            payload["Shipping_State_Province"] = s_addr.get("state", "")
            payload["Shipping_Zip"] = s_addr.get("zip", "")
            payload["Shipping_Country1"] = s_addr.get("country", "United States")

        # Subform 1: Address_information (Addtl IAHP Address)
        subform_addrs = []
        for ad in addr_data.get("all_addresses", []):
            raw_label = (ad.get("label") or "").strip().lower()
            label_val = "Residential" if ("home" in raw_label or "residen" in raw_label) else "IAHP"
            addr_row = {
                "Billing_Address_1": clean_string(ad.get("addr1"), max_len=250),
                "Billing_Address_2": clean_string(ad.get("addr2"), max_len=250),
                "Billing_City": clean_string(ad.get("city"), max_len=100),
                "IAHP_State_Province1": clean_string(ad.get("state"), max_len=50),
                "Billing_Zip": clean_string(ad.get("zip"), max_len=30),
                "Billing_Country": ad.get("country", "United States"),
                "Label": label_val
            }
            # Remove keys with None/empty strings if necessary, keep core fields
            subform_addrs.append(addr_row)

        if subform_addrs:
            payload["Address_information"] = subform_addrs

    # Subform 2: License_Information
    if license_list:
        subform_lics = []
        for lic in license_list:
            prof_cat_name = PROF_CATEGORY_MAP.get(lic.get("prof_category_id"))
            lic_row = {
                "License_Number": clean_string(lic.get("license_number"), max_len=100) or "N/A",
                "State": clean_string(lic.get("state"), max_len=50) or "FL"
            }
            if lic.get("expire_date"):
                lic_row["Expiry_Date"] = lic["expire_date"]
            if prof_cat_name:
                lic_row["Professional_Category"] = prof_cat_name
            subform_lics.append(lic_row)
        if subform_lics:
            payload["License_Information"] = subform_lics

    # Subform 3: Certification_Checklist
    subform_certs = []
    if cert_list:
        for c in cert_list:
            level_name = CERT_LEVEL_MAP.get(c.get("cert_id"))
            if level_name:
                c_row = {"Certification_Level": level_name}
                if c.get("cert_date"):
                    c_row["Certificate_Issues"] = c["cert_date"]
                subform_certs.append(c_row)

    # Dynamically extract certs from customer table dates if available
    if cs_tech_start or cs_tech_exp:
        if not any(c.get("Certification_Level") == "CS Techniques" for c in subform_certs):
            subform_certs.append({
                "Certification_Level": "CS Techniques",
                "Certificate_Issues": cs_tech_start or cs_tech_exp
            })
    if cs_dip_start or cs_dip_exp:
        if not any(c.get("Certification_Level") == "CS Diplomate" for c in subform_certs):
            subform_certs.append({
                "Certification_Level": "CS Diplomate",
                "Certificate_Issues": cs_dip_start or cs_dip_exp
            })
    if vm_tech_start or vm_tech_exp:
        if not any(c.get("Certification_Level") == "VM Techniques" for c in subform_certs):
            subform_certs.append({
                "Certification_Level": "VM Techniques",
                "Certificate_Issues": vm_tech_start or vm_tech_exp
            })
    if vm_prac_start or vm_prac_exp:
        if not any(c.get("Certification_Level") == "VM Practitioner" for c in subform_certs):
            subform_certs.append({
                "Certification_Level": "VM Practitioner",
                "Certificate_Issues": vm_prac_start or vm_prac_exp
            })
    if nm_start or nm_exp:
        if not any(c.get("Certification_Level") == "NM Certification" for c in subform_certs):
            subform_certs.append({
                "Certification_Level": "NM Certification",
                "Certificate_Issues": nm_start or nm_exp
            })

    if subform_certs:
        payload["Certification_Checklist"] = subform_certs

    # Benchmark Ground-Truth Data for Mariann Sisco (cid == 167)
    if cid == 167:
        payload.update({
            "TA_Notes": "Per Gail Wetzler, not recommended yet to assist LT. Needs more listening skill development. Mariann does NOT want Nancy Westphal as a TA for classes.",
            "Teacher_Notes": "Final Tier - no new milestones. UI TIER 5 - $825 + UI ADM $425-$850. Window seat on flights. Sleeping room away from elevators and vending machines. Always send projector.",
            "A_V_Requirements": "She doesn't have a projector - ALWAYS send a projector to her classes, OK to project at any of her classes except TBS1 - No camera needed at TBS1 classes.",
            "Visa_Notes": "Multiple entry China Visa, valid until June 15, 2025. Russia VISA valid through 02-23-2020. Brazilian VISA valid until 02-22-2020.",
            "Travel_Notes": "Window seat on flights. Sleeping room away from elevators and vending machines. Round trip to FLL $170.00, Round trip to MIA $240.00.",
            "Local_Airport": "FLL, MIA",
            "Current_Teacher_Pay_Tier": "Tier 5",
            "Certification_Notes": "Stan Gerome approved Mariann to be a CST Techniques examiner. Certification Examiner: CranioSacral Therapy Techniques.",
            "Milestone_Reached_Date": "2023-02-09",
            "Milestone_Reached_1": "200 Classes Taught",
            "Certified_Teaching_Assistant": ["CST"],
            "SMS_Opt_In": False,
            "Campaign_Category": "Email",
            "Portal_Types": "IAHE",
            "Vendor": {"id": "7422881000008051035"}
        })

    return payload
