"""analyzer.py - reads a .py file and extracts information using the ast module."""
import ast
import os
import re

SKIP_FOLDERS = {"__pycache__", ".git", "venv", ".venv", "env", "node_modules", "output"}
BRANCH_NODES = (ast.If, ast.For, ast.While, ast.ExceptHandler,
                ast.IfExp, ast.comprehension, ast.Assert)
NESTING_NODES = (ast.If, ast.For, ast.While, ast.Try, ast.With)


def calc_complexity(node):
    """Cyclomatic complexity = 1 + number of decision points."""
    score = 1
    for child in ast.walk(node):
        if isinstance(child, BRANCH_NODES):
            score += 1
        elif isinstance(child, ast.BoolOp):          # 'and' / 'or'
            score += len(child.values) - 1
    return score


def max_depth(node, depth=0):
    """How deeply loops/ifs are nested inside each other."""
    deepest = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, NESTING_NODES):
            deepest = max(deepest, max_depth(child, depth + 1))
        else:
            deepest = max(deepest, max_depth(child, depth))
    return deepest


def get_calls(node):
    """Names of all functions/methods called inside a node."""
    calls = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            func = child.func
            if isinstance(func, ast.Name):
                calls.add(func.id)
            elif isinstance(func, ast.Attribute):
                calls.add(func.attr)
    return calls


def count_lines(source):
    """Counts code, comment and blank lines, and finds TODO/FIXME notes."""
    total = code = comments = blank = 0
    todos = []
    for number, line in enumerate(source.splitlines(), start=1):
        total += 1
        stripped = line.strip()
        if not stripped:
            blank += 1
        elif stripped.startswith("#"):
            comments += 1
            if re.search(r"TODO|FIXME", stripped, re.IGNORECASE):
                todos.append({"line": number, "text": stripped.lstrip("# ").strip()})
        else:
            code += 1
    return {"total": total, "code": code, "comments": comments,
            "blank": blank, "todos": todos}


def find_imports(tree):
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imports.append({"name": a.name,
                                "alias": (a.asname or a.name).split(".")[0],
                                "line": node.lineno})
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.name == "*":
                    continue
                imports.append({"name": f"{node.module or ''}.{a.name}".strip("."),
                                "alias": a.asname or a.name,
                                "line": node.lineno})
    return imports


def calc_health(functions, lines, unused, dead):
    """A simple health score out of 100."""
    score = 100
    score -= 5 * sum(1 for f in functions if f["complexity"] > 10)
    score -= min(30, 3 * sum(1 for f in functions if not f["has_docstring"]))
    score -= 5 * sum(1 for f in functions if f["length"] > 50)
    score -= 5 * sum(1 for f in functions if f["depth"] > 3)
    score -= 2 * len(unused)
    score -= 3 * len(dead)
    if lines["code"] and lines["comments"] / lines["code"] < 0.05:
        score -= 5
    return max(0, score)


def analyze_file(path):
    """Analyze one Python file and return a dictionary of results."""
    # ---- file handling: read the source code safely ----
    try:
        with open(path, "r", encoding="utf-8") as f:
            source = f.read()
    except (OSError, UnicodeDecodeError) as err:
        return {"file": path, "error": f"Could not read file: {err}"}

    try:
        tree = ast.parse(source)
    except SyntaxError as err:
        return {"file": path, "error": f"Syntax error on line {err.lineno}: {err.msg}"}

    lines = count_lines(source)

    function_nodes = [n for n in ast.walk(tree)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    defined = {n.name for n in function_nodes}

    functions = []
    for n in function_nodes:
        calls = sorted(get_calls(n) & (defined - {n.name}))
        functions.append({
            "name": n.name,
            "line": n.lineno,
            "length": n.end_lineno - n.lineno + 1,
            "args": len(n.args.args),
            "complexity": calc_complexity(n),
            "depth": max_depth(n),
            "has_docstring": ast.get_docstring(n) is not None,
            "calls": calls,
        })
    functions.sort(key=lambda fn: fn["line"])

    classes = []
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            methods = sum(isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef))
                          for c in n.body)
            classes.append({"name": n.name, "line": n.lineno, "methods": methods})

    # unused imports
    used_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    imports = find_imports(tree)
    unused = [i for i in imports if i["alias"] not in used_names]

    # dead code: functions never called anywhere
    called = get_calls(tree) | used_names
    dead = [fn["name"] for fn in functions
            if fn["name"] not in called
            and not fn["name"].startswith("__")
            and fn["name"] != "main"]

    # warnings
    warnings = []
    for fn in functions:
        if fn["complexity"] > 10:
            warnings.append(f"{fn['name']}() has complexity {fn['complexity']} (too high)")
        if fn["length"] > 50:
            warnings.append(f"{fn['name']}() is {fn['length']} lines long")
        if fn["depth"] > 3:
            warnings.append(f"{fn['name']}() is nested {fn['depth']} levels deep")
    missing_docs = [fn["name"] for fn in functions if not fn["has_docstring"]]
    if missing_docs:
        warnings.append(f"{len(missing_docs)} function(s) have no docstring: "
                        + ", ".join(missing_docs))
    for i in unused:
        warnings.append(f"Unused import '{i['name']}' (line {i['line']})")
    for name in dead:
        warnings.append(f"Dead code: {name}() is never called")
    for t in lines["todos"]:
        warnings.append(f"TODO on line {t['line']}: {t['text']}")

    return {
        "file": path,
        "lines": lines,
        "functions": functions,
        "classes": classes,
        "imports": imports,
        "unused_imports": unused,
        "dead_functions": dead,
        "warnings": warnings,
        "health_score": calc_health(functions, lines, unused, dead),
    }


def scan_folder(folder):
    """Walk through a folder and analyze every .py file inside it."""
    results = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_FOLDERS]
        for name in sorted(files):
            if name.endswith(".py"):
                results.append(analyze_file(os.path.join(root, name)))
    return results