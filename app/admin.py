from flask import Blueprint, jsonify
from .decorators import admin_required
from .models import Recipe
from .routes import serialize_recipe

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

@admin_bp.get("/recipes")
@admin_required
def admin_list_all_recipes():
    recipes = Recipe.query.order_by(Recipe.id.asc()).all()
    return jsonify({
        "recipes": [serialize_recipe(r) for r in recipes],
        "message": "Admin moderation view",
    }), 200
