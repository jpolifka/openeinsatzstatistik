"""Fehlertexte an Benutzer nur aus bekannten, festen Texten weitergeben (nie die Ausnahme selbst)."""


def known(error, allowed, default):
    """Der feste Text aus `allowed`, der dem Text der Ausnahme entspricht, sonst `default`."""
    text = str(error)
    for message in allowed:
        if text == message:
            return message
    return default
