import socket
import sys
import os
import threading
import gzip
    

def handle_post(path, directory, headers, connection, body_start):
    try:
        filename = path[len("/files/"):]
        content_length = 0
        for header in headers:
            parts = header.split(":", 1)
            if len(parts) == 2 and parts[0].lower().strip() == "content-length":
                content_length = int(parts[1].strip())
                break

        body = body_start
        while len(body) < content_length:
            chunk = connection.recv(content_length - len(body))
            if not chunk:
                break
            body += chunk

        full_path = os.path.join(directory, filename)
        with open(full_path, "wb") as f:
            f.write(body)

        return "HTTP/1.1 201 Created\r\n\r\n".encode("utf-8")

    except Exception as e:
        import traceback
        print("Exception in handle_post:")
        traceback.print_exc()
        return "HTTP/1.1 500 Internal Server Error\r\n\r\n".encode("utf-8")


def handle_echo(path, headers,close = None):
    message = path[len("/echo/"):]

    gzip_message = gzip.compress(message.encode("utf-8"))
    supports_gzip = False

    for i in headers:
        if i.lower().startswith("accept-encoding"):
            if "gzip" in i.lower():
                supports_gzip = True
                break

    if supports_gzip and not close:
        return (
            "HTTP/1.1 200 OK\r\n"
            "Content-Encoding: gzip\r\n"
            "Content-Type: text/plain\r\n"
            f"Content-Length: {len(gzip_message)}\r\n"
            "\r\n"
        ).encode("utf-8") + gzip_message

    elif supports_gzip and  close:
         return (
            "HTTP/1.1 200 OK\r\n"
            "Content-Encoding: gzip\r\n"
            "Content-Type: text/plain\r\n"
            f"Content-Length: {len(gzip_message)}\r\n"
            "Connection: close\r\n"
            "\r\n"
        ).encode("utf-8") + gzip_message
    elif not supports_gzip and  close:
        return (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/plain\r\n"
        f"Content-Length: {len(message)}\r\n"
        "Connection: close\r\n"
        "\r\n"
        f"{message}"
    ).encode("utf-8")
    else:
        return (
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/plain\r\n"
        f"Content-Length: {len(message)}\r\n"
        "\r\n"
        f"{message}"
    ).encode("utf-8")


def handle_root(close = None):
    if close:
        return ("HTTP/1.1 200 OK\r\n"
                "Connection: close\r\n"
                ).encode("utf-8")
    return "HTTP/1.1 200 OK\r\n\r\n".encode("utf-8")


def handle_user_agent(headers,close):
    for header in headers:
        if header.lower().startswith("user-agent:"):
            user_agent = header[len("User-Agent: "):]
            if close:
                return (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/plain\r\n"
                f"Content-Length: {len(user_agent)}\r\n"
                "Connection: close\r\n"
                "\r\n"
                f"{user_agent}"
            ).encode("utf-8")
            else:       
                return (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: text/plain\r\n"
                f"Content-Length: {len(user_agent)}\r\n"
                "\r\n"
                f"{user_agent}"
            ).encode("utf-8")
    return "HTTP/1.1 404 Not Found\r\n\r\n".encode("utf-8")


def handle_file(path, directory):
    filename = path[len("/files/"):]
    full_path = os.path.join(directory, filename)

    if os.path.isfile(full_path):
        with open(full_path, "rb") as f:
            content = f.read()
        return (
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: application/octet-stream\r\n"
            f"Content-Length: {len(content)}\r\n"
            "\r\n"
        ).encode("utf-8") + content
    else:
        return "HTTP/1.1 404 Not Found\r\n\r\n".encode("utf-8")


def handler(connection, directory):
    try:
        while True:
            request_data = b""
            while b"\r\n\r\n" not in request_data:
                chunk = connection.recv(1024)
                if not chunk:
                    break
                request_data += chunk

            if b"\r\n\r\n" not in request_data:
                return

            header_part, body_part = request_data.split(b"\r\n\r\n", 1)
            request_text = header_part.decode("utf-8", errors="ignore")
            lines = request_text.splitlines()

            if not lines:
                return

            request_line = lines[0]
            method, path, _ = request_line.split(" ")
            headers = lines[1:]

            conn_close = any(
                "connection: close" in h.lower()
                for h in headers
            )

            if method == "POST" and directory and path.startswith("/files/"):
                response = handle_post(path, directory, headers, connection, body_part)
            elif method == "GET" and path == "/":
                response = handle_root(conn_close)
                if conn_close:
                    connection.sendall(response)
                    break
            elif method == "GET" and path.startswith("/echo/"):
                print("aaaaaaa")
                response = handle_echo(path, headers,conn_close)
                if conn_close:
                    connection.sendall(response)
                    break
            elif method == "GET" and path.startswith("/user-agent"):
                response = handle_user_agent(headers,conn_close)
                if conn_close:
                    connection.sendall(response)
                    break
            elif method == "GET" and path.startswith("/files/") and directory:
                response = handle_file(path, directory)
            else:
                response = "HTTP/1.1 404 Not Found\r\n\r\n".encode("utf-8")

            connection.sendall(response)

    except Exception as e:
        print(" Exception in handler:", e)

    finally:
        connection.close()


def main():
    directory = None
    if "--directory" in sys.argv:
        idx = sys.argv.index("--directory") + 1
        if idx < len(sys.argv):
            directory = os.path.abspath(sys.argv[idx])

    server_socket = socket.create_server(("localhost", 4221), reuse_port=True)

    while True:
        conn, _ = server_socket.accept()
        threading.Thread(target=handler, args=(conn, directory)).start()


if __name__ == "__main__":
    main()