from flask import Blueprint, render_template

repository_bp = Blueprint("repository", __name__)


@repository_bp.route("/repositories")
def repositories():
    return render_template("repositories.html")