import json

with open('DATA MIGRATION/extracted_crm_schemas.json', 'r', encoding='utf-8') as f:
    schemas = json.load(f)

for mod, fields in schemas.items():
    print(f"\n==========================================")
    print(f"MODULE: {mod} ({len(fields)} fields)")
    print(f"==========================================")
    for f in fields:
        p_vals = f" | Picklist: {f['pick_list_values'][:5]}..." if f.get('pick_list_values') else ""
        print(f"  {f['api_name']} | Label: '{f['label']}' | Type: {f['data_type']} | Required: {f['required']} | ReadOnly: {f['read_only']}{p_vals}")
