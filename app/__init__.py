import os
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from config import config_by_name
from .extensions import db, migrate

def create_app(config_name=None):
    app = Flask(__name__)

    env = config_name or os.getenv("APP_ENV") or os.getenv("FLASK_ENV", "development")
    app.config.from_object(config_by_name.get(env.lower(), config_by_name["development"]))

    print(f"[Startup] Env={env} | APP_LABEL={app.config['APP_LABEL']} | DB={app.config['SQLALCHEMY_DATABASE_URI']}")

    db.init_app(app)
    from . import models  # noqa: F401
    migrate.init_app(app, db)

    from .health import health_bp
    from .auth import auth_bp, users_bp
    from .routes import recipes_bp
    from .admin import admin_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(recipes_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return jsonify({
            "error": {
                "code": err.name.upper().replace(" ", "_"),
                "message": err.description,
            }
        }), err.code

    return app
