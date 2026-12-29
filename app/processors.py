"""Mock card processors. No real network calls and no card data."""
import random
import time


class Unavailable(Exception):
    """Connection refused: the processor never received the request."""


class Timeout(Exception):
    """Request sent, no answer: the outcome is unknown."""


def authorise(payment, mode):
    if mode == "down":
        raise Unavailable()
    if mode == "timeout":
        time.sleep(2)
        raise Timeout()
    time.sleep(random.uniform(0.05, 0.2))
    return "declined" if random.random() < 0.03 else "approved"
