import logging
from flask import Flask, render_template
from config import Config
from routes.webhook import webhook_bp
from routes.events import events_bp
from models.event import Event

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register blueprints
    app.register_blueprint(webhook_bp)
    app.register_blueprint(events_bp)

    # Create MongoDB indexes once at startup
    with app.app_context():
        Event.ensure_indexes()

    # Main route to serve the UI
    @app.route('/')
    def index():
        """Serve the main UI page."""
        return render_template('index.html')

    # Health check endpoint
    @app.route('/health')
    def health_check():
        """Health check endpoint for monitoring."""
        return {'status': 'healthy'}, 200

    return app


if __name__ == '__main__':
    app = create_app()

    logger.info(f"Starting GitHub Webhook Event Tracker on port {Config.PORT}")
    logger.info("Available endpoints:")
    logger.info("  GET  /           - Main UI")
    logger.info("  POST /webhook    - GitHub webhook endpoint")
    logger.info("  GET  /events     - Events API endpoint")
    logger.info("  GET  /health     - Health check")

    app.run(
        host='0.0.0.0',
        port=Config.PORT,
        debug=False
    )
