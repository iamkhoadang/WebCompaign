import os

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, session, url_for

from config import Config
from services.auth_service import AccountDataError, authenticate_user, get_user_by_id, initialize_database
from services.campaign_service import get_campaign, get_campaigns
from services.ctf_content_service import ProtectedContentError, get_campaign_comments
from services.github_service import delete_cached_github_comment, get_cached_comments, start_auto_sync, sync_comments
from utils.auth_decorators import login_required, role_required
from utils.comment_parser import simplify_comment

app = Flask(__name__)
app.config.from_object(Config)
initialize_database()


def safe_next(value):
    return value if value and value.startswith("/") and not value.startswith("//") else None


def get_comments_for_campaign(campaign_id):
    if campaign_id == "sea-01":
        return get_cached_comments()
    try:
        return get_campaign_comments(campaign_id)
    except ProtectedContentError:
        return []


def campaigns_with_question_counts():
    campaigns = []
    for item in get_campaigns():
        campaign = dict(item)
        comments = get_comments_for_campaign(campaign["id"])
        if comments:
            campaign["question_count"] = sum(1 for comment in comments if comment.get("message_type") == "question")
        campaigns.append(campaign)
    return campaigns


@app.context_processor
def inject_user():
    return {"current_user": session.get("user")}


@app.before_request
def refresh_session_user():
    """Keep display name and role in an existing browser session up to date."""
    if not session.get("user"):
        return
    try:
        user = get_user_by_id(session["user"].get("id"))
    except AccountDataError:
        return
    if not user or not user.get("active"):
        session.clear()
        return
    session["user"] = {key: user[key] for key in ("id", "username", "display_name", "role")}


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user"):
        return redirect(url_for("index"))
    next_url = safe_next(request.values.get("next"))
    if request.method == "POST":
        try:
            user = authenticate_user(request.form.get("username", ""), request.form.get("password", ""))
        except AccountDataError:
            flash("Hệ thống chưa thể đọc dữ liệu tài khoản. Vui lòng kiểm tra lại SQLite database.", "error")
            return render_template("login.html", next_url=next_url), 500
        if not user:
            flash("Tên đăng nhập hoặc mật khẩu không chính xác.", "error")
        elif not user.get("active", False):
            flash("Tài khoản hiện không được phép đăng nhập.", "error")
        else:
            session.clear()
            session["user"] = {key: user[key] for key in ("id", "username", "display_name", "role")}
            session.permanent = request.form.get("remember") == "on"
            return redirect(next_url or url_for("index"))
    return render_template("login.html", next_url=next_url)


@app.get("/logout")
def logout():
    session.clear()
    flash("Bạn đã đăng xuất thành công.", "success")
    return redirect(url_for("login"))


@app.get("/")
@login_required
def index():
    return render_template("index.html", campaigns=campaigns_with_question_counts())


@app.get("/campaign/<campaign_id>")
@login_required
def campaign_detail(campaign_id):
    campaign = get_campaign(campaign_id)
    if not campaign:
        abort(404)
    campaign = dict(campaign)
    comments = get_comments_for_campaign(campaign["id"])
    if comments:
        campaign["question_count"] = sum(1 for comment in comments if comment.get("message_type") == "question")
    return render_template("campaign_detail.html", campaign=campaign)


@app.post("/api/sync")
@login_required
@role_required("admin")
def sync():
    success, message, using_cached = sync_comments()
    return jsonify(success=success, message=message, using_cached_data=using_cached), (200 if success else 503)


@app.get("/api/campaigns")
@login_required
def campaigns_api():
    return jsonify(success=True, campaigns=campaigns_with_question_counts())


@app.get("/api/comments")
@login_required
def comments_api():
    campaign_id = request.args.get("campaign_id", "sea-01")
    if not get_campaign(campaign_id):
        return jsonify(success=False, message="Không tìm thấy chiến dịch."), 404
    return jsonify(success=True, comments=[simplify_comment(comment) for comment in get_comments_for_campaign(campaign_id)])


@app.delete("/api/comments/<int:comment_id>")
@login_required
@role_required("admin")
def delete_comment(comment_id):
    success, message, status = delete_cached_github_comment(comment_id)
    return jsonify(success=success, message=message), status


@app.errorhandler(401)
def unauthorized(error):
    return render_template("errors/401.html"), 401


@app.errorhandler(403)
def forbidden(error):
    return render_template("errors/403.html"), 403


@app.errorhandler(404)
def missing(error):
    return render_template("errors/404.html"), 404


if __name__ == "__main__":
    start_auto_sync()
    # Disable the development reloader so it cannot start a duplicate sync worker.
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
        use_reloader=False,
    )
