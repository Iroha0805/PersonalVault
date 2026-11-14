from flask import Blueprint, render_template

resource_bp = Blueprint("resource", __name__)


@resource_bp.route("/resources")
def resources():
    return render_template("resources.html")