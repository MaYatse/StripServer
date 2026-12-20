if __package__:
    from .stripserver import create_app
else:
    from stripserver import create_app

app = create_app()


if __name__ == "__main__":
    try:
        app.run(host="0.0.0.0", port=5000, use_reloader=False)
    finally:
        app.extensions["strip_plugins"].stop()
