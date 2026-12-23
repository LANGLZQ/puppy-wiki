"""文档/代码库理解（v1.3 新增，助手五C组独立模块）。

对标 Understand Anything / Aider repo-map / Repomix / Sourcegraph
（只学机制，自写实现）：目录扫描（忽略 .git/__pycache__/node_modules
等、大小上限、二进制跳过）、结构大纲（Python 用 ast 抽类/函数/导入，
Markdown 抽标题层级，其他语言正则抽定义）、关键概念抽取（词频+
标题/定义名加权）、问答式检索定位原文出处（文件:行号+上下文）、
阅读路线生成（入口文件优先→被引用多→大纲顺序）、依赖关系（import 边）。
诚实标注：无大模型时是结构化抽取+检索定位，不生成自然语言讲解，
不冒充"读懂了语义"。
用法: python -m wikicore.understand --help
"""
from __future__ import annotations
import argparse, ast, json, os, re, sys
from collections import Counter, defaultdict
from pathlib import Path

IGNORE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build", ".idea", ".vscode", "target", ".ua"}
TEXT_EXT = {".py", ".md", ".txt", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs", ".c", ".h", ".cpp", ".cs", ".rb", ".php", ".sh", ".json", ".toml", ".yaml", ".yml", ".html", ".css"}
MAX_FILE = 512 * 1024
ENTRY_HINTS = ("main", "index", "app", "cli", "__main__", "readme")
STOP = set("the a an and or of to in is are for with on as by at from this that it be not".split())


def scan(root, max_files=2000):
    root = Path(root)
    if not root.exists():
        raise ValueError(f"路径不存在：{root}")
    files, skipped = [], 0
    paths = [root] if root.is_file() else sorted(root.rglob("*"))
    for p in paths:
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        if not p.is_file():
            continue
        if p.suffix.lower() not in TEXT_EXT or p.stat().st_size > MAX_FILE:
            skipped += 1; continue
        try:
            text = p.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            skipped += 1; continue
        rel = str(p.relative_to(root)) if root.is_dir() else p.name
        files.append({"path": rel, "abs": str(p), "ext": p.suffix.lower(),
                      "lines": text.count("\n") + 1, "chars": len(text), "text": text})
        if len(files) >= max_files:
            break
    return {"root": str(root), "files": files, "skipped": skipped,
            "truncated": len(files) >= max_files}


def outline_file(f):
    """单文件大纲：定义/标题/导入，带行号。"""
    text, ext = f["text"], f["ext"]
    items, imports = [], []
    if ext == ".py":
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            return {"path": f["path"], "items": [{"kind": "error", "name": f"语法错误:{e.msg}", "line": e.lineno or 0}], "imports": []}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                items.append({"kind": "function", "name": node.name, "line": node.lineno,
                              "doc": (ast.get_docstring(node) or "").split("\n")[0][:80]})
            elif isinstance(node, ast.ClassDef):
                items.append({"kind": "class", "name": node.name, "line": node.lineno,
                              "doc": (ast.get_docstring(node) or "").split("\n")[0][:80]})
            elif isinstance(node, ast.Import):
                imports += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    elif ext in (".md", ".txt"):
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^(#{1,6})\s+(.+)", line)
            if m:
                items.append({"kind": "heading", "name": m.group(2).strip(), "line": i, "level": len(m.group(1))})
    else:  # 其他语言：正则抽常见定义（诚实：启发式，非完整解析）
        pats = [(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)", "function"),
                (r"^\s*(?:export\s+)?class\s+(\w+)", "class"),
                (r"^\s*func\s+(?:\([^)]*\)\s*)?(\w+)", "function"),
                (r"^\s*(?:pub\s+)?fn\s+(\w+)", "function"),
                (r"^\s*def\s+(\w+)", "function")]
        for i, line in enumerate(text.splitlines(), 1):
            for pat, kind in pats:
                m = re.match(pat, line)
                if m:
                    items.append({"kind": kind, "name": m.group(1), "line": i}); break
            m = re.match(r"^\s*(?:import|from|require\(|use)\s+['\"]?([\w\./\-]+)", line)
            if m:
                imports.append(m.group(1))
    items.sort(key=lambda x: x["line"])
    return {"path": f["path"], "items": items, "imports": sorted(set(imports))}


def outline(scan_res):
    return [outline_file(f) for f in scan_res["files"]]


def concepts(scan_res, top=20):
    """关键概念：标题/定义名加权 + 正文词频（中英），去停用词。"""
    score = Counter(); where = defaultdict(set)
    for f in scan_res["files"]:
        o = outline_file(f)
        for it in o["items"]:
            for w in re.findall(r"[A-Za-z][A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{2,6}", it["name"]):
                score[w.lower()] += 5; where[w.lower()].add(f["path"])
        for w in re.findall(r"[A-Za-z][A-Za-z0-9_]{2,}", f["text"].lower()):
            if w not in STOP:
                score[w] += 1; where[w].add(f["path"])
        for run in re.findall(r"[\u4e00-\u9fff]{2,}", f["text"]):
            for i in range(len(run) - 1):
                bg = run[i:i + 2]; score[bg] += 0.5; where[bg].add(f["path"])
    return [{"concept": w, "score": round(s, 1), "files": sorted(where[w])[:5]}
            for w, s in score.most_common(top)]


def ask(scan_res, question, limit=5, context=2):
    """问答式检索：按问题词打分定位原文出处（文件:行+上下文），不编造答案。"""
    qtoks = set(re.findall(r"[a-z0-9_]{2,}", question.lower()))
    for run in re.findall(r"[\u4e00-\u9fff]+", question):
        qtoks.update(run[i:i + 2] for i in range(len(run) - 1))
    qtoks -= STOP
    if not qtoks:
        return {"question": question, "hits": [], "note": "问题里没有可检索的关键词"}
    hits = []
    for f in scan_res["files"]:
        lines = f["text"].splitlines()
        for i, line in enumerate(lines, 1):
            low = line.lower()
            matched = [t for t in qtoks if t in low]
            if not matched:
                continue
            s = len(matched) + (2 if re.match(r"\s*(def |class |#{1,6} |function )", line) else 0)
            lo, hi = max(0, i - 1 - context), min(len(lines), i + context)
            hits.append({"path": f["path"], "line": i, "score": s, "matched": sorted(matched),
                         "snippet": "\n".join(lines[lo:hi])})
    hits.sort(key=lambda h: (-h["score"], h["path"], h["line"]))
    # 同文件相邻行去重，只留每文件最强 2 处
    kept, per = [], Counter()
    for h in hits:
        if per[h["path"]] >= 2:
            continue
        kept.append(h); per[h["path"]] += 1
        if len(kept) >= limit:
            break
    return {"question": question, "hits": kept,
            "note": "抽取式定位：以下是原文出处，请据此阅读；无大模型时不生成讲解、不编造" if kept else "未找到相关原文（不编造答案）"}


def dependencies(scan_res):
    """import 边：内部模块（能对应到扫描内文件）与外部依赖分开。"""
    stems = {Path(f["path"]).stem: f["path"] for f in scan_res["files"]}
    edges, external = [], Counter()
    for f in scan_res["files"]:
        for imp in outline_file(f)["imports"]:
            head = imp.split(".")[0].split("/")[0]
            if head in stems and stems[head] != f["path"]:
                edges.append({"from": f["path"], "to": stems[head], "via": imp})
            elif head not in stems:
                external[head] += 1
    return {"edges": edges, "external": dict(external.most_common())}


def reading_route(scan_res, limit=15):
    """阅读路线：README/入口优先，其次被内部引用多、定义多的大文件。"""
    dep = dependencies(scan_res)
    inbound = Counter(e["to"] for e in dep["edges"])
    scored = []
    for f in scan_res["files"]:
        stem = Path(f["path"]).stem.lower()
        s, why = 0, []
        if "readme" in stem: s += 100; why.append("说明文档先看")
        if any(h in stem for h in ENTRY_HINTS): s += 50; why.append("疑似入口")
        if inbound[f["path"]]: s += inbound[f["path"]] * 10; why.append(f"被 {inbound[f['path']]} 处引用")
        n_def = len(outline_file(f)["items"])
        s += min(n_def, 20); 
        if n_def: why.append(f"{n_def} 个定义/标题")
        scored.append({"path": f["path"], "score": s, "why": "；".join(why) or "普通文件", "lines": f["lines"]})
    scored.sort(key=lambda x: (-x["score"], x["path"]))
    return scored[:limit]


def summarize(root):
    s = scan(root)
    by_ext = Counter(f["ext"] for f in s["files"])
    return {"root": s["root"], "files": len(s["files"]), "skipped": s["skipped"],
            "truncated": s["truncated"], "total_lines": sum(f["lines"] for f in s["files"]),
            "by_ext": dict(by_ext), "concepts": concepts(s, 10),
            "route": reading_route(s, 10), "dependencies": dependencies(s)}


def launch_gui():
    import tkinter as tk
    from tkinter import filedialog, ttk
    root = tk.Tk(); root.title("小狗知识库 · 理解任意代码/文档"); root.geometry("760x520")
    top = ttk.Frame(root, padding=8); top.pack(fill="x")
    path = ttk.Entry(top); path.pack(side="left", fill="x", expand=True)
    out = tk.Text(root, wrap="word"); out.pack(fill="both", expand=True, padx=8, pady=8)
    def show(s): out.delete("1.0", "end"); out.insert("end", s)
    def pick(): path.delete(0, "end"); path.insert(0, filedialog.askdirectory() or "")
    def run(fn):
        try: show(fn(scan(path.get().strip())))
        except Exception as e: show(f"错误：{e}")
    ttk.Button(top, text="选目录", command=pick).pack(side="left", padx=4)
    ttk.Button(top, text="概览+路线", command=lambda: run(lambda s: json.dumps(
        {"files": len(s["files"]), "concepts": concepts(s, 10), "route": reading_route(s)}, ensure_ascii=False, indent=1))).pack(side="left")
    ttk.Button(top, text="大纲", command=lambda: run(lambda s: "\n".join(
        f"{o['path']}: " + ", ".join(f"{i['name']}@{i['line']}" for i in o["items"][:12]) for o in outline(s)))).pack(side="left", padx=4)
    show("选一个目录：扫描→大纲/关键概念/阅读路线。抽取式理解，无大模型不冒充语义讲解。")
    root.mainloop()


def main(argv=None):
    p = argparse.ArgumentParser(prog="wikicore.understand", description="理解任意代码/文档（结构抽取+出处定位）")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, help_ in [("scan", "概览"), ("outline", "结构大纲"), ("concepts", "关键概念"), ("route", "阅读路线"), ("deps", "依赖关系")]:
        sp = sub.add_parser(name, help=help_); sp.add_argument("path")
    a = sub.add_parser("ask", help="问答式检索定位原文"); a.add_argument("path"); a.add_argument("question"); a.add_argument("--limit", type=int, default=5)
    sub.add_parser("gui", help="图形界面")
    args = p.parse_args(argv)
    try:
        if args.cmd == "gui": launch_gui(); return 0
        s = scan(args.path)
        if args.cmd == "scan": print(json.dumps(summarize(args.path), ensure_ascii=False, indent=1))
        elif args.cmd == "outline":
            for o in outline(s):
                print(o["path"])
                for i in o["items"]: print(f"  {i['line']:>5} [{i['kind']}] {i['name']}" + (f" — {i['doc']}" if i.get("doc") else ""))
                if o["imports"]: print(f"  导入: {', '.join(o['imports'])}")
        elif args.cmd == "concepts":
            for c in concepts(s): print(f"{c['concept']}  分={c['score']}  {', '.join(c['files'])}")
        elif args.cmd == "route":
            for i, r in enumerate(reading_route(s), 1): print(f"{i}. {r['path']}（{r['lines']}行）— {r['why']}")
        elif args.cmd == "deps":
            d = dependencies(s)
            for e in d["edges"]: print(f"{e['from']} -> {e['to']}（{e['via']}）")
            print("外部依赖:", ", ".join(d["external"]) or "无")
        elif args.cmd == "ask":
            res = ask(s, args.question, args.limit); print(res["note"])
            for h in res["hits"]: print(f"\n{h['path']}:{h['line']} 命中{','.join(h['matched'])}\n{h['snippet']}")
    except (ValueError, OSError) as e:
        print(f"错误：{e}", file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
