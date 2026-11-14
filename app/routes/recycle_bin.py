from flask import Blueprint, render_template

recycle_bin_bp = Blueprint("recycle_bin", __name__)


@recycle_bin_bp.route("/recycle-bin")
def recycle_bin():
    return render_template("recycle_bin.html")