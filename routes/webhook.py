import logging
from datetime import datetime
from flask import Blueprint, request, jsonify
from config import Config
from utils.signature import SignatureVerifier
from utils.parser import GitHubPayloadParser
from models.event import Event

logger = logging.getLogger(__name__)

webhook_bp = Blueprint('webhook', __name__)


@webhook_bp.route('/webhook', methods=['POST'])
def handle_webhook():
    """
    Handle incoming GitHub webhook events.

    Status codes:
        200 — Event processed or silently ignored
        400 — Malformed payload
        403 — Signature verification failed
        500 — Internal / database error
    """
    event_type = request.headers.get('X-GitHub-Event', 'unknown')
    timestamp = datetime.utcnow().isoformat()

    try:
        # ── Signature verification ──────────────────────────────
        request_data = request.data

        if not SignatureVerifier.verify_request(request_data, Config.GITHUB_WEBHOOK_SECRET):
            logger.warning(
                f"Invalid webhook signature | event_type={event_type} | time={timestamp}"
            )
            return jsonify({'error': 'Invalid signature'}), 403

        # ── Header validation ───────────────────────────────────
        if event_type == 'unknown':
            logger.warning(f"Missing X-GitHub-Event header | time={timestamp}")
            return jsonify({'error': 'Missing event type'}), 400

        # ── Payload parsing ─────────────────────────────────────
        try:
            payload = request.get_json()
            if not payload:
                logger.warning(
                    f"Empty or invalid JSON payload | event_type={event_type} | time={timestamp}"
                )
                return jsonify({'error': 'Invalid payload'}), 400
        except Exception as e:
            logger.error(
                f"Error parsing JSON payload | event_type={event_type} | time={timestamp} | error={e}"
            )
            return jsonify({'error': 'Invalid JSON'}), 400

        # ── Event classification & extraction ───────────────────
        parsed_event = GitHubPayloadParser.parse_payload(event_type, payload)

        if parsed_event is None:
            logger.info(f"Ignoring event type: {event_type}")
            return jsonify({'message': 'Event ignored'}), 200

        # ── Persist to MongoDB ──────────────────────────────────
        event = Event(
            request_id=parsed_event['request_id'],
            author=parsed_event['author'],
            action=parsed_event['action'],
            from_branch=parsed_event['from_branch'],
            to_branch=parsed_event['to_branch'],
            timestamp=parsed_event['timestamp']
        )

        if event.save():
            logger.info(
                f"Saved {parsed_event['action']} event | "
                f"author={parsed_event['author']} | "
                f"request_id={parsed_event['request_id']}"
            )
            return jsonify({'message': 'Event processed successfully'}), 200
        else:
            logger.error(
                f"Failed to save event to database | "
                f"event_type={event_type} | time={timestamp}"
            )
            return jsonify({'error': 'Database error'}), 500

    except Exception as e:
        logger.error(
            f"Unexpected error in webhook handler | "
            f"event_type={event_type} | time={timestamp} | error={e}"
        )
        return jsonify({'error': 'Internal server error'}), 500
