import math
from flask import Blueprint, g, jsonify, request
from .decorators import jwt_required
from .extensions import db
from .models import Recipe

recipes_bp = Blueprint("recipes", __name__, url_prefix="/api/recipes")

MAX_PER_PAGE = 50
DEFAULT_PAGE = 1
DEFAULT_PER_PAGE = 10

def serialize_recipe(recipe):
    return {
        "id": recipe.id,
        "title": recipe.title,
        "ingredients": recipe.ingredients,
        "instructions": recipe.instructions,
        "prep_time_minutes": recipe.prep_time_minutes,
        "user_id": recipe.user_id,
        "created_at": recipe.created_at.isoformat(),
        "updated_at": recipe.updated_at.isoformat(),
    }

def error_json(status_code, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status_code

@recipes_bp.post("")
@jwt_required
def create_recipe():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip() if isinstance(data.get("title"), str) else ""
    ingredients = (data.get("ingredients") or "").strip() if isinstance(data.get("ingredients"), str) else ""
    instructions = (data.get("instructions") or "").strip() if isinstance(data.get("instructions"), str) else ""
    prep_time_minutes = data.get("prep_time_minutes")

    if not title or not ingredients or not instructions:
        return error_json(400, "VALIDATION_ERROR", "title, ingredients, and instructions are required.")

    if prep_time_minutes is not None and (not isinstance(prep_time_minutes, int) or isinstance(prep_time_minutes, bool) or prep_time_minutes < 0):
        return error_json(400, "VALIDATION_ERROR", "prep_time_minutes must be a non-negative integer.")

    recipe = Recipe(
        title=title,
        ingredients=ingredients,
        instructions=instructions,
        prep_time_minutes=prep_time_minutes,
        user_id=g.current_user_id,
    )
    db.session.add(recipe)
    db.session.commit()
    return jsonify({"recipe": serialize_recipe(recipe)}), 201

@recipes_bp.get("")
@jwt_required
def list_recipes():
    try:
        page = int(request.args.get("page", DEFAULT_PAGE))
        per_page = int(request.args.get("per_page", DEFAULT_PER_PAGE))
    except (TypeError, ValueError):
        return error_json(400, "VALIDATION_ERROR", "page and per_page must be integers.")

    if page < 1:
        return error_json(400, "VALIDATION_ERROR", "page must be greater than or equal to 1.")
    if per_page < 1 or per_page > MAX_PER_PAGE:
        return error_json(400, "VALIDATION_ERROR", f"per_page must be between 1 and {MAX_PER_PAGE}.")

    query = Recipe.query.filter_by(user_id=g.current_user_id).order_by(Recipe.id.asc())
    total = query.count()
    pages = math.ceil(total / per_page) if total > 0 else 0
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return jsonify({
        "items": [serialize_recipe(r) for r in items],
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
    }), 200

@recipes_bp.get("/<int:recipe_id>")
@jwt_required
def get_recipe(recipe_id):
    recipe = Recipe.query.get(recipe_id)
    if not recipe:
        return error_json(404, "NOT_FOUND", "Recipe not found.")
    if recipe.user_id != g.current_user_id:
        return error_json(403, "FORBIDDEN", "You do not have permission to access this recipe.")
    return jsonify({"recipe": serialize_recipe(recipe)}), 200

@recipes_bp.patch("/<int:recipe_id>")
@jwt_required
def update_recipe(recipe_id):
    recipe = Recipe.query.get(recipe_id)
    if not recipe:
        return error_json(404, "NOT_FOUND", "Recipe not found.")
    if recipe.user_id != g.current_user_id:
        return error_json(403, "FORBIDDEN", "You do not have permission to modify this recipe.")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return error_json(400, "VALIDATION_ERROR", "Request body must be a non-empty JSON object.")

    allowed = {"title", "ingredients", "instructions", "prep_time_minutes"}
    unknown = set(data.keys()) - allowed
    if unknown:
        return error_json(400, "VALIDATION_ERROR", f"Unknown or protected field(s): {', '.join(sorted(unknown))}.")

    for field in ("title", "ingredients", "instructions"):
        if field in data:
            if not isinstance(data[field], str) or not data[field].strip():
                return error_json(400, "VALIDATION_ERROR", f"{field} must be a non-empty string.")
            setattr(recipe, field, data[field].strip())

    if "prep_time_minutes" in data:
        val = data["prep_time_minutes"]
        if val is not None and (not isinstance(val, int) or isinstance(val, bool) or val < 0):
            return error_json(400, "VALIDATION_ERROR", "prep_time_minutes must be a non-negative integer.")
        recipe.prep_time_minutes = val

    db.session.commit()
    return jsonify({"recipe": serialize_recipe(recipe)}), 200

@recipes_bp.delete("/<int:recipe_id>")
@jwt_required
def delete_recipe(recipe_id):
    recipe = Recipe.query.get(recipe_id)
    if not recipe:
        return error_json(404, "NOT_FOUND", "Recipe not found.")
    if recipe.user_id != g.current_user_id:
        return error_json(403, "FORBIDDEN", "You do not have permission to delete this recipe.")

    db.session.delete(recipe)
    db.session.commit()
    return "", 204
