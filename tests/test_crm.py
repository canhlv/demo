"""HTTP-level CRM canary tests for authentication, CSRF and actual CRUD."""

import re
from uuid import uuid4

import pytest

from app import (
    BusinessPartner,
    Contract,
    Invoice,
    Purchase,
    Quotation,
    create_app,
    db,
)
from models import QuotationLine


@pytest.fixture(scope="module")
def crm(tmp_path_factory):
    path = tmp_path_factory.mktemp("crm") / "test.sqlite3"
    app = create_app({
        "SECRET_KEY": uuid4().hex,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path.as_posix()}",
        "TESTING": True,
    })
    builder = app.extensions["crm_builder"]
    password = uuid4().hex
    with app.app_context():
        user = builder.sm.add_user(
            username="crm-test",
            first_name="CRM",
            last_name="Test",
            email="crm@example.invalid",
            role=builder.sm.find_role("Admin"),
            password=password,
        )
        assert user
    return app, password


def csrf(response):
    assert response.status_code == 200
    match = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', response.data)
    assert match, "Form did not render a CSRF token"
    return match[1].decode()


@pytest.fixture
def authenticated(crm):
    app, password = crm
    client = app.test_client()
    response = client.post("/login/", data={
        "username": "crm-test",
        "password": password,
        "csrf_token": csrf(client.get("/login/")),
    })
    assert response.status_code == 302
    return app, client


def test_unregistered_client_cannot_use_crud(crm):
    app, _ = crm
    client = app.test_client()
    response = client.get("/partners/list/")
    assert response.status_code == 302
    assert "/login/" in response.location


