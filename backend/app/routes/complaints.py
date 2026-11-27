from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models import Complaint, ExtractedIdentifier
from datetime import date
from decimal import Decimal, InvalidOperation
from sqlalchemy.exc import IntegrityError
from app.services.complaint_identifier_service import process_complaint_identifiers

complaints_bp = Blueprint("complaints", __name__)

def serialize_complaint(complaint):
    return {
        "id": complaint.id,
        "complaint_ref": complaint.complaint_ref,
        "incident_date": (
            complaint.incident_date.isoformat()
            if complaint.incident_date else None
        ),
        "description": complaint.description,
        "amount_lost": str(complaint.amount_lost),
        "status": complaint.status,
        "created_at": (
            complaint.created_at.isoformat()
            if complaint.created_at else None
        ),
        "extracted_identifiers": [
            {
                "id": identifier.id,
                "identifier_type": identifier.identifier_type,
                "masked_value": identifier.masked_value,
            }
            for identifier in complaint.extracted_identifiers
        ],
    }



@complaints_bp.route("/api/complaints", methods=["POST"])
def create_complaint():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request must contain valid JSON"}), 400

    complaint_ref = data.get("complaint_ref")
    description = data.get("description")

    if not isinstance(complaint_ref, str) or not complaint_ref.strip():
        return jsonify({"error": "Complaint reference is required"}), 400

    if not isinstance(description, str) or not description.strip():
        return jsonify({"error": "Description is required"}), 400

    incident_date = None

    if data.get("incident_date"):
        try:
            incident_date = date.fromisoformat(data["incident_date"])
        except (ValueError, TypeError):
            return jsonify({
                "error": "Incident date must use YYYY-MM-DD format"
            }), 400

    try:
        amount_lost = Decimal(str(data.get("amount_lost", 0)))

        if not amount_lost.is_finite() or amount_lost < 0:
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        return jsonify({"error": "Invalid amount_lost value"}), 400

    status = data.get("status", "Pending")

    if status not in ["Pending", "Under Review", "Resolved"]:
        return jsonify({"error": "Invalid complaint status"}), 400

    complaint = Complaint(
        complaint_ref=complaint_ref.strip(),
        incident_date=incident_date,
        description=description.strip(),
        amount_lost=amount_lost,
        status=status
    )

    try:
        # Save the complaint temporarily to generate its ID
        db.session.add(complaint)
        db.session.flush()

        # Extract, normalize, mask and store identifiers
        identifier_count = process_complaint_identifiers(
            complaint.id,
            complaint.description
        )

        # Save complaint and identifiers together
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Complaint reference already exists"
        }), 409

    except Exception:
        import traceback
        traceback.print_exc()

        db.session.rollback()
        return jsonify({
            "error": "Failed to create complaint or process identifiers"
        }), 500
    return jsonify({
        "message": "Complaint created successfully",
        "complaint": serialize_complaint(complaint),
        "identifiers_extracted": identifier_count
    }), 201

@complaints_bp.route("/api/complaints", methods=["GET"])
def get_complaints():

    complaints = Complaint.query.all()

    result = []

    for complaint in complaints:
        result.append(serialize_complaint(complaint))

    return jsonify({
        "count": len(result),
        "complaints": result
    }), 200



@complaints_bp.route("/api/complaints/<int:complaint_id>", methods=["GET"])
def get_complaint(complaint_id):

    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({
            "error": "Complaint not found"
        }), 404

    return jsonify({
        "complaint": serialize_complaint(complaint)
    }), 200


@complaints_bp.route("/api/complaints/<int:complaint_id>", methods=["PUT"])
def update_complaint(complaint_id):

    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({
            "error": "Complaint not found"
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request must contain valid JSON"
        }), 400

    if "complaint_ref" in data:
        complaint_ref = data["complaint_ref"]

        if not isinstance(complaint_ref, str) or not complaint_ref.strip():
            return jsonify({
                "error": "Invalid complaint reference"
            }), 400

        complaint.complaint_ref = complaint_ref.strip()

    description_changed = False

    if "description" in data:
        description = data["description"]

        if not isinstance(description, str) or not description.strip():
            return jsonify({
                "error": "Description cannot be empty"
            }), 400

        complaint.description = description.strip()
        description_changed = True

    if "incident_date" in data:
        if data["incident_date"] is None:
            complaint.incident_date = None
        else:
            try:
                complaint.incident_date = date.fromisoformat(
                    data["incident_date"]
                )
            except (ValueError, TypeError):
                return jsonify({
                    "error": "Incident date must use YYYY-MM-DD format"
                }), 400

    if "amount_lost" in data:
        try:
            amount = Decimal(str(data["amount_lost"]))

            if not amount.is_finite() or amount < 0:
                raise InvalidOperation

            complaint.amount_lost = amount

        except (InvalidOperation, ValueError):
            return jsonify({
                "error": "Invalid amount_lost value"
            }), 400

    if "status" in data:
        status = data["status"]

        if status not in ["Pending", "Under Review", "Resolved"]:
            return jsonify({
                "error": "Invalid complaint status"
            }), 400

        complaint.status = status

    try:
        if description_changed:
            # Keep extracted graph identifiers aligned with the edited text.
            ExtractedIdentifier.query.filter_by(
                complaint_id=complaint.id
            ).delete(synchronize_session=False)
            process_complaint_identifiers(
                complaint.id, complaint.description
            )

        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Complaint reference already exists"
        }), 409

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to update complaint or refresh identifiers"
        }), 500

    return jsonify({
    "message": "Complaint updated successfully",
    "complaint": serialize_complaint(complaint)
    }), 200


