import os
from pathlib import Path

from flask import Flask

from .plugins.manager import PluginManager
from .plugins.routes import bp as plugins_bp
from .plugins.scripts import PythonRuntime
from .web import bp as web_bp


def create_app(config=None):
    project_dir = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        instance_path=str(project_dir / "instance"),
        template_folder=str(project_dir / "templates"),
        static_folder=str(project_dir / "static"),
    )
    app.config.from_mapping(
        LED_HOST=os.getenv("STRIP_LED_HOST", "").strip(),
        LED_PORT=os.getenv("STRIP_LED_PORT", "4210"),
        LED_PIXELS=os.getenv("STRIP_LED_PIXELS", "300"),
        PLUGIN_TOKEN=os.getenv("STRIP_PLUGIN_TOKEN", ""),
        PLUGIN_DIR=os.getenv("STRIP_PLUGIN_DIR") or Path(app.instance_path) / "plugins",
        PYTHON_COMPONENT=os.getenv("STRIP_PYTHON_COMPONENT"),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if config is not None:
        app.config.update(config)

    port = int(app.config["LED_PORT"])
    pixels = int(app.config["LED_PIXELS"])
    if not 1 <= port <= 65535:
        raise ValueError("LED_PORT must be between 1 and 65535")
    if not 1 <= pixels <= 21835:
        raise ValueError("LED_PIXELS must fit in one RGB UDP datagram (1 to 21835)")

    app.extensions["strip_plugins"] = PluginManager(
        directory=Path(app.config["PLUGIN_DIR"]),
        host=app.config["LED_HOST"],
        port=port,
        pixel_count=pixels,
        logger=app.logger,
        runtime=PythonRuntime.detect(app.config["PYTHON_COMPONENT"]),
    )
    app.register_blueprint(web_bp)
    app.register_blueprint(plugins_bp)
    return app
