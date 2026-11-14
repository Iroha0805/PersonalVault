from flask import Blueprint, render_template

article_bp = Blueprint("article", __name__)


@article_bp.route("/articles")
def articles():
    return render_template("articles.html")