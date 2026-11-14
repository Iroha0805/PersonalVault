from flask import Blueprint, render_template

file_bp = Blueprint("file", __name__)


@file_bp.route("/files")
def files():
    return render_template("files.html")