from datetime import date

from flask_appbuilder import Model
from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, Integer, String
from sqlalchemy.orm import declared_attr, relationship


class BusinessPartner(Model):
    __tablename__ = "business_partner"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)
    email = Column(String(255), nullable=True)
    code = Column(String(32), unique=True)
    partner_type = Column(String(16), nullable=False, default="customer")
    phone = Column(String(40))
    address = Column(String(255))

    __table_args__ = (
        CheckConstraint("trim(name) <> ''", name="ck_business_partner_name_nonempty"),
        CheckConstraint(
            "partner_type IN ('customer', 'supplier')", name="ck_business_partner_type",
        ),
    )


    def __repr__(self):
        return self.name


class Document(Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True)
    reference = Column(String(64), unique=True, nullable=False)
    amount_vnd = Column(Integer, nullable=False, default=0)
    document_date = Column(Date, nullable=False, default=date.today)
    partner_id = Column(Integer, ForeignKey("business_partner.id"), nullable=False)

    @declared_attr
    def partner(cls):
        return relationship("BusinessPartner")

    @declared_attr
    def lines(cls):
        return relationship(cls.__name__ + "Line", cascade="all, delete-orphan")

    @property
    def line_total(self):
        return sum(line.line_total for line in self.lines)

    @declared_attr
    def __table_args__(cls):
        return (
            CheckConstraint(
                "amount_vnd >= 0",
                name=f"ck_{cls.__tablename__}_amount_vnd_nonnegative",
            ),
        )

    def __repr__(self):
        return self.reference


class Quotation(Document):
    __tablename__ = "quotation"
    stage = Column(String(16), nullable=False, default="draft")


class Contract(Document):
    __tablename__ = "contract"
    quotation_id = Column(Integer, ForeignKey("quotation.id"))
    quotation = relationship("Quotation")


class Invoice(Document):
    __tablename__ = "invoice"
    contract_id = Column(Integer, ForeignKey("contract.id"))
    contract = relationship("Contract")


class Purchase(Document):
    __tablename__ = "purchase"


class DocumentLine(Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True)
    product_code = Column(String(64), nullable=False)
    description = Column(String(255))
    quantity = Column(Integer, nullable=False, default=1)
    unit_price_vnd = Column(Integer, nullable=False, default=0)

    @declared_attr
    def document_id(cls):
        return Column(
            Integer, ForeignKey(cls.document_table + ".id", ondelete="CASCADE"), nullable=False,
        )

    @declared_attr
    def document(cls):
        return relationship(cls.document_model, back_populates="lines")

    @declared_attr
    def __table_args__(cls):
        return (
            CheckConstraint("quantity > 0", name=f"ck_{cls.__tablename__}_quantity"),
            CheckConstraint("unit_price_vnd >= 0", name=f"ck_{cls.__tablename__}_unit_price"),
        )

    @property
    def line_total(self):
        return self.quantity * self.unit_price_vnd

    def __repr__(self):
        return self.product_code


class QuotationLine(DocumentLine):
    __tablename__ = "quotation_line"
    document_table = "quotation"
    document_model = "Quotation"


class ContractLine(DocumentLine):
    __tablename__ = "contract_line"
    document_table = "contract"
    document_model = "Contract"


class InvoiceLine(DocumentLine):
    __tablename__ = "invoice_line"
    document_table = "invoice"
    document_model = "Invoice"


class PurchaseLine(DocumentLine):
    __tablename__ = "purchase_line"
    document_table = "purchase"
    document_model = "Purchase"
