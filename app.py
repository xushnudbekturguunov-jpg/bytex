import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.utils import secure_filename


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "academy.json"
UPLOAD_DIR = BASE_DIR / "uploads"

# Lokal (Windows) va Render uchun nisbiy papkalar
COURSE_DIRS = {
    "python": BASE_DIR / "python darslik",
    "frontend": BASE_DIR / "frontet darslik",
    "korean": BASE_DIR / "korres tili darslik",
    "freelance": BASE_DIR / "frelans darslik",
}

COURSE_META = {
    "python": {
        "title": "Python darslik",
        "subtitle": "Backend fikrlash va dasturlash asoslari",
        "accent": "#27d7a2",
    },
    "frontend": {
        "title": "Frontend darslik",
        "subtitle": "HTML, CSS, JavaScript va React amaliyoti",
        "accent": "#ffbf47",
    },
    "korean": {
        "title": "Koreys tili darslik",
        "subtitle": "Koreys tilini bosqichma-bosqich o'rganish",
        "accent": "#7dd3fc",
    },
    "freelance": {
        "title": "Freelance darslik",
        "subtitle": "Freelance faoliyatini boshlash va rivojlantirish",
        "accent": "#a855f7",
    },
}

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "xushnudbekturguunov@gmail.com").strip().lower()
SHARED_PASSWORD = os.environ.get("SHARED_PASSWORD", "bydex20262027@#$admin")
MAX_STUDENTS = 30
ACADEMY_NAME = os.environ.get("ACADEMY_NAME", "Bytex Academy")
DONATE_CARD_OWNER = os.environ.get("DONATE_CARD_OWNER", "IBRAGIMOVA MUXAYYO")
DONATE_CARD_NUMBER = os.environ.get("DONATE_CARD_NUMBER", "5614 6835 1008 4718")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.environ.get("VC_ACADEMY_SECRET", "bytex-academy-local-secret")
UPLOAD_DIR.mkdir(exist_ok=True)
(BASE_DIR / "data").mkdir(exist_ok=True)


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def natural_key(path):
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.name)]


def lesson_title(file_path, index):
    stem = file_path.stem
    cleaned = re.sub(r"^\d+\s*[-_.]?\s*", "", stem).strip()
    return cleaned or f"{index}-dars"


def get_courses():
    courses = {}
    for course_id, folder in COURSE_DIRS.items():
        files = sorted(folder.glob("*.mp4"), key=natural_key) if folder.exists() else []
        lessons = []
        for idx, file_path in enumerate(files, start=1):
            lessons.append(
                {
                    "index": idx,
                    "filename": file_path.name,
                    "title": lesson_title(file_path, idx),
                }
            )
        courses[course_id] = {**COURSE_META[course_id], "id": course_id, "lessons": lessons}
    return courses


def default_data():
    return {
        "users": {
            ADMIN_EMAIL: {
                "email": ADMIN_EMAIL,
                "role": "admin",
                "name": "Xushnudbek Turgunov",
                "avatar": "",
                "joined_at": now_iso(),
                "permissions": {},
            }
        },
        "homework": [],
        "chat": [],
        "donations": [],
    }


def load_data():
    if not DATA_FILE.exists():
        data = default_data()
        save_data(data)
        return data
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("users", {})
    data.setdefault("homework", [])
    data.setdefault("chat", [])
    data.setdefault("donations", [])
    if ADMIN_EMAIL not in data["users"]:
        data["users"][ADMIN_EMAIL] = default_data()["users"][ADMIN_EMAIL]
        save_data(data)
    return data


def save_data(data):
    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def current_user():
    email = session.get("email")
    if not email:
        return None
    return load_data()["users"].get(email)


def require_login():
    user = current_user()
    if not user:
        return None
    return user


def is_admin(user):
    return user and user.get("role") == "admin"


def require_admin():
    user = require_login()
    if not is_admin(user):
        abort(403)
    return user


@app.errorhandler(403)
def forbidden(_error):
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


def student_count(data):
    return sum(1 for user in data["users"].values() if user.get("role") == "student")


