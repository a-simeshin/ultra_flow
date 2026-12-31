"""Module
documentation."""
# standalone
class Example:
    "Class"
    def method(self):
        "Method"
        return 1  # trailing

async def run():
    "Async"
    def inner():
        "Nested"
        return 2
    """Bare
    string"""
    return inner
