import smtplib
import time
import urllib.request
from email.message import EmailMessage

TARGETS = {"n8n": "http://n8n:5678/healthz", "app": "http://app:8000/readyz"}
CHECK_EVERY = 30  # seconds
FAILS_BEFORE_ALERT = 3


def is_up(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status == 200
    except Exception:  # any failure to answer counts as down
        return False


def send(subject):
    message = EmailMessage()
    message["From"] = "watchdog@example.com"
    message["To"] = "operator@example.com"
    message["Subject"] = subject
    message.set_content(subject)
    try:
        with smtplib.SMTP("mailpit", 1025, timeout=10) as smtp:
            smtp.send_message(message)
        return True
    except OSError as error:
        print("could not send email:", error)
        return False


def check(name, up, state):
    """Emails once when a service goes down and once when it comes back."""
    if up:
        state["fails"] = 0
        if state["alerted"] and send(f"RECOVERED: {name} is working again"):
            state["alerted"] = False
        return
    state["fails"] += 1
    print(f"{name} did not answer ({state['fails']})")
    if state["fails"] >= FAILS_BEFORE_ALERT and not state["alerted"]:
        state["alerted"] = send(f"DOWN: {name} is not answering")


def main():
    states = {name: {"fails": 0, "alerted": False} for name in TARGETS}
    print("watchdog started")
    while True:
        for name, url in TARGETS.items():
            check(name, is_up(url), states[name])
        time.sleep(CHECK_EVERY)


if __name__ == "__main__":
    main()