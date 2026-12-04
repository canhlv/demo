# Mini ERP demo

A Vietnamese Flask AppBuilder demo for business partners, quotations, contracts, invoices and purchasing. Each module has search, list, detail and administrative create, edit and delete screens. The four document types have line items with quantity, unit price and calculated line totals.

Use an Admin account for the AdminLTE dashboard at `/admin/` and to manage records. Assign the `User` role to accounts that need list and detail views only. Purchase orders select suppliers. Sales documents select customers. An invoice requires a contract for the same customer, and deleting a partner referenced by a document is restricted. Invoices are internal demo records.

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

Open http://127.0.0.1:5000 and sign in with the administrator created above. The default local database is a new SQLite file, `instance/erp.sqlite3`. Keep the previous CRM database as a separate file. Set `CRM_DATABASE_URL` to select a fresh database for this schema.

The admin dashboard serves the pinned AdminLTE 3.2.0 stylesheet locally with its [MIT license](static/vendor/adminlte/LICENSE). The CRUD pages use Flask AppBuilder's built-in layouts.

## Test

```powershell
python -m pytest -q
```

Tests create a temporary database and account. Use disposable data in this demo.
