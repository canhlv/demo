# Mini CRM demo

A Flask AppBuilder demo for Business Partners, Quotations, Contracts, Invoices and Purchasing. Each module provides authenticated list, detail, create, edit and delete screens. Search is available in the module lists.

## Run locally

Use Python 3.12.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-test.txt
$env:CRM_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
flask --app app:create_app fab create-admin
flask --app app:create_app run
```

Open http://127.0.0.1:5000 and sign in with the administrator created above. The local database is SQLite. Set CRM_DATABASE_URL to use a different SQLite file or a supported SQLAlchemy database.

## Test

```powershell
python -m pytest -q
```

Tests create a temporary database and account. Use disposable data in this demo.
