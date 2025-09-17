from flask import Flask, render_template, request, url_for, redirect, session, flash
import os
import json
from datetime import datetime, timezone
from waitress import serve

app = Flask(__name__)
app.secret_key = 'supersecretkey'  # für Sessions

# ----------------------------
# Verzeichnisse
# ----------------------------
DATA = os.path.join(os.getcwd(), "data")
ADMIN_PASTES = os.path.join(DATA, "admin")
ANON_PASTES = os.path.join(DATA, "other")
USER_FILE = os.path.join(DATA, "users.txt")

with open(os.path.join(DATA, "template"), "r", encoding="utf-8") as temp_file:
    _DEFAULT_POST_TEMPLATE = temp_file.read()

# ----------------------------
# Globale Listen
# ----------------------------
admin_posts_list = []
anon_posts_list = []
loosers_list = []

# ----------------------------
# Hilfsfunktionen
# ----------------------------
def bytes2KB(value):
    return value / 1000

def utc_fmt(timestamp):
    """Erstellt ein timezone-aware UTC-Datetime und formatiert es."""
    dt_utc = datetime.fromtimestamp(timestamp, timezone.utc)
    return dt_utc.strftime('%d-%m-%Y'), dt_utc.strftime('%H:%M:%S')

def refreshLoosers():
    global loosers_list
    with open(os.path.join(DATA, "hol.json"), "r", encoding="utf-8") as file:
        data = json.load(file)
    loosers_list = [looser for looser in data.get("loosers", []) if isinstance(looser, dict)]

def refreshAdminPosts():
    global admin_posts_list
    admin_posts_list = []
    for fname in os.listdir(ADMIN_PASTES):
        path = os.path.join(ADMIN_PASTES, fname)
        stats = os.stat(path)
        date_str, time_str = utc_fmt(stats.st_mtime)
        admin_posts_list.append({
            "name": fname,
            "size": bytes2KB(stats.st_size),
            "creation_date": date_str,
            "creation_time": time_str,
            "creator": fname.split("_")[0]
        })

def refreshAnonPosts():
    global anon_posts_list
    anon_posts_list = []
    for fname in os.listdir(ANON_PASTES):
        path = os.path.join(ANON_PASTES, fname)
        stats = os.stat(path)
        date_str, time_str = utc_fmt(stats.st_mtime)
        anon_posts_list.append({
            "name": fname,
            "size": bytes2KB(stats.st_size),
            "creation_date": date_str,
            "creation_time": time_str
        })

# ----------------------------
# User-Funktionen
# ----------------------------
def load_users():
    users = {}
    if os.path.exists(USER_FILE):
        with open(USER_FILE, "r", encoding="utf-8") as f:
            for line in f:
                username, password, role = line.strip().split(",")
                users[username] = {"password": password, "role": role}
    return users

def save_user(username, password, role="user"):
    with open(USER_FILE, "a", encoding="utf-8") as f:
        f.write(f"{username},{password},{role}\n")

# ----------------------------
# Routen
# ----------------------------
@app.route("/")
def index():
    refreshAdminPosts()
    refreshAnonPosts()
    return render_template("index.html",
                           admin_posts_list=admin_posts_list,
                           anon_posts_list=anon_posts_list)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_users()
        if username in users:
            flash("Username already exists!")
        else:
            save_user(username, password)
            flash("Account created! You can login now.")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_users()
        if username in users and users[username]["password"] == password:
            session["username"] = username
            session["role"] = users[username]["role"]
            flash("Logged in successfully!")
            return redirect(url_for("index"))
        else:
            flash("Invalid username or password!")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/new")
def new_paste():
    return render_template("new.html", paste_template_text=_DEFAULT_POST_TEMPLATE)

@app.route("/new_paste", methods=["POST"])
def new_paste_form_post():
    pasteTitle = request.form.get("pasteTitle").replace("/", "%2F")
    pasteContent = request.form.get("pasteContent")

    if session.get("role") == "admin":
        filename = f"{session['username']}_{pasteTitle}"
        path = os.path.join(ADMIN_PASTES, filename)
    else:
        path = os.path.join(ANON_PASTES, pasteTitle)

    with open(path, "w", encoding="utf-8") as file:
        file.write(pasteContent)

    return redirect(url_for("index"))

@app.route("/post/<file>")
def post(file):
    filename = os.path.join(ANON_PASTES, file)
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()
    stats = os.stat(filename)
    date_str, time_str = utc_fmt(stats.st_mtime)
    size = bytes2KB(stats.st_size)
    return render_template("post.html", filename=file, file_content=content,
                           creation_date=date_str, creation_time=time_str, size=size)

@app.route("/admin/<file>")
def admin_post(file):
    filename = os.path.join(ADMIN_PASTES, file)
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()
    stats = os.stat(filename)
    date_str, time_str = utc_fmt(stats.st_mtime)
    size = bytes2KB(stats.st_size)
    creator = file.split("_")[0]
    return render_template("admin.html", filename=file, file_content=content,
                           creation_date=date_str, creation_time=time_str,
                           size=size, creator=creator)

@app.route("/tos")
def tos():
    with open(os.path.join(DATA, "tos"), "r", encoding="utf-8") as f:
        content = f.read()
    return render_template("tos.html", file_content=content)

@app.route("/hol")
def hall_of_loosers():
    refreshLoosers()
    return render_template("hol.html", loosers_list=loosers_list)

@app.route("/links")
@app.route("/pages")
def list_of_pages():
    return render_template("pages.html")

# ----------------------------
# Öffentlicher Start
# ----------------------------
if __name__ == "__main__":
    print("Server läuft öffentlich auf http://0.0.0.0:8080 ...")
serve(app, host="0.0.0.0", port=8080)

