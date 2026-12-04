"""Application factory for the Mini ERP demo."""

import os
from datetime import date
from uuid import uuid4

from flask import Flask, abort, render_template
from flask_appbuilder import AppBuilder, IndexView, Model, ModelView
from flask_appbuilder.models.sqla.interface import SQLAInterface
from flask_appbuilder.security.manager import AUTH_DB
from flask_login import current_user, login_required
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event
from wtforms import SelectField

from models import (
    BusinessPartner, Contract, ContractLine, Invoice, InvoiceLine, Purchase, PurchaseLine,
    Quotation, QuotationLine,
)

db = SQLAlchemy(model_class=Model)


class CRMIndexView(IndexView):
    index_template = "crm_index.html"


class BusinessPartnerView(ModelView):
    route_base = "/partners"
    list_columns = ["code", "name", "partner_type", "email"]
    search_columns = ["code", "name", "email"]
    label_columns = {
        "code": "Mã đối tác", "name": "Tên đối tác", "email": "Email",
        "partner_type": "Loại đối tác", "phone": "Điện thoại", "address": "Địa chỉ",
    }
    form_extra_fields = {
        "partner_type": SelectField(
            "Loại đối tác", choices=[("customer", "Khách hàng"), ("supplier", "Nhà cung cấp")],
            default="customer",
        ),
    }

    @staticmethod
    def _strip_partner_name(item):
        name = getattr(item, "name", None)
        if isinstance(name, str):
            item.name = name.strip()

    def pre_add(self, item):
        self._strip_partner_name(item)
        if not item.code:
            item.code = "BP-" + uuid4().hex[:16].upper()
        if not item.partner_type:
            item.partner_type = "customer"

    def pre_update(self, item):
        self._strip_partner_name(item)
        if isinstance(item.code, str):
            item.code = item.code.strip()
        with db.session.no_autoflush:
            if not item.code:
                stored_code = db.session.query(BusinessPartner.code).filter(
                    BusinessPartner.id == item.id
                ).scalar()
                if stored_code:
                    item.code = stored_code
            if item.partner_type == "supplier" and db.session.query(
                db.session.query(Quotation).filter(Quotation.partner == item).exists()
                | db.session.query(Contract).filter(Contract.partner == item).exists()
                | db.session.query(Invoice).filter(Invoice.partner == item).exists()
            ).scalar():
                raise ValueError(
                    "Không thể đổi khách hàng đã có báo giá, hợp đồng hoặc hóa đơn thành nhà cung cấp."
                )
            if item.partner_type == "customer" and db.session.query(
                db.session.query(Purchase).filter(Purchase.partner == item).exists()
            ).scalar():
                raise ValueError(
                    "Không thể đổi nhà cung cấp đã có đơn mua thành khách hàng."
                )


class DocumentView(ModelView):
    list_columns = ["reference", "document_date", "partner", "amount_vnd", "line_total"]
    add_columns = ["reference", "document_date", "partner", "amount_vnd"]
    edit_columns = add_columns
    form_args = {"document_date": {"default": date.today}}
    search_columns = ["reference", "partner"]
    label_columns = {
        "reference": "Mã chứng từ",
        "partner": "Đối tác",
        "amount_vnd": "Giá trị (VND)",
        "document_date": "Ngày chứng từ",
        "line_total": "Tổng chi tiết (VND)",
        "stage": "Trạng thái",
        "quotation": "Báo giá",
        "contract": "Hợp đồng",
        "lines": "Chi tiết",
    }

    partner_type = "customer"

    def pre_add(self, item):
        if item.partner is None or item.partner.partner_type != self.partner_type:
            label = "nhà cung cấp" if self.partner_type == "supplier" else "khách hàng"
            raise ValueError(f"Chứng từ này cần đối tác là {label}.")

    def pre_update(self, item):
        self.pre_add(item)


class QuotationView(DocumentView):
    route_base = "/quotations"
    add_columns = [*DocumentView.add_columns, "stage"]
    edit_columns = add_columns
    form_extra_fields = {
        "stage": SelectField(
            "Trạng thái",
            choices=[("draft", "Bản nháp"), ("sent", "Đã gửi"), ("approved", "Khách hàng duyệt")],
            default="draft",
        ),
    }


