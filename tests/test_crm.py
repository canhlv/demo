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
        partner = BusinessPartner(name=f"Partner for {route}")
        db.session.add(partner)
        db.session.commit()
        partner_id = partner.id

    reference = f"E2E-{route}"
    base = f"/{route}"
    form = {"reference": reference, "partner": str(partner_id), "amount_vnd": "125000"}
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
        "name": name, "email": "partner@example.invalid",
        "csrf_token": csrf(client.get(add_path)),
    })
    assert response.status_code == 302
    with app.app_context():
        item_id = db.session.query(BusinessPartner).filter_by(name=name).one().id
    assert name.encode() in client.get(f"{base}/list/").data
    assert name.encode() in client.get(f"{base}/show/{item_id}").data
    edit_path = f"{base}/edit/{item_id}"
    response = client.post(edit_path, data={
        "name": "Updated partner", "email": "partner@example.invalid",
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