def get_student_state(user, course_id):
    permissions = user.setdefault("permissions", {})
    state = permissions.setdefault(
        course_id,
        {"unlocked": 0, "progress": {}, "grades": {}, "homework": {}},
    )
    state.setdefault("unlocked", 0)
    state.setdefault("progress", {})
    state.setdefault("grades", {})
    state.setdefault("homework", {})
    return state


def find_homework(data, email, course_id, lesson_index):
    for item in data["homework"]:
        if (
            item.get("email") == email
            and item.get("course_id") == course_id
            and int(item.get("lesson_index", 0)) == int(lesson_index)
        ):
            return item
    return None


def total_score(user):
    score = 0
    count = 0
    for state in user.get("permissions", {}).values():
        for grade in state.get("grades", {}).values():
            score += int(grade)
            count += 1
    return score, count


@app.context_processor
def inject_globals():
    user = current_user()
    return {
        "current_user": user,
        "is_admin": is_admin(user),
        "admin_email": ADMIN_EMAIL,
        "academy_name": ACADEMY_NAME,
        "donate_card_owner": DONATE_CARD_OWNER,
        "donate_card_number": DONATE_CARD_NUMBER,
    }


@app.route("/health")
def health():
    return jsonify({"ok": True, "academy": ACADEMY_NAME})


@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        data = load_data()
        user = data["users"].get(email)
        if password != SHARED_PASSWORD:
            return render_template("login.html", error="Parol noto‘g‘ri.")
        if email == ADMIN_EMAIL and not user:
            data["users"][email] = default_data()["users"][ADMIN_EMAIL]
            save_data(data)
            user = data["users"][email]
        if not user:
            return render_template(
                "login.html",
                error="Bu email admin tomonidan hali qo‘shilmagan.",
            )
        session["email"] = email
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    user = require_login()
    if not user:
        return redirect(url_for("login"))
    data = load_data()
    courses = get_courses()
    rankings = []
    for item in data["users"].values():
        if item.get("role") == "student":
            score, count = total_score(item)
            percent = round((score / (count * 10) * 100), 1) if count else 0
            rankings.append({"email": item["email"], "name": item.get("name") or item["email"], "score": score, "percent": percent})
    rankings.sort(key=lambda row: row["score"], reverse=True)
    return render_template("dashboard.html", user=user, data=data, courses=courses, rankings=rankings)


@app.route("/admin/add-student", methods=["POST"])
def add_student():
    require_admin()
    data = load_data()
    if student_count(data) >= MAX_STUDENTS:
        return redirect(url_for("dashboard", panel="students"))
    email = request.form.get("email", "").strip().lower()
    name = request.form.get("name", "").strip()
    if email and email not in data["users"]:
        data["users"][email] = {
            "email": email,
            "role": "student",
            "name": name or email.split("@")[0],
            "avatar": "",
            "joined_at": now_iso(),
            "permissions": {
                course_id: {"unlocked": 0, "progress": {}, "grades": {}, "homework": {}}
                for course_id in COURSE_DIRS
            },
        }
        save_data(data)
    return redirect(url_for("dashboard", panel="students"))


@app.route("/admin/set-access", methods=["POST"])
def set_access():
    require_admin()
    data = load_data()
    email = request.form.get("email", "").strip().lower()
    user = data["users"].get(email)
    if user and user.get("role") == "student":
        courses = get_courses()
        for course_id in COURSE_DIRS:
            state = get_student_state(user, course_id)
            if courses[course_id]["lessons"]:
                state["unlocked"] = max(int(state.get("unlocked", 0)), 1)
        save_data(data)
    return redirect(url_for("dashboard", panel="students"))


@app.route("/admin/remove-students", methods=["POST"])
def remove_students():
    require_admin()
    data = load_data()
    emails = [email.strip().lower() for email in request.form.getlist("emails")]
    emails = [email for email in emails if email and email != ADMIN_EMAIL]
    for email in emails:
        user = data["users"].get(email)
        if user and user.get("role") == "student":
            data["users"].pop(email, None)
    if emails:
        data["homework"] = [item for item in data["homework"] if item.get("email") not in emails]
    save_data(data)
    return redirect(url_for("dashboard", panel="students"))


