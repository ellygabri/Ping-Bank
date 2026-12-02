import signal
import sys

from app import app, iniciar_sistema


def encerrar(sinal, quadro):
    sys.exit(0)


if __name__ == "__main__":
    iniciar_sistema()
    signal.signal(signal.SIGTERM, encerrar)

    app.run(debug = True, use_reloader = False)