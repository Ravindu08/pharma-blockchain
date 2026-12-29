import importlib.util
from pathlib import Path
import sys


BASE_DIR = Path(__file__).resolve().parents[1]
PIPELINE_DIR = BASE_DIR / 'integration' / 'pipeline'
module_path = PIPELINE_DIR / 'process_transaction.py'
spec = importlib.util.spec_from_file_location('process_transaction', module_path)
if spec is None or spec.loader is None:
    raise ImportError(f'Unable to load pipeline module from {module_path}')
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
process_transaction = module.process_transaction

base = {
    'brand': 'AMLOPIN 5',
    'manufacturer': 'Apex Pharma Ltd',
    'regNo': 'M123456',
    'country': 'INDIA',
    'validation': 'Full',
    'sender': 'Apex Pharma Ltd',
    'receiver': 'Osusala Pharmacy',
    'produced_quantity': 1000,
    'days_since_production': 40,
    'production_date': '2024-12-01',
}

candidates = [
    ('2025-01-15', 500),
    ('2025-02-15', 500),
    ('2025-03-15', 500),
    ('2025-03-15', 480),
    ('2025-03-15', 520),
    ('2025-04-15', 500),
]

for date_value, quantity in candidates:
    payload = dict(base, date=date_value, quantity=quantity)
    result = process_transaction(payload, use_mock_data=True, write_to_blockchain=False)
    print(date_value, quantity, result.decision, result.reasons, result.model_b_check)
