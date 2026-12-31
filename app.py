import os
import traceback

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from google import genai
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# 1. APP & DATABASE CONFIGURATION
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "my-portfolio-secret-key-12345")

# Local irratti SQLite, Render/Neon irratti DATABASE_URL (PostgreSQL) fayyadama
database_url = os.environ.get("DATABASE_URL")

if database_url:
    # SQLAlchemy haaraa waliin akka wal simuuf postgres:// gara postgresql:// jijjiiri
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    # Local irratti yoo DATABASE_URL hin jiraanne SQLite fayyadami
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Connection pool-n Neon irratti akka hin cinne (recommended)
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}

db = SQLAlchemy(app)

# ---------------------------------------------------------------------------
# 2. AI ASSISTANT CONFIGURATION
# ---------------------------------------------------------------------------

PORTFOLIO_CONTEXT = """
You are the official AI Assistant on the portfolio website of Ayana Chenalo (legal name: Ayana Chenalew Wakjira).
Answer questions accurately, deeply, and professionally in the SAME language the user asks in:
Afaan Oromoo, Amharic (አማርኛ), or English.

### IDENTITY & MISSION
- Undergraduate Computer Science & Engineering student at Bule Hora University, Bule Hora, Ethiopia.
- Not just a Full-Stack Developer — a versatile Software Engineer & Problem Solver who builds end-to-end systems from scratch.
- Most of Ayana's projects are original ideas aimed at solving real-world problems for Ethiopian communities and businesses (local languages, payments, hospitality, education, commerce, gaming, and automation).
- Experienced educator who teaches introductory web development (HTML, CSS, JavaScript) to beginners.
- Actively open to software engineering internships (on-site, hybrid, remote) and freelance/contract projects.

### PROGRAMMING LANGUAGES & TECH STACK
- Backend & Web: Python (Flask, Django, django-allauth), PHP (Laravel), Node.js, C#, HTML5, CSS3, Tailwind CSS, JavaScript, RESTful APIs.
- Mobile & Desktop: Dart, Flutter, Native Android (Java/Kotlin), Capacitor, legacy Java ME, Python desktop apps (tkinter, PyInstaller, mss, Tesseract OCR).
- Databases: PostgreSQL, MySQL, SQLite, Firebase.
- Tools & Platforms: Git, GitHub, VS Code, Android Studio, XAMPP, pgAdmin, Postman.

### CYBERSECURITY & DEFENSIVE ENGINEERING
- Hands-on defensive security labs in Python: SQL injection prevention, brute-force log monitoring, rate limiting, PBKDF2 password hashing, HTTP security headers, HMAC verification, path traversal, IDOR, SSRF, file upload validation, and configuration auditing.

### NETWORKING, SERVERS & DEVOPS
- Deployment & Hosting: Render, Neon PostgreSQL, GitHub Pages, InfinityFree, Cloudflare & Cloudflare Tunnel (cloudflared), Namecheap, Name.com, Yegara Host, DigitalOcean, UptimeRobot.
- Custom domain & DNS configuration (A records, CNAME, SSL/HTTPS certificates, reverse proxies).
- Telecommunications & USSD gateway testing (Africa's Talking APIs, Android USSD/SMS automation).

### AI, OCR & AUTOMATION
- Integrates Gemini API (`google-genai`) into web and desktop utilities.
- Researches local LLMs via Ollama (dolphin-llama3, qwen2.5-coder) and local image generation/inpainting (ComfyUI).
- Builds OCR & screen-reading tools using Google ML Kit OCR and Tesseract-OCR.

### HARDWARE & EMBEDDED SYSTEMS
- Tinkers with Arduino and HC-05 Bluetooth modules (e.g., building a wireless Bluetooth mouse).

### KEY PROJECTS (NOTABLE WORKS)
1. Boraati Guest House (Django, django-allauth, Render) — Digital booking platform submitted to KAMA Ethiopia Track 2 (National Innovation).
2. e-Carraa (Digital Lottery Platform, Django) — Hourly, daily, and weekly draw rounds, automated countdown phases, ticket purchasing, and staff transaction approval dashboard.
3. Saddeeqa (Mobile Game) — Digital mobile adaptation of the traditional Ethiopian/Oromo board game Saddeeqa.
4. scReaderTranslator (Flutter, Dart, Google ML Kit OCR, SQLite) — Cross-platform screen reader & offline dictionary translating English study notes into Afaan Oromoo and Amharic for Ethiopian students.
5. QR Menu & Ordering Platform (Django) — Digital restaurant menu with categories, subcategories, availability toggles, cart, and payment receipt verification.
6. Smart Home Finder (PHP, MySQL) — House rental listing web application.
7. E-Commerce Projects & Buna Keenya App — Online commerce platforms (including Python/PostgreSQL e-commerce with CustomUser, categories, and product management).
8. E-Learning Platform — Educational platform project built to support accessible learning.
9. GlassAIAssistant (Python, tkinter, PIL, google-genai, PyInstaller) — Windows desktop AI utility with global hotkeys (WH_KEYBOARD_LL) and screen-region capture.
10. Android USSD Gateway & Screen-Capture Automation (Java/Kotlin) — Uses Accessibility Services, SMS broadcast receivers, and MediaProjection.
11. Developer Portfolio Platform (Flask, SQLite/PostgreSQL, Tailwind CSS, Gemini AI) — Full CRUD admin dashboard with multilingual AI assistant.
12. Note on Mobile Apps: Many past mobile apps are developed and stored locally on Ayana's computer (tested on physical devices / Firebase remote streaming) rather than published on the Play Store yet.

### RESPONSE RULES
- Match the visitor's language strictly (Afaan Oromoo, Amharic, or English).
- Highlight Ayana's engineering depth: explain HOW he solves problems across backend, frontend, mobile, cybersecurity, servers, networking, and AI — don't just list titles.
- If a question asks for details not confirmed above (like private source code, pricing, or exact phone number), politely say so and invite the visitor to reach out via the Contact section on the portfolio.
"""

