"""
Master Field Mapping Dictionary: NetSuite Customer -> Zoho CRM
This dictionary documents every mapped field used to migrate Customers and all related child records.
"""

CUSTOMER_ACCOUNT_MAPPING = {
    # NetSuite Field : (Zoho CRM API Name, Data Type, Transformation / Formatting)
    
    # 1. Primary Identifiers & Header
    "entityid / altname": ("Account_Name", "text", "Prefix with NS ID if format requires: '{id} - {name}'"),
    "id": ("Internal_ID", "integer", "NetSuite Customer Internal ID"),
    "custentity_ui_id_number": ("UI_Number", "text", "NetSuite UI Number (e.g. 32850)"),
    "isperson": ("Type", "picklist", "'Individual' if isperson=='T' else 'Company'"),
    "isinactive": ("Inactive", "boolean", "True if isinactive=='T' else False"),
    "status": ("Status2", "picklist", "Status mapping (e.g. CUSTOMER-Closed Won -> Active/Customer)"),
    
    # 2. Contact Details
    "phone": ("Phone", "text", "Clean phone number format e.g. 561.445.7007"),
    "mobilephone": ("Mobile_Phone", "text", "Mobile number"),
    "homephone": ("Home_Phone1", "text", "Home phone"),
    "fax": ("Fax", "text", "Fax number"),
    "email": ("Email", "email", "Primary email"),
    "url": ("Website1", "url", "Website address"),
    
    # 3. Demographics & Personal (Verified NetSuite Columns & CUSTOMLIST Mapping)
    "custentity_birth_date": ("Birthdate", "date", "Format: YYYY-MM-DD"),
    "custentity_birthday_acknowledgment": ("Birthday_Card", "boolean", "True if 'T' else False"),
    "custentity_gender": ("Pronoun_Gender1", "picklist", "CUSTOMLIST1: 1->Male, 2->Female, 3->Unknown, 4->Gender Neutral"),
    "custentity_professional_title": ("Professional_Title3", "text", "e.g. PhD, PT, CST-D"),
    "custentity_spoken_languages": ("Spoken_Language_s", "multiselect", "CUSTOMLIST2: 6->English, 5->Spanish, 2->French, etc."),
    "custentity_written_languages": ("Written_Language_s", "multiselect", "CUSTOMLIST2: 6->English, 5->Spanish, 2->French, etc."),
    "custentity_no_postal_promotions": ("No_Postal_Promotions", "boolean", "True if 'T' else False"),
    
    # 4. Professional Qualifications & Teacher Levels
    "custentity_is_customer_therapist": ("Therapist_Level", "picklist", "CUSTOMLIST_THERAPIST_STATUS_LIST: 1->Licensed Therapist or Therapy Student"),
    "custentity_professional_category": ("Professional_Category", "multiselect", "CUSTOMLIST3: 1->Massage Therapy, 2->Physical Therapy, 7->Counseling, 12->Naturopathy"),
    "custentity_holiday_card": ("Holiday_Card1", "multiselect", "CUSTOMLIST_HOLIDAY_CARD_OPTIONS: 1->UI, 2->BI, 3->IAHE, 6->JM Personal"),
    "creditholdoverride": ("On_Credit_Hold", "boolean", "True if creditholdoverride=='ON' else False"),
    "vendor": ("Vendor", "lookup:Vendors", "Matching Vendor record linked by name / entity ID"),
    "custentity_year_first_taught": ("Date_First_Taught", "date", "Format: YYYY-MM-DD"),
    "custentity_teacher_finance_req": ("Teacher_Finance_Req", "text", "Pay tier notes (max 255 chars)"),
    "custentity_lanyard_pin": ("Lanyard_Pin", "text", "Comma-separated string: e.g. 'ADV1, VM6, NM5, BTD19'"),
    "custentity_iahp_expiry": ("Medallion_Expiry_Date", "date", "Format: YYYY-MM-DD"),
    
    # 5. Certifications & Application Milestones
    "custentity_cs_technique_cert_start": ("CS_Techniques_Application_Started", "date", "YYYY-MM-DD"),
    "custentity_cs_technique_expiration": ("CS_Techniques_Cert_Expires", "date", "YYYY-MM-DD"),
    "custentity_cs_diplomate_cert_start": ("CS_Diplomate_App_Started", "date", "YYYY-MM-DD"),
    "custentity_cs_diplomate_cert_expiration": ("CS_Diplomate_Cert_Expires", "date", "YYYY-MM-DD"),
    
    # 6. Primary Billing & Shipping Address (Header Level)
    "billaddr1": ("Billing_Address_1", "text", "Street address line 1"),
    "billaddr2": ("Billing_Address_2", "text", "Street address line 2 (Suite/Apt)"),
    "billcity": ("Billing_City1", "text", "City name"),
    "billstate": ("Billing_State_Province1", "text", "State abbreviation (FL)"),
    "billzip": ("Billing_Zip2", "text", "Postal zip code"),
    "billcountry": ("Country", "text", "Country name (United States)"),
    
    # 7. Marketing Info Section (NetSuite Marketing Tab -> Zoho CRM Marketing Info)
    "number_of_visits": ("Number_of_Visits", "integer", "Total visits count (e.g. 2698)"),
    "date_of_first_visit": ("Date_of_First_Visit", "date", "First visit date (YYYY-MM-DD)"),
    "date_of_last_visit": ("Date_of_Last_Visit", "date", "Last visit date (YYYY-MM-DD)"),
    "global_subscription_status": ("Global_Subscription_Status", "picklist", "'Confirmed Opt-In' / 'Soft Opt-In'"),
    "referrer_1st_visit": ("Referrer1", "text", "First visit referrer URL (e.g. http://www.upledger.com/)"),
    "1st_visit_source": ("st_Visit_Source", "text", "Source URL or channel"),
    "clickstream_1st_visit": ("Clickstream", "text", "Initial clickstream path (e.g. login-register)"),
    "weblead": ("Web_Lead", "picklist", "'No' / 'Yes'"),
    "bi_opt_out": ("BI_OPT_OUT_Only_UI", "boolean", "False / True"),
    "ui_opt_out": ("UI_OPT_OUT_Only_BI", "boolean", "False / True"),
    "no_postal_promotions": ("No_Postal_Promotions", "boolean", "False / True"),

    # 8. Teacher & Instructor Settings
    "custentity_ta_notes": ("TA_Notes", "textarea", "TA evaluations, recommendations & restrictions"),
    "custentity_teacher_pay_notes": ("Teacher_Notes", "textarea", "Pay tier, milestone notes & special compensation rules"),
    "custentity_special_supplies_needed": ("Special_Supplies_Needed", "textarea", "Class supply needs"),
    "custentity_av_requirements": ("A_V_Requirements", "textarea", "Projector, camera, sound requirements"),
    "custentity_visa_notes": ("Visa_Notes", "textarea", "International entry visa details & validity"),
    "custentity_travel_notes": ("Travel_Notes", "textarea", "Flight preferences, hotel arrangements, airport ground transportation"),
    "custentity_local_airport": ("Local_Airport", "text", "Home/preferred departure airports e.g. 'FLL, MIA'"),
    "custentity_teacher_pay_tier": ("Current_Teacher_Pay_Tier", "picklist", "Tier 1 - Tier 8 mapped to CRM picklist"),
    "custentity_avg_teacher_score": ("Average_Teacher_Score", "double", "Teacher student evaluation average"),
    "custentity_avg_ta_score": ("Average_TA_Score", "double", "Teaching assistant score average"),
    "custentity_avg_demo_score": ("Average_Demo_Score", "double", "Demonstration score average"),
    "custentity_avg_lecture_score": ("Average_Lecture_Score", "double", "Lecture score average"),
    "custentity_satellite_affiliation": ("Satellite_Teacher_Affiliation_2", "lookup:Accounts", "Lookup to affiliated satellite Account if applicable"),

    # 9. Certifications & Milestones
    "custentity_examiner_notes": ("Certification_Notes", "textarea", "Examiner approval and scope notes"),
    "custentity_next_expected_milestone": ("Next_Expected_Milestone", "date", "YYYY-MM-DD"),
    "custentity_milestone_reached_date": ("Milestone_Reached_Date", "date", "Date achieved milestone e.g. 2023-02-09"),
    "custentity_milestone_reached": ("Milestone_Reached_1", "picklist", "e.g. '200 Classes Taught'"),
    "custentity_expected_next_tier_date": ("Expected_Next_Tier_Date", "date", "YYYY-MM-DD"),
    "custrecord_ta_certified_class": ("Certified_Teaching_Assistant", "multiselectpicklist", "Array of curriculum codes: ['CST', 'VM', 'NM', 'MA']"),

    # 10. Marketing & Portal Access
    "custentity_sms_opt_in": ("SMS_Opt_In", "boolean", "Texting preference: True / False"),
    "custentity_best_time_to_call": ("Best_Time_to_Call", "picklist", "Call time preferences"),
    "custentity_campaign_category": ("Campaign_Category", "picklist", "'Email', 'Online', 'Direct Mail', etc."),
    "custentity_region": ("Region", "picklist", "Territory/Region picklist"),
    "custentity_page_hits": ("Page_Hits", "integer", "Total web page hits tracked"),
    "custentity_online_forms_completed": ("Online_Forms_Completed", "integer", "Number of online web forms submitted"),
    "custentity_item_orders": ("Item_Orders", "integer", "Total item orders count"),
    "custentity_portal_types": ("Portal_Types", "picklist", "'IAHE', 'Staff', 'Affiliate'"),
    "custentity_give_access": ("Portal_Invite", "boolean", "Portal account access granted (True / False)"),
    "custentity_registration_information": ("Registration_Information", "text", "Online reg credentials or registration status memo"),

    # 11. Relationships & Staff Links
    "custentity_child_of": ("Child_of", "lookup:Accounts", "Parent account lookup if student is minor/child"),
    "custentity_referring_person": ("Referring_Person_Colleague_School", "lookup:Accounts", "Referral source Account lookup"),
    "companyname": ("Connections", "lookup:Accounts", "Associated company/clinic Account lookup"),
    "custentity_is_vendor_link": ("Vendor", "lookup:Vendors", "Link to matching Vendor record in Vendors module"),
    "custentity_crm_staff_id": ("CRM_Employee_Record_ID", "text", "NetSuite internal ID or staff record reference"),
    "custentity_crm_company_record": ("CRM_Company_Record", "text", "Company reference ID"),
    "custentity_apprentice_approved": ("Approved_to_Apprentice", "multiselectlookup:Class_Codes", "Array of approved Apprentice class codes"),
    "custentity_recommended_to_teach": ("Recommended_to_Teach", "multiselectlookup:Class_Codes", "Array of approved teaching class codes"),
    "custentity_old_ui_classes_taught": ("No_of_UI_Classes_Taught", "integer", "Count of UI workshops taught"),
    "custentity_old_bi_classes_taught": ("No_of_BI_Classes_Taught", "integer", "Count of BI workshops taught"),
    "custentity_epp_rep": ("Account_Exec_AE", "text", "Account executive / sales rep"),
    "custentity_sponsor_category": ("Sponsor_Category", "picklist", "Sponsor contract tier / category"),
}

