import os

from flask import Flask, render_template
from flask_login import LoginManager
from models import db, User
from config import Config
from extensions import cache

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, '..', 'frontend')


def _init_cache(app):
    """Use Redis; if it's unreachable at startup, fall back to in-process cache."""
    cache.init_app(app)
    try:
        with app.app_context():
            cache.set('__ping__', 1)
    except Exception as exc:  # Redis down — keep the app usable in dev
        app.logger.warning('Redis cache unavailable (%s); using SimpleCache.', exc)
        app.config['CACHE_TYPE'] = 'SimpleCache'
        cache.init_app(app)


def create_app():
    app = Flask(
        __name__,
        template_folder=FRONTEND_DIR,                        # index.html entry point
        static_folder=os.path.join(FRONTEND_DIR, 'static'),  # Vue app files
        static_url_path='/static',
    )
    app.config.from_object(Config)

    db.init_app(app)
    _init_cache(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @login_manager.request_loader
    def load_user_from_token(request):
        auth = request.headers.get('Authorization', '')
        if auth.startswith('Bearer '):
            token = auth[7:].strip()
            if token:
                return User.query.filter_by(token=token).first()
        return None

    from routes.api import api_bp
    app.register_blueprint(api_bp, url_prefix='/api')

    # The ONLY server-rendered page: the entry point that boots the Vue SPA.
    # Vue Router (hash mode) handles every in-app route on the client.
    @app.route('/')
    def index():
        return render_template('index.html')

    return app


app = create_app()

if __name__ == '__main__':
    # Port 5001 (macOS reserves 5000). Override with PORT env var.
    app.run(debug=True, port=int(os.environ.get('PORT', 5001)))
