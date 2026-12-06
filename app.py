"""Application factory for the Mini CRM demo."""

import os

from flask import Flask
from flask_appbuilder import AppBuilder, IndexView, Model, ModelView
from flask_appbuilder.models.sqla.interface import SQLAInterface
from flask_appbuilder.security.manager import AUTH_DB
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event

from models import BusinessPartner, Contract, Invoice, Purchase, Quotation

db = SQLAlchemy(model_class=Model)


class CRMIndexView(IndexView):
    index_template = "crm_index.html"


class BusinessPartnerView(ModelView):
    route_base = "/partners"
    list_columns = ["name", "email"]
    search_columns = ["name", "email"]
    label_columns = {"name": "Tên đối tác", "email": "Email"}

    @staticmethod
    def _strip_partner_name(item):
        name = getattr(item, "name", None)
        if isinstance(name, str):
            item.name = name.strip()

    def pre_add(self, item):
        self._strip_partner_name(item)

    def pre_update(self, item):
        self._strip_partner_name(item)


class DocumentView(ModelView):
    list_columns = ["reference", "partner", "amount_vnd"]
    search_columns = ["reference", "partner"]
    label_columns = {
        "reference": "Mã chứng từ",
        "partner": "Đối tác",
        "amount_vnd": "Giá trị (VND)",
    }


class QuotationView(DocumentView):
    route_base = "/quotations"


class ContractView(DocumentView):
    route_base = "/contracts"


class InvoiceView(DocumentView):
    route_base = "/invoices"


class PurchaseView(DocumentView):
    route_base = "/purchases"


def enable_sqlite_foreign_keys(connection, _):
    cursor = connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        APP_NAME="Mini CRM",
        AUTH_TYPE=AUTH_DB,
        AUTH_USER_REGISTRATION=False,
        SECRET_KEY=os.getenv("CRM_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv("CRM_DATABASE_URL", "sqlite:///crm.sqlite3"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if config is not None:
        app.config.update(config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set CRM_SECRET_KEY before running Mini CRM")

    CSRFProtect(app)
    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", enable_sqlite_foreign_keys)
        db.create_all()
        builder = AppBuilder(
            app, db.session, base_template="crm_layout.html", indexview=CRMIndexView,
        )
        for view, model, label in (
            (BusinessPartnerView, BusinessPartner, "Đối tác"),
            (QuotationView, Quotation, "Báo giá"),
            (ContractView, Contract, "Hợp đồng"),
            (InvoiceView, Invoice, "Hóa đơn"),
            (PurchaseView, Purchase, "Mua hàng"),
        ):
            view.datamodel = SQLAInterface(model, db.session)
            builder.add_view(view, label)
        app.extensions["crm_builder"] = builder
    import json
    from flask import render_template
    with open(os.path.join(app.static_folder, "trend-landing", "catalog.json"), encoding="utf-8") as catalog_file:
        catalog = json.load(catalog_file)

    @app.route("/trend-landing/")
    def trend_landing():
        return render_template("trend_landing.html", products=catalog["products"])

    return app
