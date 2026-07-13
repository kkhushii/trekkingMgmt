import os
from flask import Flask, request, jsonify, render_template
from flask_login import LoginManager
from models import db, User
from config import Config, BASE_DIR


# Decorative cover photos for trek cards (Unsplash CDN).
# Purely presentational: mapped deterministically by trek id, no DB column needed.
TREK_COVERS = [
    'photo-1506905925346-21bda4d32df4',  # snow peak
    'photo-1454496522488-7a8e488e8606',  # misty range
    'photo-1519681393784-d120267933ba',  # starry summit
    'photo-1464822759023-fed622ff2c3b',  # alpine ridge
    'photo-1508672019048-805c876b67e2',  # trekker on trail
    'photo-1551632811-561732d1e306',     # group hike
    'photo-1477346611705-65d1883cee1e',  # sunrise peaks
    'photo-1483728642387-6c3bdd6c93e5',  # dark massif
    'photo-1470071459604-3b5ec3a7fe05',  # foggy hills
    'photo-1501554728187-ce583db33af7',  # alpine lake
    'photo-1447752875215-b2761acb3c5d',  # forest light
    'photo-1441974231531-c6227db76b6e',  # pine forest
]


def trek_cover(trek, w=900):
    photo = TREK_COVERS[trek.id % len(TREK_COVERS)]
    return f'https://images.unsplash.com/{photo}?q=75&w={w}&auto=format&fit=crop'


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.jinja_env.globals['trek_cover'] = trek_cover

    # Ensure the SQLite instance folder exists (fresh clones don't ship it)
    os.makedirs(os.path.join(BASE_DIR, 'instance'), exist_ok=True)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.staff import staff_bp
    from routes.user import user_bp
    from routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(staff_bp, url_prefix='/staff')
    app.register_blueprint(user_bp, url_prefix='/user')
    app.register_blueprint(api_bp, url_prefix='/api')

    # Friendly error pages (JSON for /api/* paths)
    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith('/api'):
            return jsonify({'error': 'Not found'}), 404
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        if request.path.startswith('/api'):
            return jsonify({'error': 'Internal server error'}), 500
        return render_template('errors/500.html'), 500

    return app


if __name__ == '__main__':
    app = create_app()
    # Port 5001 (macOS uses 5000 for AirPlay Receiver). Override with PORT env var.
    import os
    app.run(debug=True, port=int(os.environ.get('PORT', 5001)))
