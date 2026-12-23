import socket

from backend.command_center.app import create_app


app = create_app()


def find_free_port(start=5000, limit=100):
    """Return the first loopback port that is not already accepting connections."""
    for port in range(start, start + limit):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"No free port found in range {start}-{start + limit - 1}.")


if __name__ == "__main__":
    port = find_free_port()
    print(f"Dev Command Center: http://127.0.0.1:{port}/")
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)
