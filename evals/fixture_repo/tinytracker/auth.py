import hashlib
import time

SESSION_TTL_SECONDS = 60 * 60 * 24
_sessions = {}


def hash_password(password, salt):
    return hashlib.sha256((salt + password).encode()).hexdigest()


def login(user, password):
    if hash_password(password, user.salt) != user.password_hash:
        return None
    token = hashlib.sha256(f"{user.id}{time.time()}".encode()).hexdigest()
    _sessions[token] = (user.id, time.time())
    return token


def current_user_id(token):
    entry = _sessions.get(token)
    if entry is None:
        return None
    user_id, created = entry
    if time.time() - created > SESSION_TTL_SECONDS:
        del _sessions[token]
        return None
    return user_id


def reset_password(user, new_password):
    user.password_hash = hash_password(new_password, user.salt)
    # TODO: invalidate existing sessions for this user