@app.route("/video/<course_id>/<path:filename>")
def video(course_id, filename):
    user = require_login()
    if not user or course_id not in COURSE_DIRS:
        abort(403)
    folder = COURSE_DIRS[course_id].resolve()
    file_path = (folder / filename).resolve()
    if folder not in file_path.parents or not file_path.exists():
        abort(404)
    courses = get_courses()
    lesson = next((item for item in courses[course_id]["lessons"] if item["filename"] == filename), None)
    if not lesson:
        abort(404)
    if not is_admin(user):
        state = get_student_state(user, course_id)
        if lesson["index"] > int(state.get("unlocked", 0)):
            abort(403)
    response = send_file(file_path, mimetype="video/mp4", conditional=True, as_attachment=False)
    response.headers["Content-Disposition"] = "inline"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store, max-age=0"
    return response


@app.route("/progress", methods=["POST"])
def progress():
    user = require_login()
    if not user or is_admin(user):
        abort(403)
    payload = request.get_json(force=True)
    course_id = payload.get("course_id")
    lesson_index = str(payload.get("lesson_index"))
    percent = min(100, max(0, float(payload.get("percent", 0))))
    if course_id not in COURSE_DIRS:
        abort(400)
    data = load_data()
    saved_user = data["users"][user["email"]]
    state = get_student_state(saved_user, course_id)
    state["progress"][lesson_index] = max(float(state["progress"].get(lesson_index, 0)), percent)
    save_data(data)
    return jsonify({"ok": True, "percent": state["progress"][lesson_index]})


@app.route("/homework/notify", methods=["POST"])
def notify_homework():
    user = require_login()
    if not user or is_admin(user):
        abort(403)
    payload = request.get_json(silent=True) or {}
    course_id = payload.get("course_id") or request.form.get("course_id")
    lesson_index = int(payload.get("lesson_index") or request.form.get("lesson_index", 0))
    if course_id not in COURSE_DIRS:
        abort(400)
    data = load_data()
    saved_user = data["users"][user["email"]]
    state = get_student_state(saved_user, course_id)
    if float(state["progress"].get(str(lesson_index), 0)) < 90:
        return jsonify({"ok": False, "error": "Dars hali yetarli ko'rilmagan"}), 403
    if state["homework"].get(str(lesson_index)) in {"pending", "checked"}:
        return jsonify({"ok": True, "status": state["homework"][str(lesson_index)]})

    existing = find_homework(data, user["email"], course_id, lesson_index)
    if existing and existing.get("status") == "checked":
        return jsonify({"ok": True, "status": "checked"})

    if existing:
        existing.update(
            {
                "status": "pending",
                "grade": None,
                "note": "Darsni ko'rib bo'ldi",
                "file": "",
                "original_name": "",
                "updated_at": now_iso(),
            }
        )
    else:
        data["homework"].append(
            {
                "id": uuid.uuid4().hex,
                "email": user["email"],
                "name": user.get("name") or user["email"],
                "course_id": course_id,
                "lesson_index": lesson_index,
                "status": "pending",
                "grade": None,
                "note": "Darsni ko'rib bo'ldi",
                "file": "",
                "original_name": "",
                "created_at": now_iso(),
            }
        )
    state["homework"][str(lesson_index)] = "pending"
    save_data(data)
    return jsonify({"ok": True, "status": "pending"})


@app.route("/homework/upload", methods=["POST"])
def upload_homework():
    return redirect(url_for("dashboard", panel="lessons"))


@app.route("/admin/grade", methods=["POST"])
def grade_homework():
    require_admin()
    data = load_data()
    homework_id = request.form.get("homework_id")
    grade = max(1, min(10, int(request.form.get("grade", 10))))
    for item in data["homework"]:
        if item["id"] == homework_id:
            item["status"] = "checked"
            item["grade"] = grade
            item["checked_at"] = now_iso()
            student = data["users"].get(item["email"])
            if student:
                state = get_student_state(student, item["course_id"])
                state["grades"][str(item["lesson_index"])] = grade
                state["homework"][str(item["lesson_index"])] = "checked"
                lessons_count = len(get_courses()[item["course_id"]]["lessons"])
                state["unlocked"] = min(max(int(state.get("unlocked", 0)), int(item["lesson_index"]) + 1), lessons_count)
            break
    save_data(data)
    return redirect(url_for("dashboard", panel="homework"))


