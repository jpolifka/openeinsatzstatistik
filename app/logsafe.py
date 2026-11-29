"""Werte für Logzeilen entschärfen (Log-Injection): Zeilenumbrüche aus Nutzereingaben entfernen."""


def clean(value):
    return str(value).replace("\r", "").replace("\n", "")