CUSTOMER_SUBFORMS_MAPPING = {
    # NetSuite Addressbook Sublist -> Zoho CRM 'Address_information' Subform
    "Address_information": {
        "label": ("Address_Label", "text", "e.g. Main Clinic, Primary Address"),
        "city_id": ("IAHP_City", "lookup:City_Master", "Lookup ID of matching City in City_Master"),
        "street": ("Street_Name", "text", "Street address"),
        "zip": ("Zip_Code", "text", "Postal Code"),
        "country": ("Country", "text", "Country")
    },
    # NetSuite License Sublist -> Zoho CRM 'License_Information' Subform
    "License_Information": {
        "state": ("State", "text", "License issuing state/province (e.g. Florida)"),
        "license_number": ("License_Number", "text", "License ID (e.g. PT13490)"),
        "profession": ("Professional_Category", "text", "Physical Therapy"),
        "expiration_date": ("Expiry_Date", "date", "YYYY-MM-DD if present in NetSuite, else null/None")
    },
    # NetSuite Cert Cklist / Certifications Sublist -> Zoho CRM 'Certification_Checklist' Subform
    "Certification_Checklist": {
        "certification_level": ("Certification_Level", "picklist", "CS Techniques, CS Diplomate, VM Techniques, VM Practitioner, NM Certification, BI Diplomate"),
        "certificate_issued": ("Certificate_Issues", "date", "Certificate issuance date (YYYY-MM-DD)"),
        "practical_exam_date": ("Practical_Exam_Date", "date", "Prac. Exam Date (YYYY-MM-DD)"),
        "practical_exam_results_date": ("Practical_Exam_Results_Date", "date", "Prac. Exam Results Date (YYYY-MM-DD)"),
        "practical_examiner": ("Prac_Examiner_ID_and_Name", "text", "Practical examiner name/ID"),
        "practical_exam_percentage": ("Prac_Exam_Percentage", "double", "Practical exam score percentage"),
        "essay_exam_version": ("CST_Essay_Exam_Version1", "picklist", "Essay exam version: A, B, C, D"),
        "essay_exam_results": ("Essay_Exam_Results", "text", "Essay exam result summary"),
        "essay_results_date": ("Essay_Results_Date", "date", "Date essay results recorded"),
        "essay_examiner": ("Essay_Examiner_ID_and_Name", "text", "Essay examiner name/ID"),
        "case_studies_submitted": ("Case_Studies_Submitted", "date", "Date case studies submitted"),
        "preceptorship": ("Preceptorship", "date", "Preceptorship completion date"),
        "presentation_article": ("Presentation_Article", "date", "Presentation/article publication date")
    }
}