@app.route("/download-homework/<homework_id>")
def download_homework(homework_id):
    require_admin()
    data = load_data()
    item = next((hw for hw in data["homework"] if hw["id"] == homework_id), None)
    if not item or not item.get("file"):
        abort(404)
    return send_file(UPLOAD_DIR / item["file"], as_attachment=True, download_name=item.get("original_name") or "homework")


@app.route("/donate/send", methods=["POST"])
def send_donation():
    user = require_login()
    if not user or is_admin(user):
        abort(403)
    full_name = request.form.get("full_name", "").strip()
    amount = request.form.get("amount", "").strip()
    note = request.form.get("note", "").strip()
    receipt = request.files.get("receipt")
    if not full_name or not amount or not receipt or not receipt.filename:
        return redirect(url_for("dashboard", panel="donate"))
    original_name = secure_filename(receipt.filename)
    stored_file = f"donation_{uuid.uuid4().hex}_{original_name}"
    receipt.save(UPLOAD_DIR / stored_file)
    data = load_data()
    data["donations"].append(
        {
            "id": uuid.uuid4().hex,
            "email": user["email"],
            "account_name": user.get("name") or user["email"],
            "full_name": full_name,
            "amount": amount,
            "note": note,
            "file": stored_file,
            "original_name": original_name,
            "created_at": now_iso(),
        }
    )
    save_data(data)
    return redirect(url_for("dashboard", panel="donate"))


@app.route("/admin/donation/<donation_id>")
def download_donation(donation_id):
    require_admin()
    data = load_data()
    item = next((donation for donation in data["donations"] if donation["id"] == donation_id), None)
    if not item or not item.get("file"):
        abort(404)
    return send_file(UPLOAD_DIR / item["file"], as_attachment=True, download_name=item.get("original_name") or "donation")


@app.route("/admin/donation/delete", methods=["POST"])
def delete_donation():
    require_admin()
    donation_id = request.form.get("donation_id", "")
    data = load_data()
    data["donations"] = [donation for donation in data["donations"] if donation.get("id") != donation_id]
    save_data(data)
    return redirect(url_for("dashboard", panel="donate"))


@app.route("/chat/send", methods=["POST"])
def send_chat():
    user = require_login()
    if not user:
        abort(403)
    message = request.form.get("message", "").strip()
    if message:
        data = load_data()
        data["chat"].append({"id": uuid.uuid4().hex, "email": user["email"], "name": user.get("name") or user["email"], "role": user.get("role"), "message": message[:600], "created_at": now_iso()})
        data["chat"] = data["chat"][-200:]
        save_data(data)
    return redirect(url_for("dashboard", panel="chat"))


@app.route("/admin/chat/delete", methods=["POST"])
def delete_chat():
    user = require_login()
    if not is_admin(user):
        return jsonify({"ok": False, "error": "forbidden"}), 403

    ids = request.form.getlist("message_ids")
    if not ids:
        raw = request.get_json(silent=True) or {}
        ids = raw.get("message_ids") or []
    single = request.form.get("message_id", "").strip()
    if single:
        ids = list(ids) + [single]

    id_set = {str(item) for item in ids if item}
    data = load_data()
    data["chat"] = [message for message in data["chat"] if str(message.get("id")) not in id_set]
    save_data(data)
    return jsonify({"ok": True, "removed": len(id_set)})


@app.route("/profile", methods=["POST"])
def profile():
    user = require_login()
    if not user:
        abort(403)
    data = load_data()
    saved_user = data["users"][user["email"]]
    saved_user["name"] = request.form.get("name", "").strip() or saved_user.get("name") or saved_user["email"]
    avatar = request.files.get("avatar")
    if avatar and avatar.filename:
        ext = Path(secure_filename(avatar.filename)).suffix or ".jpg"
        avatar_name = f"avatar_{uuid.uuid4().hex}{ext}"
        avatar.save(UPLOAD_DIR / avatar_name)
        saved_user["avatar"] = avatar_name
    save_data(data)
    return redirect(url_for("dashboard", panel="profile"))


@app.route("/avatar/<filename>")
def avatar(filename):
    path = UPLOAD_DIR / filename
    if not path.exists():
        abort(404)
    return send_file(path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug, host="0.0.0.0", port=port, use_reloader=False)
