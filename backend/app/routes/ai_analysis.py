"""API endpoint for running Kavach-Net AI analysis."""

import logging

from flask import Blueprint, jsonify
from ai_engine.schemas.input_schema import InputValidationError
from ai_engine.core.graph_integrity import GraphIntegrityError
from app.services.ai_analysis_service import analyze_stored_complaints

logger = logging.getLogger(__name__)

ai_analysis_bp = Blueprint("ai_analysis", __name__)


@ai_analysis_bp.route("/api/ai/analyze", methods=["POST"])
def run_ai_analysis():
    """Analyze the complaints currently stored in the backend database."""
    try:
        result = analyze_stored_complaints()
        return jsonify({
            "message": "AI analysis completed",
            "note": (
                "AI findings are investigative leads and are not proof "
                "of fraud. Human review is required."
            ),
            "result": result,
        }), 200

    except (InputValidationError, GraphIntegrityError, ValueError) as exc:
        logger.warning("AI analysis rejected invalid input: %s", exc)
        return jsonify({
            "error": "AI analysis could not process the stored records",
            "details": str(exc),
        }), 422

    except Exception:
        logger.exception("Unexpected failure during AI analysis")
        return jsonify({
            "error": "AI analysis failed unexpectedly"
        }), 500
