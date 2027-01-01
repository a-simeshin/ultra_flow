"""Check whole test bodies selected by added or modified lines."""

import ast
import re

from ultra_flow.scan import PYTHON, tokens, treesitter

SUFFIXES = (*PYTHON, ".java", ".ts", ".tsx")
VERBS = {
    "accept", "add", "allow", "apply", "block", "build", "calculate", "call", "cancel", "change",
    "check", "clear", "close", "compare", "compute", "contain", "convert", "count", "create",
    "decode", "delete", "detect", "disable", "emit", "enable", "encode", "ensure", "equal",
    "exclude", "expect", "fail", "filter", "find", "format", "generate", "get", "give", "handle",
    "have", "ignore", "include", "insert", "is", "keep", "list", "load", "log", "make", "map",
    "match", "merge", "open", "parse", "pass", "preserve", "prevent", "print", "process", "produce",
    "raise", "read", "receive", "record", "reject", "remove", "render", "replace", "report",
    "reset", "resolve", "respond", "restore", "return", "run", "save", "select", "send", "set",
    "should", "show", "skip", "sort", "start", "stop", "store", "support", "throw", "track",
    "update", "use", "validate", "verify", "write",
}
SETUP = "avoid setup and teardown"
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _rules(name, length, count, slow):
    first = re.split(r"[_\s-]|(?<=[a-z])(?=[A-Z])", name)[0].lower()
    forms = {first, first.removesuffix("s"), first.removesuffix("es")}
    if first.endswith("ies"):
        forms.add(first[:-3] + "y")
    if forms.isdisjoint(VERBS):
        yield "start the test name with a verb"
    if length >= 12:
        yield f"keep the body under 12 lines (found {length})"
    if not slow and count != 1:
        yield f"expected one assertion (found {count})"


def _autouse(decorator):
    return (isinstance(decorator, ast.Call)
            and ast.unparse(decorator.func) in ("fixture", "pytest.fixture")
            and any(k.arg == "autouse" and isinstance(k.value, ast.Constant) and k.value.value
                    for k in decorator.keywords))


def _body(nodes):
    for child in nodes:
        if not isinstance(child, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            yield child
            yield from _body(ast.iter_child_nodes(child))


def _python(text, changed, slow):
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        yield exc.lineno or 1, exc.msg
        return
    constants = {target.id for stmt in tree.body if isinstance(stmt, (ast.Assign, ast.AnnAssign))
                 for target in (stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target])
                 if isinstance(target, ast.Name) and target.id.isupper()}
    for fn in ast.walk(tree):
        if not isinstance(fn, FUNCTIONS):
            continue
        start = fn.decorator_list[0].lineno if fn.decorator_list else fn.lineno
        if changed.isdisjoint(range(start, fn.end_lineno + 1)):
            continue
        if fn.name in {"setUp", "tearDown", "setup_method", "teardown_method"} or any(
            _autouse(d) for d in fn.decorator_list
        ):
            yield fn.lineno, SETUP
        if not fn.name.startswith("test_"):
            continue
        count = 0
        body = list(_body(fn.body))
        local = {n.id for n in body if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        local.update(arg.arg for arg in ast.walk(fn.args) if isinstance(arg, ast.arg))
        shared = constants - local
        for node in body:
            if isinstance(node, ast.Assert):
                count += 1
                if node.msg is None or isinstance(node.msg, ast.Constant) and not node.msg.value:
                    yield node.lineno, "supply an assertion message"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                receiver = node.func.value
                if isinstance(receiver, ast.Name) and (
                    receiver.id == "self" and node.func.attr.startswith("assert")
                    or receiver.id == "pytest" and node.func.attr == "raises"
                ):
                    count += 1
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in shared:
                yield node.lineno, f"avoid shared constant {node.id}"
        length = fn.end_lineno - fn.body[0].lineno + 1
        for reason in _rules(fn.name[5:], length, count, slow):
            yield fn.lineno, reason


def _blocks(root, java, constants):
    stack = [root]
    while stack:
        node = stack.pop()
        field = node.child_by_field_name
        if node.type == "variable_declarator":
            parent = node.parent
            if (parent.type == "field_declaration" and b"final" in parent.text.split()
                    or parent.type == "lexical_declaration" and parent.parent.type == "program"
                    and parent.children[0].type == "const"):
                name = field("name").text.decode()
                if name.isupper():
                    constants.add(name)
        elif java and node.type == "method_declaration":
            annotations = {a.child_by_field_name("name").text.split(b".")[-1]
                           for m in node.named_children if m.type == "modifiers"
                           for a in m.named_children if a.type in ("annotation", "marker_annotation")}
            if annotations & {b"BeforeEach", b"AfterEach"}:
                yield node, None, None
            elif b"Test" in annotations and field("body"):
                name = re.sub(r"^test(?:_|(?=[A-Z]))", "", field("name").text.decode())
                yield node, name, field("body")
            continue
        elif not java and node.type == "call_expression":
            call = field("function").text
            if call in (b"beforeEach", b"afterEach"):
                yield node, None, None
                continue
            if call in (b"it", b"test"):
                args = [a for a in field("arguments").named_children if not a.is_extra]
                if len(args) >= 2 and args[1].type in ("arrow_function", "function_expression"):
                    yield node, args[0].text.decode().strip("`'\""), args[1].child_by_field_name("body")
                continue
        stack.extend(reversed(node.named_children))


def _tree(path, text, changed, slow):
    java = path.suffix == ".java"
    root = next(treesitter.nodes(text.encode(), path.suffix, {"program"}))
    constants = set()
    blocks = list(_blocks(root, java, constants))
    patterns = ["assert*("] if java else ["expect(", "assert*("]
    rules = [{"group": "assertion", "id": p, "pattern": p, "in": "code"} for p in patterns]
    rules.extend({"group": "constant", "id": c, "pattern": c, "in": "code"} for c in constants)
    for node, name, body in blocks:
        start = node.start_point[0] + 1
        if changed.isdisjoint(range(start, node.end_point[0] + 2)):
            continue
        if name is None:
            yield start, SETUP
            continue
        statements = [c for c in body.named_children if not c.is_extra]
        if body.type not in ("block", "statement_block"):
            statements = [body]
        length = statements[-1].end_point[0] - statements[0].start_point[0] + 1 if statements else 0
        source = body.text.decode()
        hits = tokens.find(path, source, range(1, source.count("\n") + 2), rules)
        for hit in hits:
            if hit.group == "constant":
                yield body.start_point[0] + hit.line, f"avoid shared constant {hit.id}"
        count = sum(hit.group == "assertion" for hit in hits)
        for reason in _rules(name, length, count, slow):
            yield start, reason


def find(path, text, lines):
    changed = set(lines) if lines is not None else set(range(1, text.count("\n") + 2))
    slow = "slow" in path.parts[:-1]
    if path.suffix in PYTHON:
        yield from _python(text, changed, slow)
    else:
        yield from _tree(path, text, changed, slow)
