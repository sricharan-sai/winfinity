import os
import click
from pathlib import Path

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user

from config import Config
from models import Course, Notification, User, db
from routes import admin_bp, auth_bp, main_bp, trainee_bp, trainer_bp
from security import get_csrf_token, validate_csrf, validate_email, validate_password
from seed import seed_database


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure required upload directories exist
    Path(app.config["MATERIALS_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["AVATARS_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to continue."
    login_manager.login_message_category = "info"

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    # Register blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(trainee_bp)
    app.register_blueprint(trainer_bp)
    app.register_blueprint(admin_bp)

    # CSRF protection for all state-changing requests
    @app.before_request
    def enforce_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not validate_csrf():
                msg = "Security token missing or expired. Please refresh and try again."
                if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify({"ok": False, "error": msg}), 400
                flash(msg, "error")
                return redirect(request.referrer or url_for("main.index"))

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Global template context
    @app.context_processor
    def inject_globals():
        unread = 0
        pending_approvals = 0
        pending_courses = 0
        if current_user.is_authenticated:
            unread = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
            if current_user.role == "admin":
                pending_approvals = User.query.filter(
                    User.role.in_(["trainee", "trainer"]),
                    User.approval_status == "pending",
                ).count()
                pending_courses = Course.query.filter_by(approval_status="pending").count()
        return {
            "csrf_token": get_csrf_token,
            "unread_notifications": unread,
            "nav_pending_approvals": pending_approvals,
            "nav_pending_courses": pending_courses,
            "db_backend_label": app.config.get("DB_BACKEND_LABEL", "SQLite"),
        }

    # Error handlers
    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("error.html", code=403, title="Access Forbidden", message="You do not have permission to view this resource."), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, title="Page Not Found", message="The requested page could not be located."), 404

    @app.errorhandler(413)
    def file_too_large(_err):
        flash("Uploaded file exceeds the maximum allowed size limit (50 MB).", "error")
        return redirect(request.referrer or url_for("main.index"))

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("error.html", code=500, title="Internal Server Error", message="An unexpected error occurred. Please try again."), 500

    # Protected CLI commands
    @app.cli.command("init-db")
    def init_db_command():
        """Create tables and seed initial realistic organizational data."""
        seed_database(app)
        click.echo(f"Database initialized successfully using {app.config['DB_BACKEND_LABEL']}.")

    @app.cli.command("create-admin")
    @click.option("--name", prompt="Full name", help="Administrator full name")
    @click.option("--email", prompt="Email address", help="Administrator email address")
    @click.option("--username", prompt="Admin username / ID", help="Unique admin employee ID")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin_command(name: str, email: str, username: str, password: str):
        """Securely create an Administrator account via CLI."""
        email = email.strip().lower()
        username = username.strip().upper()
        if not validate_email(email):
            raise click.ClickException("Invalid email address.")
        ok, msg = validate_password(password)
        if not ok:
            raise click.ClickException(msg)
        if User.query.filter((User.email == email) | (User.employee_id == username)).first():
            raise click.ClickException("An account with that email or username already exists.")
        admin = User(
            full_name=name.strip(),
            email=email,
            role="admin",
            employee_id=username,
            department="Administration",
            qualification="System Administrator",
            approval_status="approved",
            is_active=True,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.echo(f"Admin account '{username}' ({email}) created successfully.")

    # Auto-initialize and seed database on startup so the app is immediately runnable
    seed_database(app)
    return app


app = create_app()

if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    app.run(host=host, port=port, debug=app.config["DEBUG"])