def test_partner_name_is_stripped_on_save(authenticated):
    app, client = authenticated
    email = f"{uuid4().hex}@example.invalid"
    created = client.post(
        "/partners/add",
        data={
            "name": "  Acme  Corp  ",
            "email": email,
            "partner_type": "customer",
            "csrf_token": csrf(client.get("/partners/add")),
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    with app.app_context():
        partner = db.session.query(BusinessPartner).filter_by(email=email).one()
        assert partner.name == "Acme  Corp"
        partner_id = partner.id
    updated = client.post(
        f"/partners/edit/{partner_id}",
        data={
            "name": "  Beta  LLC  ",
            "email": email,
            "partner_type": "customer",
            "csrf_token": csrf(client.get(f"/partners/edit/{partner_id}")),
        },
        follow_redirects=True,
    )
    assert updated.status_code == 200
    with app.app_context():
        partner = db.session.query(BusinessPartner).filter_by(id=partner_id).one()
        assert partner.name == "Beta  LLC"


def test_auth_and_style_are_rendered(authenticated):
    _, client = authenticated
    response = client.get("/partners/list/")
    assert response.status_code == 200
    assert b"/static/crm.css" in response.data
    assert client.get("/static/crm.css").status_code == 200
    home = client.get("/")
    assert home.status_code == 200
    for route in ("partners", "quotations", "contracts", "invoices", "purchases"):
        assert f"/{route}/list/".encode() in home.data


@pytest.mark.parametrize(
    ("route", "model"),
    [
        ("quotations", Quotation),
        ("contracts", Contract),
        ("invoices", Invoice),
        ("purchases", Purchase),
    ],
)
def test_document_crud(authenticated, route, model):
    app, client = authenticated
    with app.app_context():
        partner = BusinessPartner(
            name=f"Partner for {route}", partner_type="supplier" if route == "purchases" else "customer",
        )
        db.session.add(partner)
        db.session.commit()
        partner_id = partner.id
        related = {}
        if route == "invoices":
            contract = Contract(reference="INV-FIXTURE-CT", partner_id=partner_id)
            db.session.add(contract)
            db.session.commit()
            related["contract"] = str(contract.id)
        elif route == "quotations":
            related["stage"] = "draft"

    reference = f"E2E-{route}"
    base = f"/{route}"
    form = {
        "reference": reference, "partner": str(partner_id), "amount_vnd": "125000",
        "document_date": "2026-12-05", **related,
    }
    add = client.post(f"{base}/add", data={
        **form, "csrf_token": csrf(client.get(f"{base}/add")),
    })
    assert add.status_code == 302
    with app.app_context():
        item = db.session.query(model).filter_by(reference=reference).one()
        assert item.partner_id == partner_id and item.amount_vnd == 125000
        item_id = item.id

    assert reference.encode() in client.get(f"{base}/list/").data
    assert reference.encode() in client.get(f"{base}/show/{item_id}").data
    edit_path = f"{base}/edit/{item_id}"
    update = client.post(edit_path, data={
        **form, "amount_vnd": "130000", "csrf_token": csrf(client.get(edit_path)),
    })
    assert update.status_code == 302
    with app.app_context():
        assert db.session.get(model, item_id).amount_vnd == 130000

    delete_path = f"{base}/delete/{item_id}"
    assert client.get(delete_path).status_code == 302
    assert client.post(delete_path).status_code == 400
    with app.app_context():
        assert db.session.get(model, item_id) is not None
    delete = client.post(delete_path, data={"csrf_token": csrf(client.get(edit_path))})
    assert delete.status_code == 302
    with app.app_context():
        assert db.session.get(model, item_id) is None


def test_business_partner_crud(authenticated):
    app, client = authenticated
    base = "/partners"
    name = "CRUD partner"
    add_path = f"{base}/add"
    response = client.post(add_path, data={
        "name": name, "email": "partner@example.invalid", "partner_type": "customer",
        "csrf_token": csrf(client.get(add_path)),
    })
    assert response.status_code == 302
    with app.app_context():
        item_id = db.session.query(BusinessPartner).filter_by(name=name).one().id
    assert name.encode() in client.get(f"{base}/list/").data
    assert name.encode() in client.get(f"{base}/show/{item_id}").data
    edit_path = f"{base}/edit/{item_id}"
    response = client.post(edit_path, data={
        "name": "Updated partner", "email": "partner@example.invalid", "partner_type": "customer",
        "csrf_token": csrf(client.get(edit_path)),
    })
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(BusinessPartner, item_id).name == "Updated partner"
    response = client.post(f"{base}/delete/{item_id}", data={
        "csrf_token": csrf(client.get(edit_path)),
    })
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(BusinessPartner, item_id) is None


@pytest.mark.parametrize(("original_code", "submitted_code", "expected_code"), [
    ("BP-KEEP-001", "", "BP-KEEP-001"),
    ("BP-KEEP-002", "  ", "BP-KEEP-002"),
    ("BP-KEEP-003", "BP-NEW-001", "BP-NEW-001"),
])
def test_partner_code_on_edit(authenticated, original_code, submitted_code, expected_code):
    app, client = authenticated
    with app.app_context():
        partner = BusinessPartner(
            code=original_code, name=f"Existing {original_code}", partner_type="customer",
        )
        db.session.add(partner)
        db.session.commit()
        partner_id = partner.id

    path = f"/partners/edit/{partner_id}"
    updated_name = f"Updated {original_code}"
    response = client.post(path, data={
        "name": updated_name, "code": submitted_code, "partner_type": "customer",
        "csrf_token": csrf(client.get(path)),
    })

    assert response.status_code == 302
    with app.app_context():
        partner = db.session.get(BusinessPartner, partner_id)
        assert partner.name == updated_name
        assert partner.code == expected_code


def test_admin_dashboard_and_reader_role(authenticated):
    app, admin = authenticated
    dashboard = admin.get("/admin/")
    assert dashboard.status_code == 200
    css = "/static/vendor/adminlte/adminlte.min.css"
    assert css.encode() in dashboard.data
    assert admin.get(css).status_code == 200
    password = uuid4().hex
    with app.app_context():
        manager = app.extensions["crm_builder"].sm
        assert manager.add_user(
            username="erp-reader", first_name="ERP", last_name="Reader",
            email="reader@example.invalid", role=manager.find_role("User"), password=password,
        )
    reader = app.test_client()
    reader_token = csrf(reader.get("/login/"))
    login = reader.post("/login/", data={
        "username": "erp-reader", "password": password,
        "csrf_token": reader_token,
    })
    assert login.status_code == 302
    assert reader.get("/partners/list/").status_code == 200
    assert reader.get("/admin/").status_code == 403
    assert reader.get("/partners/add").status_code == 403
    denied = reader.post("/partners/add", data={
        "name": "Unauthorized change", "partner_type": "customer",
        "csrf_token": reader_token,
    })
    assert denied.status_code == 403
    with app.app_context():
        assert db.session.query(BusinessPartner).filter_by(name="Unauthorized change").count() == 0


def test_document_lines_compute_total_and_partner_delete_is_restricted(authenticated):
    app, client = authenticated
    with app.app_context():
        partner = BusinessPartner(name="Referenced partner")
        quotation = Quotation(reference="LINE-Q", partner=partner)
        db.session.add(quotation)
        db.session.commit()
        quotation_id = quotation.id
        partner_id = partner.id
    form_url = "/quotation-lines/add"
    response = client.post(form_url, data={
        "document": str(quotation_id), "product_code": "A-1", "quantity": "3",
        "unit_price_vnd": "15000", "description": "Dòng thử",
        "csrf_token": csrf(client.get(form_url)),
    })
    assert response.status_code == 302
    with app.app_context():
        line = db.session.query(QuotationLine).filter_by(product_code="A-1").one()
        assert line.document_id == quotation_id
        assert line.line_total == 45000
        assert db.session.get(Quotation, quotation_id).line_total == 45000
    client.post(f"/partners/delete/{partner_id}", data={
        "csrf_token": csrf(client.get(f"/partners/edit/{partner_id}")),
    })
    with app.app_context():
        assert db.session.get(BusinessPartner, partner_id) is not None


@pytest.mark.parametrize(("model", "original_role", "new_role"), [
    (Quotation, "customer", "supplier"),
    (Purchase, "supplier", "customer"),
])
def test_referenced_partner_keeps_document_role(authenticated, model, original_role, new_role):
    app, client = authenticated
    name = f"ERP role check {original_role}"
    with app.app_context():
        partner = BusinessPartner(name=name, partner_type=original_role)
        db.session.add(model(reference=f"ROLE-{original_role}", partner=partner))
        db.session.commit()
        partner_id = partner.id
    route = f"/partners/edit/{partner_id}"
    response = client.post(route, data={
        "name": name, "partner_type": new_role,
        "csrf_token": csrf(client.get(route)),
    }, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(BusinessPartner, partner_id).partner_type == original_role
