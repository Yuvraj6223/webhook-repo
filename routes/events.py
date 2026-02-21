import logging
from flask import Blueprint, jsonify, request
from models.event import Event

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

events_bp = Blueprint('events', __name__)

@events_bp.route('/events', methods=['GET'])
def get_events():
    """
    Retrieve all events sorted by timestamp descending.
    
    Query Parameters:
        limit (int): Optional limit on number of events to return
        
    Returns:
        JSON array of events
    """
    try:
        # Get limit from query parameter, default to None (no limit)
        limit = None
        limit_param = request.args.get('limit', type=int)
        if limit_param and limit_param > 0:
            limit = min(limit_param, 100)  # Cap at 100 to prevent abuse
        
        # Retrieve events from database
        events = Event.get_all_events(limit=limit)
        
        logger.info(f"Retrieved {len(events)} events")
        return jsonify(events), 200
        
    except Exception as e:
        logger.error(f"Error retrieving events: {e}")
        return jsonify({'error': 'Internal server error'}), 500
