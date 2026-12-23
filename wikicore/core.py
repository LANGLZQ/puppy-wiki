"""小狗知识库核心：本地 Markdown 文档 + 双链 + 白板便签 + 简单数据库表。

纯标准库，数据默认存 ~/.puppy-wiki/wiki.json，原子写（临时文件 + os.replace）。
只学同类软件思路（见 RESEARCH.md），代码全部自己写。
"""
import difflib, html, json, math, os, re, time, uuid, zipfile
from collections import Counter
from pathlib import Path

VERSION = "1.2.0"
HISTORY_LIMIT = 20  # 每篇文档保留的历史快照上限，超限丢最旧

def default_data_dir():
    return Path.home() / ".puppy-wiki"

def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")

def _id(prefix):
    return prefix + uuid.uuid4().hex[:10]

_LINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")
_WORD_RE = re.compile(r"[a-z0-9]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]+")

def parse_links(content):
    """解析 [[标题]] 双向链接，返回去重保序的标题列表。"""
    seen, out = set(), []
    for m in _LINK_RE.finditer(content or ""):
        t = m.group(1).strip()
        if t and t not in seen:
            seen.add(t); out.append(t)
    return out

def tokenize(text):
    """英文词 + 中文 bigram（单字时保留单字），供全文搜索倒排打分。"""
    text = (text or "").lower()
    toks = _WORD_RE.findall(text)
    for run in _CJK_RE.findall(text):
        if len(run) == 1:
            toks.append(run)
        else:
            toks.extend(run[i:i+2] for i in range(len(run) - 1))
    return toks

BUILTIN_TEMPLATES = {
    "每日笔记": {"folder": "日记", "tags": ["日记"],
                "content": "# {{title}}\n\n日期：{{date}}\n\n## 今天做了什么\n- \n\n## 想法\n\n## 明日计划\n- \n"},
    "会议纪要": {"folder": "工作", "tags": ["会议"],
                "content": "# {{title}}\n\n时间：{{datetime}}\n参会：\n\n## 议题\n\n## 结论\n- \n\n## 待办\n- [ ] \n"},
    "读书笔记": {"folder": "学习", "tags": ["读书"],
                "content": "# {{title}}\n\n作者：\n开始：{{date}}\n评分：\n\n## 摘录\n\n## 我的想法\n\n## 相关链接\n"},
    "项目计划": {"folder": "工作", "tags": ["项目"],
                "content": "# {{title}}\n\n创建：{{date}}\n\n## 目标\n\n## 里程碑\n- [ ] \n\n## 风险\n\n## 相关文档\n"},
}

def render_template_text(text, title):
    """模板变量替换：{{title}} {{date}} {{time}} {{datetime}}；未知变量原样保留，不做表达式求值。"""
    values = {"title": title, "date": time.strftime("%Y-%m-%d"),
              "time": time.strftime("%H:%M"), "datetime": _now()}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), text or "")


def _inline_html(text, title_to_file):
    """行内 Markdown→HTML。先整体转义防 XSS，再叠加格式；链接仅放行 http/https/mailto。"""
    text = html.escape(text)
    codes = []
    def stash(m):
        codes.append(m.group(1)); return f"\x00{len(codes)-1}\x00"
    text = re.sub(r"`([^`]+)`", stash, text)
    def wiki(m):
        title = html.unescape(m.group(1)).strip()
        target = title_to_file.get(title)
        label = html.escape(title)
        return (f'<a href="{html.escape(target, quote=True)}">{label}</a>' if target
                else f'<span class="broken" title="尚未创建的文档">{label}</span>')
    text = re.sub(r"\[\[([^\[\]]+)\]\]", wiki, text)
    def md_link(m):
        label, url = m.group(1), html.unescape(m.group(2)).strip()
        if re.match(r"^(https?://|mailto:)", url, re.I):
            return f'<a href="{html.escape(url, quote=True)}" rel="noopener noreferrer">{label}</a>'
        return label  # javascript: 等危险协议只留文字
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", md_link, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", text)
    return text