class ContractView(DocumentView):
    route_base = "/contracts"
    add_columns = [*DocumentView.add_columns, "quotation"]
    edit_columns = add_columns

    def pre_add(self, item):
        super().pre_add(item)
        if item.quotation and item.quotation.partner.id != item.partner.id:
            raise ValueError("Báo giá phải thuộc cùng khách hàng với hợp đồng.")


class InvoiceView(DocumentView):
    route_base = "/invoices"
    add_columns = [*DocumentView.add_columns, "contract"]
    edit_columns = add_columns

    def pre_add(self, item):
        super().pre_add(item)
        if not item.contract or item.contract.partner.id != item.partner.id:
            raise ValueError("Hóa đơn cần hợp đồng thuộc cùng khách hàng.")


class PurchaseView(DocumentView):
    route_base = "/purchases"
    partner_type = "supplier"


class DocumentLineView(ModelView):
    list_columns = ["document", "product_code", "quantity", "unit_price_vnd", "line_total"]
    show_columns = [*list_columns, "description"]
    search_columns = ["product_code", "description"]
    label_columns = {
        "document": "Chứng từ", "product_code": "Mã sản phẩm", "description": "Mô tả",
        "quantity": "Số lượng", "unit_price_vnd": "Đơn giá (VND)", "line_total": "Thành tiền (VND)",
    }


class QuotationLineView(DocumentLineView):
    route_base = "/quotation-lines"


class ContractLineView(DocumentLineView):
    route_base = "/contract-lines"


class InvoiceLineView(DocumentLineView):
    route_base = "/invoice-lines"


class PurchaseLineView(DocumentLineView):
    route_base = "/purchase-lines"


ERP_MODULES = (
    (BusinessPartnerView, BusinessPartner, "Đối tác"),
    (QuotationView, Quotation, "Báo giá"),
    (ContractView, Contract, "Hợp đồng"),
    (InvoiceView, Invoice, "Hóa đơn"),
    (PurchaseView, Purchase, "Mua hàng"),
)
ERP_LINES = (
    (QuotationView, QuotationLineView, QuotationLine, "Chi tiết báo giá"),
    (ContractView, ContractLineView, ContractLine, "Chi tiết hợp đồng"),
    (InvoiceView, InvoiceLineView, InvoiceLine, "Chi tiết hóa đơn"),
    (PurchaseView, PurchaseLineView, PurchaseLine, "Chi tiết đơn mua"),
)


def render_admin_dashboard():
    if not any(role.name == "Admin" for role in current_user.roles):
        abort(403)
    modules = [
        {"label": label, "endpoint": view.__name__ + ".list",
         "count": db.session.query(model).count()}
        for view, model, label in ERP_MODULES
    ]
    return render_template("erp_admin.html", modules=modules)


def enable_sqlite_foreign_keys(connection, _):
    cursor = connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        APP_NAME="Mini ERP",
        AUTH_TYPE=AUTH_DB,
        AUTH_USER_REGISTRATION=False,
        SECRET_KEY=os.getenv("CRM_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.getenv("CRM_DATABASE_URL", "sqlite:///erp.sqlite3"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if config is not None:
        app.config.update(config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Set CRM_SECRET_KEY before running Mini ERP")

    CSRFProtect(app)
    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", enable_sqlite_foreign_keys)
        db.create_all()
        builder = AppBuilder(
            app, db.session, base_template="crm_layout.html", indexview=CRMIndexView,
        )
        for parent, view, model, label in ERP_LINES:
            view.datamodel = SQLAInterface(model, db.session)
            parent.related_views = [view]
            builder.add_view(view, label, category="Chi tiết")
        for view, model, label in ERP_MODULES:
            view.datamodel = SQLAInterface(model, db.session)
            builder.add_view(view, label)
        role = builder.sm.add_role("User")
        view_labels = [(view, label) for view, _, label in ERP_MODULES]
        view_labels += [(view, label) for _, view, _, label in ERP_LINES]
        for view, label in view_labels:
            for permission, name in (("can_list", view.__name__), ("can_show", view.__name__),
                                     ("menu_access", label)):
                permission_view = builder.sm.find_permission_view_menu(permission, name)
                if permission_view is not None:
                    builder.sm.add_permission_role(role, permission_view)
        category = builder.sm.find_permission_view_menu("menu_access", "Chi tiết")
        if category is not None:
            builder.sm.add_permission_role(role, category)
        app.extensions["crm_builder"] = builder
    app.add_url_rule("/admin/", "erp_admin", login_required(render_admin_dashboard))
    return app
