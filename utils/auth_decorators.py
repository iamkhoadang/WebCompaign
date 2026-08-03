from functools import wraps

from flask import jsonify, redirect, request, session, url_for


def _is_api_request():
    return request.path.startswith("/api/")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" in session:
            return view(*args, **kwargs)
        if _is_api_request():
            return jsonify(success=False, message="Bạn cần đăng nhập để thực hiện thao tác này."), 401
        return redirect(url_for("login", next=request.full_path.rstrip("?")))
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if session.get("user", {}).get("role") != role:
                return jsonify(success=False, message="Bạn không có quyền thực hiện thao tác này."), 403
            return view(*args, **kwargs)
        return wrapped
    return decorator
