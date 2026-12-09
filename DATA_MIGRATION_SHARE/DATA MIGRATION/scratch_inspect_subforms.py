from zoho_crm_client import ZohoCRMClient

client = ZohoCRMClient()
for mod in ['Address_information', 'License_Information', 'Certification_Checklist', 'International_Affiliates_Sponsors']:
    res = client.request('GET', f'settings/fields?module={mod}')
    fields = res.json().get('fields', [])
    print(f"\n=== Module: {mod} ===")
    for f in fields:
        print(f"   - {f.get('api_name')} : '{f.get('field_label')}' ({f.get('data_type')}) mandatory={f.get('system_mandatory') or f.get('required')}")
