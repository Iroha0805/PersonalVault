from flask import Blueprint, render_template, session, redirect, url_for

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def dashboard():

    # ① 从当前 Session 中获取用户 ID
    user_id = session.get("user_id")

    # ② 如果没有用户 ID，说明当前没有登录
    if user_id is None:
        return redirect(url_for("auth.login"))

    # ③ 已经登录，正常显示首页
    return render_template("dashboard.html")