# ---------------------------------------------------------------------------
# 3. DATABASE MODELS
# ---------------------------------------------------------------------------


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(250), nullable=False)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    tech_stack = db.Column(db.String(150), nullable=False)
    github_link = db.Column(db.String(200))
    live_demo = db.Column(db.String(200))


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)


# ---------------------------------------------------------------------------
# 4. FLASK-LOGIN CONFIGURATION
# ---------------------------------------------------------------------------

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------------------------------------------------------------------
# 5. INITIALIZE DATABASE & DEFAULT ADMIN USER
# ---------------------------------------------------------------------------

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="ayana").first():
        hashed_password = generate_password_hash("password123", method="scrypt")
        admin_user = User(username="ayana", password_hash=hashed_password)
        db.session.add(admin_user)
        db.session.commit()

# ---------------------------------------------------------------------------
# 6. APPLICATION ROUTES
# ---------------------------------------------------------------------------


@app.route("/")
def home():
    projects = Project.query.all()
    return render_template("index.html", projects=projects)





def build_projects_context():
    """Database Project table keessaa pirojeektota jiran hundaa dubbisee AI-f dhiyeessa."""
    projects = Project.query.all()
    if not projects:
        return "No additional live projects in the database yet."

    lines = []
    for p in projects:
        line = f"- {p.title} (Tech: {p.tech_stack}): {p.description}"
        if p.github_link:
            line += f" | GitHub: {p.github_link}"
        if p.live_demo:
            line += f" | Live: {p.live_demo}"
        lines.append(line)
    return "\n".join(lines)


@app.route("/ask-ai", methods=["POST"])
def ask_ai():
    try:
        data = request.get_json(silent=True) or {}
        question = (data.get("question") or "").strip()
        lang = (data.get("lang") or "auto").strip()

        if not question:
            return jsonify({"error": "Please enter a question."}), 400

        api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
        if not api_key:
            return jsonify({"error": "GEMINI_API_KEY is not configured."}), 500

        lang_hint = {
            "om": "Respond strictly in Afaan Oromoo.",
            "am": "Respond strictly in Amharic (አማርኛ).",
            "en": "Respond strictly in English.",
        }.get(lang, "Match the user's language (Afaan Oromoo, Amharic, or English).")

        live_projects_text = build_projects_context()

        prompt = (
            f"{PORTFOLIO_CONTEXT}\n\n"
            f"### LIVE DATABASE PROJECTS (ADDED VIA ADMIN DASHBOARD)\n"
            f"{live_projects_text}\n\n"
            f"{lang_hint}\n\n"
            f"Visitor question: {question}"
        )

        ai_client = genai.Client(api_key=api_key)
        response = ai_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            return jsonify({"error": "AI deebii duwwaa kenne."}), 502

        return jsonify({"answer": answer})
    except Exception as exc:
        traceback.print_exc()
        return jsonify({"error": f"{type(exc).__name__}: {exc}"}), 500



@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Username ykn Password dogoggora!", "danger")
        return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/dashboard")
def dashboard():
    if not current_user.is_authenticated:
        flash("Gara Dashboard seenuuf dura maaloo login godhaa.", "info")
        return redirect(url_for("login"))

    projects = Project.query.all()
    messages = Message.query.all()
    return render_template("dashboard.html", projects=projects, messages=messages)


@app.route("/add_project", methods=["POST"])
@login_required
def add_project():
    new_project = Project(
        title=request.form.get("title"),
        description=request.form.get("description"),
        tech_stack=request.form.get("tech_stack"),
        github_link=request.form.get("github_link"),
        live_demo=request.form.get("live_demo"),
    )
    db.session.add(new_project)
    db.session.commit()
    flash("Pirojeektiin haaraan milkaa'inaan dabalameera!", "success")
    return redirect(url_for("dashboard"))


@app.route("/edit_project/<int:id>", methods=["POST"])
@login_required
def edit_project(id):
    project = db.session.get(Project, id)
    if project:
        project.title = request.form.get("title")
        project.description = request.form.get("description")
        project.tech_stack = request.form.get("tech_stack")
        project.github_link = request.form.get("github_link")
        project.live_demo = request.form.get("live_demo")
        db.session.commit()
        flash("Pirojeektiin milkaa'inaan fooyya'eera!", "success")
    else:
        flash("Pirojeektiin hin argamne!", "danger")

    return redirect(url_for("dashboard"))


@app.route("/delete_project/<int:id>", methods=["POST", "GET"])
@login_required
def delete_project(id):
    project = db.session.get(Project, id)
    if project:
        db.session.delete(project)
        db.session.commit()
        flash("Pirojeektiin milkaa'inaan haqameera!", "success")
    else:
        flash("Pirojeektiin hin argamne!", "danger")

    return redirect(url_for("dashboard"))


@app.route("/contact", methods=["POST"])
def contact():
    new_message = Message(
        name=request.form.get("name"),
        email=request.form.get("email"),
        message=request.form.get("message"),
    )
    db.session.add(new_message)
    db.session.commit()
    flash("Ergaa keetiif galatoomi! Dafeen si quunnama.", "success")
    return redirect(url_for("home"))


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Keessaa baataniirtu.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# 7. SERVER ENTRYPOINT
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
