from hmac import compare_digest

from flask import Blueprint, current_app, request
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from .manager import PluginConflict
from .scripts import MAX_SOURCE_BYTES, PythonRuntimeUnavailable

bp = Blueprint("plugins", __name__, url_prefix="/api/plugins")


def manager():
    return current_app.extensions["strip_plugins"]


@bp.before_request
def authorize_changes():
    if request.method not in {"POST", "PUT", "DELETE"}:
        return

    token = current_app.config["PLUGIN_TOKEN"]
    if not token:
        return {"error": "Настройте STRIP_PLUGIN_TOKEN на сервере."}, 503
    auth = request.authorization
    if auth is None or auth.type != "bearer" or not compare_digest((auth.token or "").encode(), token.encode()):
        return {"error": "Укажите действующий токен доступа."}, 401, {"WWW-Authenticate": "Bearer"}


@bp.errorhandler(RequestEntityTooLarge)
def upload_too_large(_error):
    return {"error": "Размер запроса превышает 2 МиБ."}, 413


@bp.errorhandler(BadRequest)
def invalid_json(_error):
    return {"error": "Не удалось прочитать JSON."}, 400


@bp.errorhandler(PluginConflict)
def plugin_conflict(error):
    return {"error": str(error)}, 409


@bp.get("")
def list_plugins():
    return manager().status()


@bp.post("")
def upload_plugin():
    return save_plugin()


@bp.put("/<plugin_id>/file")
def replace_plugin(plugin_id):
    return save_plugin(replace_id=plugin_id)


def save_plugin(*, replace_id=None):
    try:
        if request.is_json:
            plugin = manager().upload(request.get_json(), replace_id=replace_id)
        elif request.mimetype == "multipart/form-data":
            script = request.files.get("file")
            if script is None:
                return {"error": "Добавьте .py-файл в поле file."}, 400
            plugin = manager().upload_script(script.filename, script.read(MAX_SOURCE_BYTES + 1), replace_id=replace_id)
        else:
            return {"error": "Отправьте JSON или .py-файл в поле file (multipart/form-data)."}, 415
    except RecursionError:
        raise BadRequest from None
    except ValueError as error:
        return {"error": str(error)}, 400
    except KeyError:
        return {"error": "Плагин с таким id не найден."}, 404
    except OSError:
        current_app.logger.exception("Не удалось сохранить плагин")
        return {"error": "Не удалось сохранить файл плагина."}, 500
    return plugin, 201 if replace_id is None else 200


@bp.delete("/<plugin_id>/file")
def delete_plugin(plugin_id):
    try:
        manager().delete(plugin_id)
    except KeyError:
        return {"error": "Плагин с таким id не найден."}, 404
    except OSError:
        current_app.logger.exception("Не удалось удалить плагин")
        return {"error": "Не удалось удалить файл плагина."}, 500
    return "", 204


@bp.put("/active")
def activate_plugin():
    if not request.is_json:
        return {"error": "Отправьте id плагина как application/json."}, 415
    try:
        body = request.get_json()
    except RecursionError:
        raise BadRequest from None
    if not isinstance(body, dict) or not isinstance(body.get("id"), str):
        return {"error": "Укажите id плагина."}, 400

    plugins = manager()
    if not plugins.host:
        return {"error": "Укажите STRIP_LED_HOST на сервере."}, 409
    try:
        plugins.activate(body["id"])
    except KeyError:
        return {"error": "Плагин с таким id не найден."}, 404
    except PythonRuntimeUnavailable as error:
        return {"error": str(error)}, 503
    return plugins.status()


@bp.delete("/active")
def stop_plugin():
    plugins = manager()
    plugins.stop()
    return plugins.status()
