from flask import Blueprint, render_template

favorite_bp = Blueprint("favorite", __name__)


@favorite_bp.route("/favorites")
def favorites():
    return render_template("favorites.html")