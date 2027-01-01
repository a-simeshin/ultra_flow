
# Appended only to the throwaway plugin. Record the callback input without history or credentials.
import json
import os

_original = globals()["dispatch"]


def dispatch(name, payload):
    with open(os.environ["UF_SPY_LOG"], "a", encoding="utf-8") as log:
        print(json.dumps(payload), file=log)
    return _original(name, payload)
