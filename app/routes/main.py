
from flask import Blueprint, render_template


main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():
    """显示工作台首页"""

    return render_template("dashboard.html")
