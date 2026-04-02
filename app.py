import os
import time
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for

# ---------------------------
# FILE STORAGE PATHS
# ---------------------------
STORAGE_DIR = "storage"
HISTORY_FILE = os.path.join(STORAGE_DIR, "history.json")
USER_STATS_FILE = os.path.join(STORAGE_DIR, "user_stats.json")
WEAK_KEYS_FILE = os.path.join(STORAGE_DIR, "weak_keys.json")

# ---------------------------
# FLASK APP
# ---------------------------
app = Flask(__name__)


# ---------------------------
# UTILS (JSON FILE HANDLING)
# ---------------------------
import json


def ensure_project_files():
    if not os.path.exists(STORAGE_DIR):
        os.makedirs(STORAGE_DIR)

    if not os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "w") as f:
            json.dump([], f, indent=4)

    if not os.path.exists(USER_STATS_FILE):
        with open(USER_STATS_FILE, "w") as f:
            json.dump({}, f, indent=4)

    if not os.path.exists(WEAK_KEYS_FILE):
        with open(WEAK_KEYS_FILE, "w") as f:
            json.dump({"letters": {}, "words": {}}, f, indent=4)


def load_json(path):
    try:
        with open(path, "r") as f:
            return json.load(f)
    except:
        return [] if "history" in path else {}


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=4)


ensure_project_files()


# ---------------------------
# TYPING TEXT DATABASE
# ---------------------------
PARAGRAPHS = {
    "Easy": "Typing is fun and easy when you practice daily.",
    "Medium": "Python programming is powerful and helps build real world applications.",
    "Hard": "Artificial intelligence is transforming the world with automation and deep learning models."
}

WORDS = {
    "Easy": "cat dog sun pen book ball milk fish tree",
    "Medium": "python coding flask project typing speed analyzer practice",
    "Hard": "synchronization architecture optimization cryptography concurrency scalability"
}


# ---------------------------
# RESULT CALCULATION
# ---------------------------
def calculate_results(original, typed, time_taken):
    original_words = original.split()
    typed_words = typed.split()

    correct_words = 0
    wrong_words = 0

    for i in range(min(len(original_words), len(typed_words))):
        if original_words[i] == typed_words[i]:
            correct_words += 1
        else:
            wrong_words += 1

    extra_words = max(0, len(typed_words) - len(original_words))
    wrong_words += extra_words

    total_words = len(typed_words)
    total_chars = len(typed)

    wpm = (total_words / time_taken) * 60 if time_taken > 0 else 0
    cpm = (total_chars / time_taken) * 60 if time_taken > 0 else 0

    accuracy = (correct_words / len(original_words)) * 100 if len(original_words) > 0 else 0
    total_errors = wrong_words

    return {
        "wpm": round(wpm, 2),
        "cpm": round(cpm, 2),
        "accuracy": round(accuracy, 2),
        "correct_words": correct_words,
        "wrong_words": wrong_words,
        "total_errors": total_errors,
    }


# ---------------------------
# BADGE + RANK SYSTEM
# ---------------------------
def calculate_badge_and_rank(best_wpm):
    if best_wpm <= 20:
        badge = "Beginner"
    elif best_wpm <= 40:
        badge = "Intermediate"
    elif best_wpm <= 60:
        badge = "Advanced"
    else:
        badge = "Pro"

    if best_wpm <= 20:
        rank = "Bronze"
    elif best_wpm <= 35:
        rank = "Silver"
    elif best_wpm <= 50:
        rank = "Gold"
    elif best_wpm <= 70:
        rank = "Platinum"
    else:
        rank = "Diamond"

    return badge, rank


def update_user_best(stats, result):
    updated = False

    if result["wpm"] > stats.get("best_wpm", 0):
        stats["best_wpm"] = round(result["wpm"], 2)
        updated = True

    if result["accuracy"] > stats.get("best_accuracy", 0):
        stats["best_accuracy"] = round(result["accuracy"], 2)
        updated = True

    badge, rank = calculate_badge_and_rank(stats["best_wpm"])

    badges = stats.get("badges", [])
    if badge not in badges:
        badges.append(badge)
        stats["badges"] = badges
        updated = True

    if stats.get("rank") != rank:
        stats["rank"] = rank
        updated = True

    if updated:
        save_json(USER_STATS_FILE, stats)


