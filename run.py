from server.app import app, socketio
from server.config import settings

if __name__ == "__main__":
    socketio.run(
        app,
        host=settings.host,
        port=settings.port,
        debug=settings.debug,
    )
