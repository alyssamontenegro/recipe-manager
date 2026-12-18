from functools import wraps
import jwt
from flask import current_app, g, jsonify, request
from .models import User

def jwt_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        parts = auth_header.split()

        if len(parts) != 2 or parts[0].lower() != "bearer":
            return jsonify({"error": {"code": "UNAUTHORIZED", "message": "Missing or malformed Authorization header."}}), 401

        token = parts[1]
        try:
            payload = jwt.decode(
                token,
                current_app.config["JWT_SECRET_KEY"],
                algorithms=["HS256"],
            )
            g.current_user_id = int(payload["sub"])
            g.current_user_role = payload.get("role", "user")
        except jwt.ExpiredSignatureError:
            return jsonify({"error": {"code": "UNAUTHORIZED", "message": "Token has expired."}}), 401
        except (jwt.InvalidTokenError, KeyError, ValueError):
            return jsonify({"error": {"code": "UNAUTHORIZED", "message": "Invalid token."}}), 401

        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    @jwt_required
    def wrapper(*args, **kwargs):
        user = User.query.get(g.current_user_id)
        if not user or user.role != "admin":
            return jsonify({"error": {"code": "FORBIDDEN", "message": "Admin privileges required."}}), 403
        return fn(*args, **kwargs)
    return wrapper