# ---------------------------
# WEAK KEY UPDATE
# ---------------------------
def update_weak_keys(original, typed):
    weak_data = load_json(WEAK_KEYS_FILE)

    if "letters" not in weak_data:
        weak_data["letters"] = {}
    if "words" not in weak_data:
        weak_data["words"] = {}

    # letters
    for i in range(min(len(original), len(typed))):
        if original[i] != typed[i]:
            ch = original[i].lower()
            if ch.isalpha():
                weak_data["letters"][ch] = weak_data["letters"].get(ch, 0) + 1

    # words
    o_words = original.split()
    t_words = typed.split()
    for i in range(min(len(o_words), len(t_words))):
        if o_words[i] != t_words[i]:
            word = o_words[i].lower()
            weak_data["words"][word] = weak_data["words"].get(word, 0) + 1

    save_json(WEAK_KEYS_FILE, weak_data)


# ---------------------------
# GET OR CREATE USER
# ---------------------------
def get_or_create_user():
    stats = load_json(USER_STATS_FILE)

    if "name" not in stats or not stats.get("name"):
        stats["name"] = "User"
        stats["current_streak"] = 0
        stats["longest_streak"] = 0
        stats["last_active_date"] = ""
        stats["best_wpm"] = 0
        stats["best_accuracy"] = 0
        stats["rank"] = "Bronze"
        stats["badges"] = []

        save_json(USER_STATS_FILE, stats)

    return stats


# ---------------------------
# ROUTES
# ---------------------------
@app.route("/")
def home():
    stats = get_or_create_user()
    return render_template("index.html", stats=stats)


@app.route("/setname", methods=["POST"])
def setname():
    name = request.form.get("name", "").strip()
    stats = get_or_create_user()

    if name:
        stats["name"] = name
        save_json(USER_STATS_FILE, stats)

    return redirect(url_for("home"))


@app.route("/start_test", methods=["GET", "POST"])
def start_test():
    if request.method == "GET":
        return render_template("start_test.html")

    mode = request.form.get("mode")
    difficulty = request.form.get("difficulty")
    duration = int(request.form.get("duration"))

    if mode == "Paragraph Mode":
        original_text = PARAGRAPHS[difficulty]
    else:
        original_text = WORDS[difficulty]

    return render_template(
        "typing_test.html",
        original_text=original_text,
        mode=mode,
        difficulty=difficulty,
        duration=duration
    )


@app.route("/submit_test", methods=["POST"])
def submit_test():
    original_text = request.form.get("original_text")
    typed_text = request.form.get("typed_text")
    mode = request.form.get("mode")
    difficulty = request.form.get("difficulty")
    duration = int(request.form.get("duration"))
    time_taken = float(request.form.get("time_taken"))

    result = calculate_results(original_text, typed_text, time_taken)

    result["mode"] = mode
    result["difficulty"] = difficulty
    result["time_mode"] = duration
    result["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Save to history
    history = load_json(HISTORY_FILE)
    history.append(result)
    save_json(HISTORY_FILE, history)

    # Update weak keys
    update_weak_keys(original_text, typed_text)

    # Update profile best stats
    stats = get_or_create_user()
    update_user_best(stats, result)

    return render_template("result.html", result=result)


@app.route("/history")
def history():
    history_data = load_json(HISTORY_FILE)
    return render_template("history.html", history=history_data[::-1])


@app.route("/weakkeys")
def weakkeys():
    weak_data = load_json(WEAK_KEYS_FILE)
    return render_template("weakkeys.html", weak=weak_data)


@app.route("/profile")
def profile():
    stats = get_or_create_user()
    return render_template("profile.html", stats=stats)


@app.route("/reset_history")
def reset_history():
    save_json(HISTORY_FILE, [])
    save_json(WEAK_KEYS_FILE, {"letters": {}, "words": {}})
    return redirect(url_for("home"))


# ---------------------------
# MAIN
# ---------------------------
if __name__ == "__main__":
    app.run(debug=True)