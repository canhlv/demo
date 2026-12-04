from flask_appbuilder import Model
from sqlalchemy import CheckConstraint, Column, ForeignKey, Integer, String
from sqlalchemy.orm import declared_attr, relationship


class BusinessPartner(Model):
    __tablename__ = "business_partner"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), unique=True, nullable=False)
    email = Column(String(255), nullable=True)

    __table_args__ = (
        CheckConstraint("trim(name) <> ''", name="ck_business_partner_name_nonempty"),
    )


    def __repr__(self):
        return self.name


class Document(Model):
    __abstract__ = True

    id = Column(Integer, primary_key=True)
    reference = Column(String(64), unique=True, nullable=False)
    amount_vnd = Column(Integer, nullable=False, default=0)
    partner_id = Column(Integer, ForeignKey("business_partner.id"), nullable=False)

    @declared_attr
    def partner(cls):
        return relationship("BusinessPartner")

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


class Contract(Document):
    __tablename__ = "contract"


class Invoice(Document):
    __tablename__ = "invoice"


class Purchase(Document):
    __tablename__ = "purchase"
