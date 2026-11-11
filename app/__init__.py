from flask import Flask,render_template

def create_app():
    app = Flask(__name__)

    @app.route("/")
    def dashboard():
        return render_template("dashboard.html")

    @app.route("/login")
    def login():
        return render_template("login.html")

    @app.route("/register")
    def register():
        return render_template("register.html")

    @app.route("/resources")
    def resources():
        return render_template("resources.html")
    
    @app.route("/articles")
    def articles():
        return render_template("articles.html")

    @app.route("/files")
    def files():
        return render_template("files.html")

    @app.route("/repositories")
    def repositories():
        return render_template("repositories.html")

    @app.route("/favorites")
    def favorites():
        return render_template("favorites.html")

    @app.route("/recycle-bin")
    def recycle_bin():
        return render_template("recycle_bin.html")

    @app.route("/settings")
    def settings():
        return render_template("settings.html")

    return app