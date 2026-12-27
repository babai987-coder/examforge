"""ExamForge route blueprints."""

from routes.admin import bp as admin_bp
from routes.analytics import bp as analytics_bp
from routes.arena import bp as arena_bp
from routes.assets import bp as assets_bp
from routes.attempts import bp as attempts_bp
from routes.auth import bp as auth_bp
from routes.backup import bp as backup_bp
from routes.errors import bp as errors_bp
from routes.exams import bp as exams_bp
from routes.imports import bp as imports_bp
from routes.review import bp as review_bp
from routes.settings import bp as settings_bp
from routes.targets import bp as targets_bp

ALL_BLUEPRINTS = [
    auth_bp,
    admin_bp,
    arena_bp,
    assets_bp,
    imports_bp,
    exams_bp,
    attempts_bp,
    analytics_bp,
    errors_bp,
    review_bp,
    targets_bp,
    settings_bp,
    backup_bp,
]
