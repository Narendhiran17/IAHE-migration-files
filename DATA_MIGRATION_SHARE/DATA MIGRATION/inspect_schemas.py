import sys
import os
import json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from zoho_crm_client import ZohoCRMClient

client = ZohoCRMClient()

modules_to_inspect = [
    'Emails',
    'Classes_Taken',
    'Future_Class_Registration',
    'Invoices',
    'Notes',
    'PEI_Notes',
    'Contacts',
    'Address_information',
    'License_Information',
    'Certification_Checklist'
]

schema_results = {}

for mod in modules_to_inspect:
    res = client.request('GET', f'settings/fields?module={mod}')
    if res and res.status_code == 200:
        fields = res.json().get('fields', [])
        schema_results[mod] = []
        for f in fields:
            schema_results[mod].append({
                'api_name': f.get('api_name'),
                'label': f.get('field_label'),
                'data_type': f.get('data_type'),
                'read_only': f.get('read_only'),
                'required': f.get('system_mandatory') or f.get('required'),
                'length': f.get('length'),
                'pick_list_values': [p.get('actual_value') for p in f.get('pick_list_values', [])] if f.get('pick_list_values') else None
            })
        print(f"Module {mod}: {len(schema_results[mod])} fields retrieved.")
    else:
        print(f"Module {mod}: Failed with status {res.status_code if res else 'None'}")

with open('DATA MIGRATION/extracted_crm_schemas.json', 'w', encoding='utf-8') as f:
    json.dump(schema_results, f, indent=2)

print("Saved all schemas to DATA MIGRATION/extracted_crm_schemas.json")
