from __future__ import annotations
import io
import math
import json
import re
import datetime
import statistics
import sys
from typing import Any
from app.tools.registry import registry, Spec


def execute_codeact(code: str, timeout_seconds: float = 4.0) -> dict[str, Any]:
    """
    OpenJarvis CodeAct Primitive:
    Execute Python code in an isolated execution namespace, capturing standard output,
    evaluating expressions, and returning structured results.
    """
    clean_code = code.strip()
    if not clean_code:
        return {"success": False, "error": "No Python code provided for CodeAct."}

    # Restrict dangerous modules
    forbidden_tokens = ["import shutil", "os.system", "shutil.rmtree", "subprocess.Popen", "os.remove", "format c:"]
    for f in forbidden_tokens:
        if f in clean_code.lower():
            return {
                "success": False,
                "error": f"Security restriction: Forbidden token '{f}' in CodeAct script.",
            }

    stdout_capture = io.StringIO()
    old_stdout = sys.stdout

    allowed_modules = {"math", "json", "re", "datetime", "statistics", "random"}

    def safe_import(name, *args, **kwargs):
        root_mod = name.split(".")[0]
        if root_mod in allowed_modules:
            return __import__(name, *args, **kwargs)
        raise ImportError(f"Module '{name}' is restricted in CodeAct sandbox. Allowed modules: {sorted(list(allowed_modules))}")

    safe_globals = {
        "__builtins__": {
            "abs": abs,
            "all": all,
            "any": any,
            "bin": bin,
            "bool": bool,
            "dict": dict,
            "enumerate": enumerate,
            "filter": filter,
            "float": float,
            "hex": hex,
            "int": int,
            "isinstance": isinstance,
            "len": len,
            "list": list,
            "map": map,
            "max": max,
            "min": min,
            "oct": oct,
            "ord": ord,
            "pow": pow,
            "print": print,
            "range": range,
            "reversed": reversed,
            "round": round,
            "set": set,
            "sorted": sorted,
            "str": str,
            "sum": sum,
            "tuple": tuple,
            "zip": zip,
            "__import__": safe_import,
        },
        "math": math,
        "json": json,
        "re": re,
        "datetime": datetime,
        "statistics": statistics,
    }

    local_vars: dict[str, Any] = {}

    try:
        sys.stdout = stdout_capture
        # Check if single expression
        try:
            compiled = compile(clean_code, "<codeact>", "eval")
            eval_result = eval(compiled, safe_globals, local_vars)
            output = stdout_capture.getvalue()
            return {
                "success": True,
                "output": output.strip(),
                "result": eval_result,
            }
        except SyntaxError:
            # Multi-line statement: emulate REPL behavior by evaluating the final line if it's an expression
            lines = [l for l in clean_code.splitlines() if l.strip() and not l.strip().startswith("#")]
            eval_result = None
            evaluated_last = False

            if len(lines) > 1:
                try:
                    preamble = "\n".join(lines[:-1])
                    last_line = lines[-1].strip()
                    exec(compile(preamble, "<codeact>", "exec"), safe_globals, local_vars)
                    try:
                        eval_result = eval(compile(last_line, "<codeact>", "eval"), safe_globals, local_vars)
                        evaluated_last = True
                    except SyntaxError:
                        exec(compile(last_line, "<codeact>", "exec"), safe_globals, local_vars)
                except Exception:
                    exec(compile(clean_code, "<codeact>", "exec"), safe_globals, local_vars)
            else:
                exec(compile(clean_code, "<codeact>", "exec"), safe_globals, local_vars)

            output = stdout_capture.getvalue()
            # Return evaluated last expression, or last assigned variable, or output
            last_res = eval_result if evaluated_last else None
            if last_res is None and local_vars:
                # pick last defined variable not starting with _
                for k, v in reversed(list(local_vars.items())):
                    if not k.startswith("_"):
                        last_res = v
                        break

            return {
                "success": True,
                "output": output.strip(),
                "result": last_res if last_res is not None else output.strip(),
            }
    except Exception as e:
        return {
            "success": False,
            "output": stdout_capture.getvalue().strip(),
            "error": f"{type(e).__name__}: {str(e)}",
        }
    finally:
        sys.stdout = old_stdout


def register_codeact_tools():
    """Register jarvis.codeact.run into the central tool registry."""
    registry.add(
        Spec(
            name="jarvis.codeact.run",
            description="Execute Python code in an isolated OpenJarvis CodeAct sandbox to compute math, parse data, transform text, or evaluate logic in 1 step.",
            source="jarvis",
            risk="read",
            schema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "The Python code snippet to execute. Can be an expression or multi-line script.",
                    }
                },
                "required": ["code"],
            },
            handler=lambda code, **kwargs: execute_codeact(code=code),
        )
    )
