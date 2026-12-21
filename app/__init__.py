import html
import logging
import click
import markdown as md
from flask import Flask, render_template
from markupsafe import Markup
from .config import Config
from .extensions import db, login_manager, csrf


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"
    csrf.init_app(app)

    from .models import User, seed_crops
    from .migrate import ensure_columns

    @login_manager.user_loader
    def load_user(uid):
        return db.session.get(User, int(uid))

    from .auth.routes import bp as auth_bp
    from .farmer.routes import bp as farmer_bp
    from .dashboard.routes import bp as dash_bp
    from .detection.routes import bp as det_bp
    for b in (auth_bp, farmer_bp, dash_bp, det_bp):
        app.register_blueprint(b)

    @app.template_filter("md")
    def render_md(text):  # escape raw HTML first, then render markdown
        return Markup(md.markdown(html.escape(text or ""), extensions=["extra", "sane_lists"]))

    @app.template_filter("pct")
    def pct(v):
        return f"{v * 100:.1f}%"

    for code, msg in ((403, "Access denied."), (404, "Page not found."),
                      (413, "Upload too large."), (500, "Something went wrong on our side.")):
        app.register_error_handler(code, lambda e, code=code, msg=msg: (render_template("error.html", code=code, msg=msg), code))

    if app.config.get("AUTO_CREATE_DB"):
        with app.app_context():
            try:
                db.create_all()
                ensure_columns()
                seed_crops()
            except Exception as e:
                raise RuntimeError(f"Cannot connect to / initialise the database: {e}\n"
                                   "Check the MYSQL_* values in .env and that MySQL is running.") from e

    @app.cli.command("init-db")
    def init_db():
        db.create_all(); seed_crops(); click.echo("Database ready.")

    @app.cli.command("make-admin")
    @click.argument("email")
    def make_admin(email):
        u = User.query.filter_by(email=email.lower()).first()
        if not u:
            raise click.ClickException("No such user.")
        u.is_admin = True; db.session.commit(); click.echo("Done.")

    @app.cli.command("seed-demo")
    def seed_demo():
        from .models import FarmerProfile
        if User.query.filter_by(username="demo_farmer").first():
            click.echo("Demo farmer exists."); return
        u = User(username="demo_farmer", email="demo@example.com")
        u.set_password("DemoPass123")
        u.profile = FarmerProfile(full_name="Demo Farmer", state="Maharashtra", district="Yavatmal",
                                  taluka="Kelapur", village="Demo Village", farm_location="Demo farm",
                                  preferred_language="English")
        db.session.add(u); db.session.commit()
        click.echo("Created demo_farmer / DemoPass123 (change or delete before real use).")

    from .weather.routes import init_weather
    init_weather(app)
    logging.basicConfig(level=logging.INFO)
    return app
