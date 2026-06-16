import time

def log(event, data=None):
    with open("logs/v2_audit.log", "a") as f:
        f.write(f"{time.time()} | {event} | {data}\n")
