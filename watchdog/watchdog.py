
import os
import smtplib
import time
import urllib.request
from email.message import EmailMessage

TARGETS = {
    "n8n": "http://n8n:5678/healthz",
    "app": "http://app:8000/readyz",
    "worker": "http://app:8000/workerz",
}
CHECK_EVERY = 10  # seconds
FAILS_BEFORE_ALERT = 2
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")  # empty = no phone alerts
HEARTBEAT_URL = os.getenv("HEARTBEAT_URL", "")  # empty = no outside heartbeat


def is_up(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status == 200
    except Exception:  # any failure to answer counts as down
        return False


def send_email(text):
    message = EmailMessage()
    message["From"] = "watchdog@example.com"
    message["To"] = "operator@example.com"
    message["Subject"] = text
    message.set_content(text)
    try:
        with smtplib.SMTP("mailpit", 1025, timeout=10) as smtp:
            smtp.send_message(message)
        return True
    except OSError as error:
        print("could not send email:", error)
        return False


def send_phone(text):
    if not NTFY_TOPIC:
        return False
    request = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=text.encode(),
        headers={"Title": "Webhook Monitor", "Priority": "high"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            return True
    except Exception as error:
        print("could not send phone alert:", type(error).__name__)
        return False


def send(text):
    """Tries both. One working channel counts as told."""
    emailed = send_email(text)
    pushed = send_phone(text)
    return emailed or pushed


def check(name, up, state):
    """Alerts once when a service goes down and once when it comes back."""
    if up:
        state["fails"] = 0
        if state["alerted"] and send(f"RECOVERED: {name} is working again"):
            state["alerted"] = False
        return
    state["fails"] += 1
    print(f"{name} did not answer ({state['fails']})")
    if state["fails"] >= FAILS_BEFORE_ALERT and not state["alerted"]:
        state["alerted"] = send(f"DOWN: {name} is not answering")


def ping_outside():
    """Tells an outside service that this PC and the watchdog are alive."""
    if not HEARTBEAT_URL:
        return
    try:
        with urllib.request.urlopen(HEARTBEAT_URL, timeout=10):
            pass
    except Exception as error:
        print("outside heartbeat failed:", type(error).__name__)


def main():
    states = {name: {"fails": 0, "alerted": False} for name in TARGETS}
    print("watchdog started, phone alerts", "on" if NTFY_TOPIC else "off")
    print("outside heartbeat", "on" if HEARTBEAT_URL else "off")
    while True:
        ping_outside()
        for name, url in TARGETS.items():
            check(name, is_up(url), states[name])
        time.sleep(CHECK_EVERY)


if __name__ == "__main__":
    main()