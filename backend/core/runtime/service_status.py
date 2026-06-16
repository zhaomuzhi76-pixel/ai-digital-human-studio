import os
import socket
import requests
import subprocess


def get_pid(name):
    try:
        result = subprocess.check_output(["pgrep", "-f", name])
        return result.decode().strip().split("\n")[0]
    except:
        return None


def check_port(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except:
        return False
    finally:
        s.close()


def get_ngrok_url():
    try:
        res = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=1)
        data = res.json()
        return data["tunnels"][0]["public_url"]
    except:
        return None
