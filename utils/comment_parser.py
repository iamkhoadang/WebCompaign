def simplify_comment(comment):
    """Return only fields the browser needs from a GitHub API comment."""
    return {
        "id": comment.get("id"),
        "author": comment.get("author", comment.get("user", {}).get("login", "GitHub")),
        "body": comment.get("decrypted_body", comment.get("body", "")),
        "is_decrypted": bool(comment.get("result_envelope")),
        "message_type": comment.get("message_type"),
        "created_at": comment.get("created_at", ""),
        "html_url": comment.get("html_url", ""),
    }
