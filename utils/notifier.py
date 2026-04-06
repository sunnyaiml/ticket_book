import platform

from utils.logger import log_action


def notify(title, message):
    log_action(f"NOTIFICATION: {title} - {message}")
    try:
        from plyer import notification
        notification.notify(
            title=f"IRCTC Bot: {title}",
            message=message,
            timeout=5,
        )
    except Exception:
        pass


def notify_critical(title, message):
    log_action(f"CRITICAL NOTIFICATION: {title} - {message}")
    try:
        from plyer import notification
        notification.notify(
            title=f"[URGENT] IRCTC Bot: {title}",
            message=message,
            timeout=10,
        )
    except Exception:
        pass
    audio_beep()


def audio_beep():
    """Play audio alert for time-critical human actions."""
    try:
        if platform.system() == "Windows":
            import winsound
            winsound.Beep(1000, 500)
            winsound.Beep(1500, 300)
        else:
            print("\a")
    except Exception:
        pass
