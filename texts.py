"""One English text, one Uzbek text.

T("Both total {total}.", total="5 UZS") is the ordinary English string, and it remembers its
template. translate() finds the Uzbek template in uzbek.py. A text without a pair stays English,
and tests/test_checks.py fails if that ever happens.
"""
from uzbek import UZ

LANGUAGES = {"uz": "O'zbekcha", "en": "English"}


def fill(template, params, show):
    """Lists are joined with commas. A parameter can be a T itself."""
    ready = {k: ", ".join(show(x) for x in v) if isinstance(v, (list, tuple)) else show(v) if isinstance(v, str) else v for k, v in params.items()}
    return template.format(**ready)


class T(str):
    def __new__(cls, template, /, **params):
        text = super().__new__(cls, fill(template, params, str) if params else template)
        text.template, text.params = template, params
        return text

    # A copied or saved text becomes an ordinary string.
    def __reduce__(self):
        return str, (str.__str__(self),)

    def __deepcopy__(self, memo):
        return self


def translate(text, lang):
    if lang != "uz":
        return str(text)
    if isinstance(text, T) and text.params:
        # Plain parameters are names and numbers from the documents. Only T and lists are translated.
        show = lambda value: translate(value, lang) if isinstance(value, T) else value
        params = {k: [translate(x, lang) for x in v] if isinstance(v, (list, tuple)) else v for k, v in text.params.items()}
        return fill(UZ.get(text.template, text.template), params, show)
    return UZ.get(str(text), str(text))