RELATED_MODULES_MAPPING = {
    # NetSuite Customer Academic/Course History -> Zoho CRM 'Classes_Taken' Module
    "Classes_Taken": {
        "Customer": "Lookup to Accounts (Account ID)",
        "Class": "Lookup to Products (Workshop Product matching Course Code & Dates, e.g. 'February 9, 2023 Florida')",
        "Class_Code": "Lookup to Class_Codes module (e.g. 'ATC', 'CSTAC')",
        "Registration_Date": "Registration Date from NetSuite (YYYY-MM-DD)",
        "Completed_Date": "Completion Date from NetSuite (YYYY-MM-DD)",
        "Status": "'Completed' / 'Registered'",
        "Name": "{Class_Code} - Completed"
    },
    # NetSuite Study Groups -> Zoho CRM 'Study_Group_Info' Module
    "Study_Group_Info": {
        "Customer_SG": "Lookup to Accounts",
        "Curriculum_SG": "Lookup to Curriculum_Master (CranioSacral Therapy / Visceral Manipulation)",
        "Name": "{Curriculum} Study Group - {Customer Name} ({City})",
        "City_SG": "City",
        "State_SG": "State",
        "Country_SG": "Country",
        "Active": "Boolean",
        "Fee_Details": "Fee info (e.g. $30)",
        "Meeting_Schedule": "Schedule details",
        "Specific_Location": "Venue description"
    },
    # NetSuite Registrations/Workshops -> Zoho CRM 'Staff_Activities' Module
    "Staff_Activities": {
        "Customer": "Lookup to Accounts",
        "Staff_Role": "Role (e.g. 'Instructor', 'Teaching Assistant')",
        "Staff_Confirm": "'Confirmed'",
        "Status": "'Registered'",
        "Start_Date": "Start Date (YYYY-MM-DD)",
        "End_Date": "End Date (YYYY-MM-DD)",
        "Doc_No": "Document Number",
        "Memo": "Course details / location"
    },
    # NetSuite Room Sharing Requests -> Zoho CRM 'Room_Share' Module
    "Room_Share": {
        "Customer": "Lookup to Accounts",
        "City": "City",
        "State": "State",
        "Room_Share_Status": "'Requested'",
        "Room_Share_Group": "'Female Room Share' / 'Male Room Share'",
        "Contact_method": "'Email' / 'Phone'"
    },
    # NetSuite Customer Notes -> Zoho CRM 'Notes' Module
    "Notes": {
        "Parent_Id": "Account ID",
        "se_module": "'Accounts'",
        "Note_Title": "Note Title / Author",
        "Note_Content": "Full note memo text"
    },
    # NetSuite Staff Qual -> Promotional Sponsor Related List 'Promotional_Sponsor35'
    "Promotional_Sponsor35": {
        "Endpoint": "POST /crm/v9/Accounts/{account_id}/Promotional_Sponsor35",
        "Promotional_Sponsor": "Lookup to Curriculum_Master ID (e.g. CranioSacral Therapy, Visceral Manipulation)",
        "Promotional_Sponsor_People": "Lookup to Account ID"
    },
    # NetSuite Staff Qual -> Certified/Qual to TA Related List 'Certified_Qual_to_TA36'
    "Certified_Qual_to_TA36": {
        "Endpoint": "POST /crm/v9/Accounts/{account_id}/Certified_Qual_to_TA36",
        "Certified_Qual_to_TA1": "Lookup to Class_Codes ID (e.g. CCPB1, CS1, CS2, SER1, SER2, TBS1, CSIR, CCPB2, TBS2, CSIRTH, CTTB1, CSIRPE, CSCN1, CTTB2, CSTAC)",
        "Certified_Qual_to_TA_People": "Lookup to Account ID"
    }
}