@complaints_bp.route("/api/complaints/<int:complaint_id>", methods=["DELETE"])
def delete_complaint(complaint_id):

    complaint = db.session.get(Complaint, complaint_id)

    if complaint is None:
        return jsonify({
            "error": "Complaint not found"
        }), 404

    try:
        db.session.delete(complaint)
        db.session.commit()

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Failed to delete complaint"
        }), 500

    return jsonify({
        "message": "Complaint deleted successfully",
        "complaint_id": complaint_id
    }), 200



@complaints_bp.route("/api/complaints/search", methods=["GET"])
def search_complaints():

    search_term = request.args.get("complaint_ref", "").strip()

    if not search_term:
        return jsonify({
            "error": "Complaint reference is required for search"
        }), 400

    complaints = Complaint.query.filter(
        Complaint.complaint_ref.ilike(f"%{search_term}%")
    ).all()

    results = []

    for complaint in complaints:
        results.append(serialize_complaint(complaint))

    return jsonify({
        "count": len(results),
        "complaints": results
    }), 200


@complaints_bp.route("/api/complaints/filter", methods=["GET"])
def filter_complaints():

    status = request.args.get("status", "").strip()

    allowed_statuses = ["Pending", "Under Review", "Resolved"]

    if not status:
        return jsonify({
            "error": "Complaint status is required"
        }), 400

    if status not in allowed_statuses:
        return jsonify({
            "error": "Invalid complaint status"
        }), 400

    complaints = Complaint.query.filter_by(status=status).all()

    results = []

    for complaint in complaints:
        results.append(serialize_complaint(complaint))

    return jsonify({
        "count": len(results),
        "complaints": results
    }), 200


@complaints_bp.route("/api/complaints/filter/date", methods=["GET"])
def filter_complaints_by_date():

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    if not start_date and not end_date:
        return jsonify({
            "error": "At least one date is required"
        }), 400

    try:
        parsed_start = (
            date.fromisoformat(start_date)
            if start_date else None
        )

        parsed_end = (
            date.fromisoformat(end_date)
            if end_date else None
        )

    except (ValueError, TypeError):
        return jsonify({
            "error": "Dates must use YYYY-MM-DD format"
        }), 400

    if parsed_start and parsed_end and parsed_start > parsed_end:
        return jsonify({
            "error": "Start date cannot be after end date"
        }), 400

    query = Complaint.query

    if parsed_start:
        query = query.filter(
            Complaint.incident_date >= parsed_start
        )

    if parsed_end:
        query = query.filter(
            Complaint.incident_date <= parsed_end
        )

    complaints = query.all()

    results = []

    for complaint in complaints:
        results.append(serialize_complaint(complaint))

    return jsonify({
        "count": len(results),
        "complaints": results
    }), 200



@complaints_bp.route("/api/complaints/filter/amount", methods=["GET"])
def filter_complaints_by_amount():

    min_amount = request.args.get("min_amount")
    max_amount = request.args.get("max_amount")

    if min_amount is None and max_amount is None:
        return jsonify({
            "error": "At least one amount limit is required"
        }), 400

    try:
        min_value = Decimal(min_amount) if min_amount is not None else None
        max_value = Decimal(max_amount) if max_amount is not None else None

        if (
            (min_value is not None and not min_value.is_finite())
            or (max_value is not None and not max_value.is_finite())
        ):
            raise InvalidOperation

        if (
            (min_value is not None and min_value < 0)
            or (max_value is not None and max_value < 0)
        ):
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        return jsonify({
            "error": "Amount limits must be valid non-negative numbers"
        }), 400

    if (
        min_value is not None
        and max_value is not None
        and min_value > max_value
    ):
        return jsonify({
            "error": "Minimum amount cannot exceed maximum amount"
        }), 400

    query = Complaint.query

    if min_value is not None:
        query = query.filter(Complaint.amount_lost >= min_value)

    if max_value is not None:
        query = query.filter(Complaint.amount_lost <= max_value)

    complaints = query.all()

    results = []

    for complaint in complaints:
        results.append(serialize_complaint(complaint))

    return jsonify({
        "count": len(results),
        "complaints": results
    }), 200


@complaints_bp.route("/api/complaints/paginated", methods=["GET"])
def get_paginated_complaints():

    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 10))

    except (ValueError, TypeError):
        return jsonify({
            "error": "Page and per_page must be valid integers"
        }), 400

    if page < 1 or per_page < 1:
        return jsonify({
            "error": "Page and per_page must be greater than zero"
        }), 400

    if per_page > 100:
        return jsonify({
            "error": "per_page cannot exceed 100"
        }), 400

    query = Complaint.query.order_by(Complaint.id.asc())

    total_complaints = query.count()

    complaints = query.offset(
        (page - 1) * per_page
    ).limit(per_page).all()

    results = []

    for complaint in complaints:
        results.append(serialize_complaint(complaint))

    total_pages = (
        (total_complaints + per_page - 1) // per_page
    )

    return jsonify({
        "page": page,
        "per_page": per_page,
        "total_complaints": total_complaints,
        "total_pages": total_pages,
        "complaints": results
    }), 200
