from flask import Flask, redirect, url_for

from config import Config
from .extensions import db

def create_app(config_object=Config):
    app = Flask(__name__, template_folder="views/templates")
    app.config.from_object(config_object)

    db.init_app(app)

    from . import models

    from .controllers.auth import auth_bp
    from .controllers.profile import profile_bp
    from .controllers.tracking import tracking_bp
    from .controllers.goals import goals_bp
    from .controllers.dashboard import dashboard_bp
    from .controllers.routines import routines_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(tracking_bp)
    app.register_blueprint(goals_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(routines_bp)

    @app.route("/")
    def index():
        return redirect(url_for("dashboard.summary"))

    return app
