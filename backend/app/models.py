
from .extensions import db
from datetime import datetime, timezone


def utcnow_naive():
    """Return UTC time as naive datetime for the existing SQLite columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Complaint(db.Model):
    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)

    complaint_ref = db.Column(
        db.String(30),
        unique=True,
        nullable=False
    )

    incident_date = db.Column(db.Date, nullable=True)

    description = db.Column(db.Text, nullable=False)

    amount_lost = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="Pending"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utcnow_naive
    )

    extracted_identifiers = db.relationship(
        "ExtractedIdentifier",
        back_populates="complaint",
        cascade="all, delete-orphan"
    )


class ExtractedIdentifier(db.Model):
    __tablename__ = "extracted_identifiers"

    id = db.Column(db.Integer, primary_key=True)

    complaint_id = db.Column(
        db.Integer,
        db.ForeignKey("complaints.id"),
        nullable=False,
        index=True
    )

    identifier_type = db.Column(
        db.String(30),
        nullable=False
    )

    normalized_value = db.Column(
        db.String(255),
        nullable=False
    )

    masked_value = db.Column(
        db.String(255),
        nullable=False
    )

    identifier_hash = db.Column(
        db.String(64),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utcnow_naive
    )

    complaint = db.relationship(
        "Complaint",
        back_populates="extracted_identifiers"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "complaint_id",
            "identifier_type",
            "identifier_hash",
            name="uq_complaint_identifier"
        ),
    )

class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)

    transaction_ref = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    # Store canonical identifiers, e.g. UPI:demo@sampleupi
    source = db.Column(
        db.String(255),
        nullable=False,
        index=True
    )

    destination = db.Column(
        db.String(255),
        nullable=False,
        index=True
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    timestamp = db.Column(
        db.DateTime,
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utcnow_naive
    )