def markdown_to_html(content, title_to_file=None):
    """Markdown 子集→HTML：标题/段落/列表/引用/代码块/分隔线/粗斜体/行内代码/双链/外链。"""
    title_to_file = title_to_file or {}
    out, lines, i = [], (content or "").splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{_inline_html(m.group(2), title_to_file)}</h{lvl}>"); i += 1; continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>"); i += 1; continue
        if re.match(r"^\s*[-*+]\s+", line) or re.match(r"^\s*\d+[.)]\s+", line):
            ordered = bool(re.match(r"^\s*\d+[.)]\s+", line))
            items = []
            pat = r"^\s*\d+[.)]\s+(.*)$" if ordered else r"^\s*[-*+]\s+(.*)$"
            while i < len(lines) and re.match(pat, lines[i]):
                items.append(re.match(pat, lines[i]).group(1)); i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(
                f"<li>{_inline_html(it, title_to_file)}</li>" for it in items) + f"</{tag}>")
            continue
        if line.lstrip().startswith(">"):
            buf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(lines[i].lstrip()[1:].strip()); i += 1
            out.append("<blockquote>" + _inline_html(" ".join(buf), title_to_file) + "</blockquote>")
            continue
        if not line.strip():
            i += 1; continue
        buf = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{1,6}\s|\s*[-*+]\s|\s*\d+[.)]\s|>|```)", lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append("<p>" + _inline_html(" ".join(buf), title_to_file) + "</p>")
    return "\n".join(out)

_HTML_CSS = ("body{font-family:system-ui,'Microsoft YaHei',sans-serif;max-width:760px;"
             "margin:2em auto;padding:0 1em;line-height:1.7;color:#22302a;background:#f6f8f7}"
             "a{color:#237a52}.broken{color:#c0392b;border-bottom:1px dashed #c0392b}"
             "code{background:#e8efeb;padding:0 .3em}pre{background:#eef3f0;padding:1em;overflow:auto}"
             ".meta{color:#6b7a72;font-size:.9em}blockquote{border-left:3px solid #2e9e6b;"
             "margin-left:0;padding-left:1em;color:#44554c}"
             "@media(prefers-color-scheme:dark){body{background:#17201b;color:#e4ede7}"
             "a{color:#5fce96}pre{background:#22302a}.meta{color:#9db3a7}}")

class WikiStore:
    def __init__(self, data_dir=None):
        self.data_dir = Path(data_dir) if data_dir else default_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "wiki.json"
        self.data = {"docs": {}, "boards": {}, "tables": {}, "templates": {}, "trash": {}}
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                for k in self.data:
                    if isinstance(loaded.get(k), dict):
                        self.data[k] = loaded[k]
            except (ValueError, OSError):
                pass  # 损坏文件不崩溃，从空库开始（原文件保留不覆盖直到下次保存）

    def save(self):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)  # 原子写

    # ---------- 文档 ----------
    def add_doc(self, title, content="", folder="", tags=None):
        title = (title or "").strip()
        if not title:
            raise ValueError("标题不能为空")
        doc = {"id": _id("doc_"), "title": title, "content": content or "",
               "folder": (folder or "").strip(),
               "tags": list(dict.fromkeys(t.strip() for t in (tags or []) if t and t.strip())),
               "created": _now(), "updated": _now(), "rev": 1, "history": [], "pinned": False}
        self.data["docs"][doc["id"]] = doc
        self.save()
        return doc

    def get_doc(self, doc_id):
        doc = self.data["docs"].get(doc_id)
        if doc is None:  # 也允许按标题找
            for d in self.data["docs"].values():
                if d["title"] == doc_id:
                    return d
            raise KeyError(f"文档不存在: {doc_id}")
        return doc

    @staticmethod
    def _snapshot(doc):
        """把文档当前状态存为一版历史快照（改动前调用），超限丢最旧。"""
        doc.setdefault("history", []); doc.setdefault("rev", 1)
        doc["history"].append({"rev": doc["rev"], "saved_at": _now(),
                                "title": doc["title"], "content": doc["content"],
                                "folder": doc.get("folder", ""), "tags": list(doc.get("tags", []))})
        del doc["history"][:-HISTORY_LIMIT]
        doc["rev"] += 1

    def update_doc(self, doc_id, title=None, content=None, folder=None, tags=None):
        doc = self.get_doc(doc_id)
        new = {"title": doc["title"], "content": doc["content"],
               "folder": doc.get("folder", ""), "tags": list(doc.get("tags", []))}
        if title is not None:
            if not title.strip():
                raise ValueError("标题不能为空")
            new["title"] = title.strip()
        if content is not None:
            new["content"] = content
        if folder is not None:
            new["folder"] = folder.strip()
        if tags is not None:
            new["tags"] = list(dict.fromkeys(t.strip() for t in tags if t and t.strip()))
        if new == {k: doc.get(k, "" if k != "tags" else []) for k in new}:
            return doc  # 无实际改动不产生历史版本
        self._snapshot(doc)
        doc.update(new)
        doc["updated"] = _now()
        self.save()
        return doc

    # ---------- 版本历史（学 MediaWiki 修订历史 / Kite·Joplin 版本恢复） ----------
    def history(self, doc_id):
        """返回快照列表（新→旧），每项含 rev/saved_at/title/字数，不含正文全文预览外字段照常。"""
        doc = self.get_doc(doc_id)
        return list(reversed(doc.get("history", [])))

    def restore(self, doc_id, rev):
        """恢复到某历史版本；恢复前先把当前状态存快照，恢复本身也可撤销。"""
        doc = self.get_doc(doc_id)
        snap = next((h for h in doc.get("history", []) if h["rev"] == int(rev)), None)
        if snap is None:
            raise KeyError(f"历史版本不存在: rev={rev}")
        self._snapshot(doc)
        doc.update({"title": snap["title"], "content": snap["content"],
                    "folder": snap.get("folder", ""), "tags": list(snap.get("tags", []))})
        doc["updated"] = _now()
        self.save()
        return doc

    def diff(self, doc_id, rev):
        """某历史版本正文与当前正文的 unified diff 文本（无差异返回空串）。"""
        doc = self.get_doc(doc_id)
        snap = next((h for h in doc.get("history", []) if h["rev"] == int(rev)), None)
        if snap is None:
            raise KeyError(f"历史版本不存在: rev={rev}")
        return "\n".join(difflib.unified_diff(
            snap["content"].splitlines(), doc["content"].splitlines(),
            fromfile=f"rev{snap['rev']} {snap['saved_at']}", tofile="当前", lineterm=""))

    def delete_doc(self, doc_id):
        """删除进回收站（学 Joplin/Obsidian trash），不直接销毁，可恢复。"""
        doc = self.get_doc(doc_id)
        del self.data["docs"][doc["id"]]
        doc = dict(doc); doc["deleted_at"] = _now()
        self.data.setdefault("trash", {})[doc["id"]] = doc
        self.save()
        return doc

    def list_trash(self):
        return sorted(self.data.get("trash", {}).values(),
                      key=lambda d: d.get("deleted_at", ""), reverse=True)

    def _get_trash(self, doc_id):
        doc = self.data.get("trash", {}).get(doc_id)
        if doc is None:
            doc = next((d for d in self.data.get("trash", {}).values()
                        if d["title"] == doc_id), None)
        if doc is None:
            raise KeyError(f"回收站无此文档: {doc_id}")
        return doc

    def restore_trash(self, doc_id):
        doc = self._get_trash(doc_id)
        if doc["id"] in self.data["docs"]:
            raise ValueError("同 id 文档已存在，无法恢复")
        del self.data["trash"][doc["id"]]
        doc.pop("deleted_at", None); doc["updated"] = _now()
        self.data["docs"][doc["id"]] = doc
        self.save(); return doc

    def purge_trash(self, doc_id):
        """彻底删除回收站中一篇（不可恢复，CLI 需显式调用）。"""
        doc = self._get_trash(doc_id)
        del self.data["trash"][doc["id"]]; self.save(); return doc

    def empty_trash(self):
        n = len(self.data.get("trash", {})); self.data["trash"] = {}
        self.save(); return n

    def set_pinned(self, doc_id, pinned=True):
        doc = self.get_doc(doc_id); doc["pinned"] = bool(pinned); self.save(); return doc

    def duplicate_doc(self, doc_id, title=None):
        src = self.get_doc(doc_id)
        return self.add_doc(title or (src["title"] + "（副本）"), src["content"],
                            src.get("folder", ""), list(src.get("tags", [])))

    def recent(self, limit=10):
        docs = sorted(self.data["docs"].values(), key=lambda d: d["updated"], reverse=True)
        return docs[:max(1, int(limit))]

    def graph(self, center=None, depth=1):
        """双链图谱数据（学 Obsidian/Logseq graph）：节点+边；center 时只取 depth 跳邻居。"""
        titles = {d["title"]: d for d in self.data["docs"].values()}
        edges, adj = [], {t: set() for t in titles}
        for d in self.data["docs"].values():
            for target in parse_links(d["content"]):
                if target in titles and target != d["title"]:
                    edges.append({"from": d["title"], "to": target})
                    adj[d["title"]].add(target); adj[target].add(d["title"])
        keep = set(titles)
        if center is not None:
            c = self.get_doc(center)["title"]; keep, frontier = {c}, {c}
            for _ in range(max(0, int(depth))):
                frontier = {n for f in frontier for n in adj.get(f, ())} - keep
                keep |= frontier
            edges = [e for e in edges if e["from"] in keep and e["to"] in keep]
        nodes = [{"title": t, "folder": titles[t].get("folder", ""),
                  "tags": list(titles[t].get("tags", [])),
                  "pinned": bool(titles[t].get("pinned")),
                  "degree": len(adj[t])} for t in sorted(keep)]
        return {"nodes": nodes, "edges": edges}

    def list_docs(self, folder=None, tag=None):
        docs = list(self.data["docs"].values())
        if folder is not None:
            docs = [d for d in docs if d["folder"] == folder]
        if tag is not None:
            docs = [d for d in docs if tag in d["tags"]]
        return sorted(docs, key=lambda d: (bool(d.get("pinned")), d["updated"]), reverse=True)

    def folders(self):
        return sorted({d["folder"] for d in self.data["docs"].values() if d["folder"]})

    def tags(self):
        c = Counter(t for d in self.data["docs"].values() for t in d["tags"])
        return sorted(c.items())

    # ---------- 全文搜索（BM25 简化版 + 操作符，学 Obsidian 搜索相关性/筛选） ----------
    @staticmethod
    def parse_query(query):
        """解析搜索操作符：tag:标签 folder:文件夹 title:标题词 -排除词 "精确短语" 其余为关键词。"""
        query = query or ""
        phrases = re.findall(r'"([^"]+)"', query)
        query = re.sub(r'"[^"]+"', " ", query)
        filters, exclude, terms = {}, [], []
        for tok in query.split():
            m = re.match(r"^(tag|folder|title):(.+)$", tok)
            if m:
                filters[m.group(1)] = m.group(2)
            elif tok.startswith("-") and len(tok) > 1:
                exclude.append(tok[1:].lower())
            else:
                terms.append(tok)
        return {"terms": " ".join(terms), "phrases": phrases,
                "filters": filters, "exclude": exclude}

    @staticmethod
    def _snippet(doc, needles):
        lines = [ln.strip() for ln in doc["content"].splitlines() if ln.strip()]
        for ln in lines:
            if any(n and n.lower() in ln.lower() for n in needles):
                return ln[:120]
        return (lines[0][:120] if lines else "")

    def search(self, query, limit=20):
        parsed = self.parse_query(query)
        q_toks = tokenize(parsed["terms"]) + tokenize(" ".join(parsed["phrases"]))
        docs = list(self.data["docs"].values())
        f = parsed["filters"]
        if "tag" in f:
            docs = [d for d in docs if f["tag"] in d.get("tags", [])]
        if "folder" in f:
            docs = [d for d in docs if d.get("folder", "") == f["folder"]]
        if "title" in f:
            docs = [d for d in docs if f["title"].lower() in d["title"].lower()]
        for ex in parsed["exclude"]:
            docs = [d for d in docs if ex not in (d["title"] + "\n" + d["content"]).lower()]
        for ph in parsed["phrases"]:
            docs = [d for d in docs if ph.lower() in (d["title"] + "\n" + d["content"]).lower()]
        if not docs:
            return []
        needles = parsed["phrases"] + parsed["terms"].split()
        if not q_toks:  # 纯筛选查询：按更新时间列出
            docs.sort(key=lambda d: d["updated"], reverse=True)
            return [{"doc": d, "score": 1.0, "snippet": self._snippet(d, needles)}
                    for d in docs[:limit]]
        doc_toks, df = {}, Counter()
        for d in docs:
            toks = tokenize(d["title"]) * 3 + tokenize(d["content"]) + tokenize(" ".join(d.get("tags", [])))
            doc_toks[d["id"]] = Counter(toks)
            for t in set(toks):
                df[t] += 1
        n = len(docs)
        avg_len = sum(sum(c.values()) for c in doc_toks.values()) / n or 1
        k1, b = 1.5, 0.75
        results = []
        for d in docs:
            tf_map = doc_toks[d["id"]]
            dl = sum(tf_map.values()) or 1
            score = 0.0
            for t in q_toks:
                tf = tf_map.get(t, 0)
                if not tf:
                    continue
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / avg_len))
            if parsed["phrases"]:
                score += 2.0 * len(parsed["phrases"])  # 精确短语命中加分
            if score > 0:
                results.append({"doc": d, "score": round(score, 4),
                                "snippet": self._snippet(d, needles)})
        results.sort(key=lambda r: r["score"], reverse=True)
        return results[:limit]

    # ---------- 双链 / 反链 ----------
    def outgoing_links(self, doc_id):
        return parse_links(self.get_doc(doc_id)["content"])

    def backlinks(self, title_or_id):
        try:
            title = self.get_doc(title_or_id)["title"]
        except KeyError:
            title = title_or_id
        return [d for d in self.data["docs"].values()
                if title in parse_links(d["content"]) and d["title"] != title]

    def backlinks_detailed(self, title_or_id):
        """反链面板数据：每条反链带引用所在行上下文（学 ForkLeaf 按行引用反链）。"""
        try:
            title = self.get_doc(title_or_id)["title"]
        except KeyError:
            title = title_or_id
        out = []
        for d in self.backlinks(title):
            ctx = [ln.strip()[:160] for ln in d["content"].splitlines()
                   if title in parse_links(ln)][:3]
            out.append({"doc": d, "contexts": ctx})
        return out

    def link_health(self):
        """链接健康：断链（红链，学 MediaWiki/git-wiki）、孤儿文档、枢纽文档排行。"""
        titles = {d["title"] for d in self.data["docs"].values()}
        broken, incoming, outgoing = {}, Counter(), Counter()
        for d in self.data["docs"].values():
            for t in parse_links(d["content"]):
                outgoing[d["title"]] += 1
                if t in titles:
                    if t != d["title"]:
                        incoming[t] += 1
                else:
                    broken.setdefault(t, []).append(d["title"])
        orphans = sorted(t for t in titles if incoming[t] == 0)
        hubs = sorted(titles, key=lambda t: incoming[t] + outgoing[t], reverse=True)
        return {"broken": [{"target": t, "from": sorted(set(srcs))}
                            for t, srcs in sorted(broken.items())],
                "orphans": orphans,
                "hubs": [{"title": t, "incoming": incoming[t], "outgoing": outgoing[t]}
                         for t in hubs[:10] if incoming[t] + outgoing[t] > 0]}

    def stats(self):
        """知识库统计：篇数/字数/标签/文件夹/白板/表/断链/孤儿（学 Logseq 统计工具）。"""
        health = self.link_health()
        return {"docs": len(self.data["docs"]),
                "chars": sum(len(d["content"]) for d in self.data["docs"].values()),
                "folders": len(self.folders()), "tags": self.tags(),
                "boards": len(self.data["boards"]),
                "notes": sum(len(b["notes"]) for b in self.data["boards"].values()),
                "tables": len(self.data["tables"]),
                "rows": sum(len(t["rows"]) for t in self.data["tables"].values()),
                "broken_links": len(health["broken"]),
                "orphans": len(health["orphans"]),
                "hubs": health["hubs"]}

    def rename_tag(self, old, new):
        """全库重命名标签（学 Obsidian 标签重命名），与已有标签自动合并去重，返回改动篇数。"""
        old, new = (old or "").strip(), (new or "").strip()
        if not old or not new:
            raise ValueError("旧/新标签不能为空")
        changed = 0
        for d in self.data["docs"].values():
            if old in d.get("tags", []):
                d["tags"] = list(dict.fromkeys(new if t == old else t for t in d["tags"]))
                changed += 1
        if changed:
            self.save()
        return changed

    # ---------- 白板便签 ----------
    def add_board(self, name):
        if not (name or "").strip():
            raise ValueError("白板名不能为空")
        board = {"id": _id("board_"), "name": name.strip(), "notes": [], "links": []}
        self.data["boards"][board["id"]] = board
        self.save()
        return board

    def get_board(self, board_id):
        b = self.data["boards"].get(board_id)
        if b is None:
            for x in self.data["boards"].values():
                if x["name"] == board_id:
                    return x
            raise KeyError(f"白板不存在: {board_id}")
        return b

    def list_boards(self):
        return list(self.data["boards"].values())

    def add_note(self, board_id, text, x=0, y=0, color="#ffe9a8"):
        board = self.get_board(board_id)
        note = {"id": _id("note_"), "text": text or "", "x": int(x), "y": int(y), "color": color}
        board["notes"].append(note)
        self.save()
        return note

    def update_note(self, board_id, note_id, text=None, x=None, y=None, color=None):
        board = self.get_board(board_id)
        for note in board["notes"]:
            if note["id"] == note_id:
                if text is not None: note["text"] = text
                if x is not None: note["x"] = int(x)
                if y is not None: note["y"] = int(y)
                if color is not None: note["color"] = color
                self.save()
                return note
        raise KeyError(f"便签不存在: {note_id}")

    def delete_note(self, board_id, note_id):
        board = self.get_board(board_id)
        before = len(board["notes"])
        board["notes"] = [n for n in board["notes"] if n["id"] != note_id]
        board["links"] = [l for l in board["links"] if note_id not in (l["from"], l["to"])]
        if len(board["notes"]) == before:
            raise KeyError(f"便签不存在: {note_id}")
        self.save()

    def link_notes(self, board_id, from_id, to_id):
        board = self.get_board(board_id)
        ids = {n["id"] for n in board["notes"]}
        if from_id not in ids or to_id not in ids:
            raise KeyError("连线两端便签必须都存在")
        link = {"from": from_id, "to": to_id}
        if link not in board["links"]:
            board["links"].append(link)
            self.save()
        return link

    # ---------- 简单数据库表 ----------
    def add_table(self, name, fields):
        fields = [f.strip() for f in fields if f and f.strip()]
        if not (name or "").strip() or not fields:
            raise ValueError("表名和字段不能为空")
        table = {"id": _id("table_"), "name": name.strip(), "fields": fields, "rows": []}
        self.data["tables"][table["id"]] = table
        self.save()
        return table

    def get_table(self, table_id):
        t = self.data["tables"].get(table_id)
        if t is None:
            for x in self.data["tables"].values():
                if x["name"] == table_id:
                    return x
            raise KeyError(f"表不存在: {table_id}")
        return t

    def list_tables(self):
        return list(self.data["tables"].values())

    def add_row(self, table_id, values):
        table = self.get_table(table_id)
        row = {"id": _id("row_"), "values": {f: values.get(f, "") for f in table["fields"]}}
        table["rows"].append(row)
        self.save()
        return row

    def delete_row(self, table_id, row_id):
        table = self.get_table(table_id)
        before = len(table["rows"])
        table["rows"] = [r for r in table["rows"] if r["id"] != row_id]
        if len(table["rows"]) == before:
            raise KeyError(f"行不存在: {row_id}")
        self.save()

    @staticmethod
    def _match(actual, op, expected):
        def num(v):
            try: return float(v)
            except (TypeError, ValueError): return None
        a_num, e_num = num(actual), num(expected)
        if op == "contains":
            return str(expected) in str(actual)
        if a_num is not None and e_num is not None:
            a, e = a_num, e_num
        else:
            a, e = str(actual), str(expected)
        return {"=": a == e, "!=": a != e, ">": a > e, "<": a < e,
                ">=": a >= e, "<=": a <= e}.get(op, False)

    def query_rows(self, table_id, filters=None, sort_by=None, reverse=False):
        """filters: [(字段, 操作符, 值)]，操作符 = != > < >= <= contains。"""
        table = self.get_table(table_id)
        rows = list(table["rows"])
        for field, op, value in (filters or []):
            if field not in table["fields"]:
                raise ValueError(f"字段不存在: {field}")
            rows = [r for r in rows if self._match(r["values"].get(field, ""), op, value)]
        if sort_by:
            if sort_by not in table["fields"]:
                raise ValueError(f"字段不存在: {sort_by}")
            def key(r):
                v = r["values"].get(sort_by, "")
                try: return (0, float(v), "")
                except (TypeError, ValueError): return (1, 0.0, str(v))
            rows.sort(key=key, reverse=reverse)
        return rows

    # ---------- 文档模板（学 Obsidian/Notion 模板 + Kite 变量） ----------
    def list_templates(self):
        out = [{"name": n, "source": "内置", "folder": t["folder"], "tags": t["tags"]}
               for n, t in BUILTIN_TEMPLATES.items()]
        out += [{"name": n, "source": "自建", "folder": t.get("folder", ""),
                 "tags": t.get("tags", [])}
                for n, t in sorted(self.data.get("templates", {}).items())]
        return out

    def add_template(self, name, content, folder="", tags=None):
        name = (name or "").strip()
        if not name or not (content or "").strip():
            raise ValueError("模板名和内容不能为空")
        if name in BUILTIN_TEMPLATES:
            raise ValueError(f"「{name}」是内置模板名，请换一个")
        self.data.setdefault("templates", {})[name] = {
            "content": content, "folder": (folder or "").strip(),
            "tags": [t.strip() for t in (tags or []) if t and t.strip()]}
        self.save()
        return name

    def delete_template(self, name):
        if name in BUILTIN_TEMPLATES:
            raise ValueError("内置模板不能删除")
        if self.data.get("templates", {}).pop(name, None) is None:
            raise KeyError(f"模板不存在: {name}")
        self.save()

    def create_from_template(self, template_name, title=""):
        tpl = BUILTIN_TEMPLATES.get(template_name) or self.data.get("templates", {}).get(template_name)
        if tpl is None:
            raise KeyError(f"模板不存在: {template_name}")
        title = (title or "").strip()
        if not title:
            title = (f"{time.strftime('%Y-%m-%d')} 日记" if template_name == "每日笔记"
                     else template_name)
        return self.add_doc(title, render_template_text(tpl["content"], title),
                            folder=tpl.get("folder", ""), tags=tpl.get("tags", []))

    # ---------- 导入 / 导出 ----------
    def import_md(self, path, folder="", tags=None):
        p = Path(path)
        if p.stat().st_size > 10 * 1024 * 1024:
            raise ValueError("文件超过 10MB，拒绝导入")
        text = p.read_text(encoding="utf-8")
        title = p.stem
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip() or title
                break
        return self.add_doc(title, text, folder=folder, tags=tags)

    def export_md(self, doc_id, path):
        doc = self.get_doc(doc_id)
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(doc["content"], encoding="utf-8")
        return str(p)

    @staticmethod
    def _safe_name(name):
        """文件名净化：去路径分隔符/非法字符/首尾点，防路径穿越（如 ../../etc）。"""
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name or "")
        name = name.strip().strip(".").strip()
        return name[:80] or "未命名"

    @staticmethod
    def _unique_name(base, ext, used):
        name, n = base + ext, 2
        while name.lower() in used:
            name = f"{base}-{n}{ext}"; n += 1
        used.add(name.lower())
        return name

    def export_zip(self, path):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        used = set()
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            for d in self.data["docs"].values():
                folder = "/".join(self._safe_name(seg) for seg in
                                   (d.get("folder") or "").split("/") if seg.strip(" ."))
                base = (folder + "/" if folder else "") + self._safe_name(d["title"])
                z.writestr("docs/" + self._unique_name(base, ".md", used), d["content"])
            z.writestr("boards.json", json.dumps(list(self.data["boards"].values()),
                                                 ensure_ascii=False, indent=2))
            z.writestr("tables.json", json.dumps(list(self.data["tables"].values()),
                                                 ensure_ascii=False, indent=2))
            z.writestr("templates.json", json.dumps(self.data.get("templates", {}),
                                                    ensure_ascii=False, indent=2))
            z.writestr("manifest.json", json.dumps(
                {"app": "puppy-wiki", "version": VERSION, "exported": _now(),
                 "docs": len(self.data["docs"]), "boards": len(self.data["boards"]),
                 "tables": len(self.data["tables"])}, ensure_ascii=False, indent=2))
        return str(p)

    def export_html(self, out_dir):
        """导出静态 HTML 站点：index.html + 每篇一页，双链互跳、断链标红、页脚反链。
        学思源/AFFiNE HTML 导出与 git-wiki 静态站；全程转义防 XSS，文件名净化防穿越。"""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        out_resolved = out.resolve()
        docs = self.list_docs()
        used, title_to_file = {"index.html"}, {}
        for d in docs:  # 同名标题只映射第一篇，其余仍生成独立页
            fname = self._unique_name(self._safe_name(d["title"]), ".html", used)
            d["_html_file"] = fname
            title_to_file.setdefault(d["title"], fname)
        try:
            for d in docs:
                target = (out / d["_html_file"]).resolve()
                if target.parent != out_resolved:
                    raise ValueError(f"导出路径越界: {d['title']}")
                backs = self.backlinks_detailed(d["id"])
                back_html = ""
                if backs:
                    items = "".join(
                        f'<li><a href="{html.escape(title_to_file.get(b["doc"]["title"], "#"), quote=True)}">'
                        f'{html.escape(b["doc"]["title"])}</a>'
                        + "".join(f"<br><small>{html.escape(c)}</small>" for c in b["contexts"])
                        + "</li>" for b in backs)
                    back_html = f"<hr><h2>反向链接</h2><ul>{items}</ul>"
                meta = (f"文件夹：{html.escape(d.get('folder') or '-')} · "
                        f"标签：{html.escape('、'.join(d.get('tags', [])) or '-')} · "
                        f"更新：{html.escape(d['updated'])}")
                page = (f"<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
                        f"<title>{html.escape(d['title'])} · 小狗知识库</title>"
                        f"<style>{_HTML_CSS}</style></head><body>"
                        f'<p><a href="index.html">← 目录</a></p>'
                        f"<h1>{html.escape(d['title'])}</h1><p class=\"meta\">{meta}</p>"
                        + markdown_to_html(d["content"], title_to_file) + back_html
                        + "</body></html>")
                target.write_text(page, encoding="utf-8")
            groups = {}
            for d in docs:
                groups.setdefault(d.get("folder") or "未分类", []).append(d)
            sections = ""
            for folder in sorted(groups):
                items = "".join(
                    f'<li><a href="{html.escape(d["_html_file"], quote=True)}">'
                    f'{html.escape(d["title"])}</a> <small class="meta">'
                    f'{html.escape("、".join(d.get("tags", [])))}</small></li>'
                    for d in groups[folder])
                sections += f"<h2>{html.escape(folder)}</h2><ul>{items}</ul>"
            index = (f"<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
                     f"<title>小狗知识库</title><style>{_HTML_CSS}</style></head><body>"
                     f"<h1>🐶 小狗知识库</h1><p class=\"meta\">共 {len(docs)} 篇 · "
                     f"导出于 {_now()} · puppy-wiki v{VERSION}</p>"
                     + (sections or "<p>（暂无文档）</p>") + "</body></html>")
            (out / "index.html").write_text(index, encoding="utf-8")
        finally:
            for d in docs:
                d.pop("_html_file", None)
        return {"dir": str(out), "index": str(out / "index.html"), "pages": len(docs)}
