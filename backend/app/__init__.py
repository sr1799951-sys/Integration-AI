
"""Flask application factory for the Kavach-Net backend."""

import os
from pathlib import Path
from collections import defaultdict

from flask import Flask, send_from_directory
from flask_cors import CORS

from .extensions import db
from . import models  # noqa: F401
from .routes.complaints import complaints_bp
from .routes.ai_analysis import ai_analysis_bp
from .routes.transactions import transactions_bp


def create_app(test_config=None):
    project_root = Path(__file__).resolve().parents[2]
    frontend_dir = project_root / "frontend"

    app = Flask(
        __name__,
        static_folder=str(frontend_dir),
        static_url_path="",
    )

    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI="sqlite:///kavach.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )

    if test_config:
        app.config.update(test_config)

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": [
                    "http://127.0.0.1:5500",
                    "http://localhost:5500",
                    "http://127.0.0.1:5000",
                    "http://localhost:5000",
                ]
            }
        },
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    db.init_app(app)

    app.register_blueprint(complaints_bp)
    app.register_blueprint(transactions_bp)
    app.register_blueprint(ai_analysis_bp)

    @app.route("/api/stats", methods=["GET"])
    def get_dashboard_stats():
        complaints = models.Complaint.query.all()
        identifiers = models.ExtractedIdentifier.query.all()

        total_complaints = len(complaints)

        status_counts = {
            "Pending": 0,
            "Under Review": 0,
            "Resolved": 0,
        }

        complaint_map = {}
        total_amount_lost = 0.0

        for complaint in complaints:
            status = complaint.status or "Pending"
            status_counts[status] = status_counts.get(status, 0) + 1

            amount = float(complaint.amount_lost or 0)
            total_amount_lost += amount

            complaint_map[complaint.id] = complaint

        identifier_counts = {
            "PHONE": 0,
            "UPI": 0,
            "BANK": 0,
            "total": len(identifiers),
        }

        identifier_groups = defaultdict(list)

        for identifier in identifiers:
            identifier_type = (identifier.identifier_type or "").upper()

            if identifier_type in ("BANK", "BANK_ACCOUNT"):
                identifier_type = "BANK"

            if identifier_type in identifier_counts:
                identifier_counts[identifier_type] += 1

            group_key = (
                identifier_type,
                identifier.identifier_hash,
            )

            identifier_groups[group_key].append(identifier)

        linked_identifiers = []
        identifier_intelligence = []

        for (identifier_type, identifier_hash), group in identifier_groups.items():
            complaint_ids = {
                item.complaint_id
                for item in group
            }

            valid_complaint_ids = {
                complaint_id
                for complaint_id in complaint_ids
                if complaint_id in complaint_map
            }

            complaint_refs = sorted(
                complaint_map[complaint_id].complaint_ref
                for complaint_id in valid_complaint_ids
            )

            total_amount_linked = sum(
                float(complaint_map[complaint_id].amount_lost or 0)
                for complaint_id in valid_complaint_ids
            )

            item = {
                "identifier_type": identifier_type,
                "masked_value": group[0].masked_value,
                "complaint_count": len(valid_complaint_ids),
                "complaint_refs": complaint_refs,
                "total_amount_linked": round(total_amount_linked, 2),
            }

            identifier_intelligence.append(item)

            if len(valid_complaint_ids) >= 2:
                linked_identifiers.append(item)

        linked_identifiers.sort(
            key=lambda item: (
                item["complaint_count"],
                item["total_amount_linked"],
            ),
            reverse=True,
        )

        identifier_intelligence.sort(
            key=lambda item: (
                item["complaint_count"],
                item["identifier_type"],
            ),
            reverse=True,
        )

        return {
            "total_complaints": total_complaints,
            "status_counts": status_counts,
            "total_amount_lost": round(total_amount_lost, 2),
            "identifier_counts": identifier_counts,
            "linked_identifiers": linked_identifiers,
            "identifier_intelligence": identifier_intelligence,
        }

    @app.route("/")
    def home():
        return send_from_directory(frontend_dir, "index.html")

    with app.app_context():
        db.create_all()

    @app.route("/api/health", methods=["GET"])
    def health():
        return {
            "status": "Running",
            "message": "Kavach-Net API is healthy"
        }, 200
    return app
