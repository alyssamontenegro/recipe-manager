from datetime import datetime, timedelta, timezone
import jwt
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash
from .decorators import jwt_required
from .extensions import db
from .models import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
users_bp = Blueprint("users", __name__, url_prefix="/api/users")

def serialize_profile(user):
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "bio": user.bio,
        "created_at": user.created_at.isoformat(),
    }

@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower() if isinstance(data.get("email"), str) else ""
    password = data.get("password") if isinstance(data.get("password"), str) else ""
    display_name = data.get("display_name")
    bio = data.get("bio")

    if not email or "@" not in email or len(email) > 255:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "A valid email address is required."}}), 400

    if len(password) < 8 or len(password) > 128:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Password must be between 8 and 128 characters."}}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": {"code": "DUPLICATE_EMAIL", "message": "An account with this email already exists."}}), 409

    user = User(
        email=email,
        password_hash=generate_password_hash(password),
        display_name=display_name.strip() if isinstance(display_name, str) and display_name.strip() else None,
        bio=bio.strip() if isinstance(bio, str) and bio.strip() else None,
    )
    db.session.add(user)
    db.session.commit()

    return jsonify({"user": serialize_profile(user)}), 201

@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower() if isinstance(data.get("email"), str) else ""
    password = data.get("password") if isinstance(data.get("password"), str) else ""

    if not email or not password:
        return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "Email and password are required."}}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": {"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."}}), 401

    lifetime_minutes = current_app.config["JWT_ACCESS_TOKEN_EXPIRES_MINUTES"]
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=lifetime_minutes)).timestamp()),
    }

    token = jwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")
    return jsonify({"access_token": token}), 200

@users_bp.get("/me")
@jwt_required
def get_my_profile():
    user = User.query.get(g.current_user_id)
    if not user:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "User not found."}}), 404
    return jsonify({"user": serialize_profile(user)}), 200

@users_bp.patch("/me")
@jwt_required
def update_my_profile():
    user = User.query.get(g.current_user_id)
    if not user:
        return jsonify({"error": {"code": "NOT_FOUND", "message": "User not found."}}), 404

    data = request.get_json(silent=True) or {}
    allowed_fields = {"display_name", "bio"}
    disallowed = set(data.keys()) - allowed_fields
    if disallowed:
        return jsonify({
            "error": {
                "code": "FORBIDDEN_FIELD",
                "message": f"Cannot update protected field(s): {', '.join(sorted(disallowed))}.",
            }
        }), 400

    if "display_name" in data:
        if data["display_name"] is not None and not isinstance(data["display_name"], str):
            return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "display_name must be a string."}}), 400
        user.display_name = data["display_name"].strip() if data["display_name"] else None

    if "bio" in data:
        if data["bio"] is not None and not isinstance(data["bio"], str):
            return jsonify({"error": {"code": "VALIDATION_ERROR", "message": "bio must be a string."}}), 400
        user.bio = data["bio"].strip() if data["bio"] else None

    db.session.commit()
    return jsonify({"user": serialize_profile(user)}), 200
