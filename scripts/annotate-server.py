#!/usr/bin/env python3
"""Annotation round for the 60 entity pairs: one token per person, server-side answers.

Design decisions that are not obvious, each from a round that already went wrong
somewhere else:

  * Answers live on the server, per token, not in the browser. A round can span
    two sittings and a cleared cache must not delete it.
  * The page never receives rater A's labels, the packet's bucket, or any
    similarity score. Isolation is in the tool, not in a request to "not look".
  * Both exits - download and clipboard - refuse while anything is unlabelled,
    and the server refuses the export too, so a page bug cannot leak a partial
    sheet.
  * UNKNOWN requires a note. An abstention without a reason cannot be mined, and
    an unmineable abstention is just a gap.
  * Tokens are minted once and persisted in a 0600 file under a gitignored
    directory, so a restart does not invalidate links already sent.

    python3 scripts/annotate-server.py --annotator alice --port 8787
    python3 scripts/annotate-server.py --list
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import secrets
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
ANN = ROOT / "annotation"
PACKET = ANN / "packet.jsonl"
CODEBOOK = ANN / "CODEBOOK.md"
PRIVATE = ANN / ".private"          # gitignored
TOKENS = PRIVATE / "tokens.json"
ANSWERS = PRIVATE / "answers"

COUNTRY_NAME = {
    "CN": "China",
    "DE": "Germany",
    "GB": "United Kingdom",
    "RU": "Russian Federation",
}

LABELS = [
    ("SAME", "同一实体", "两侧指同一个法律实体"),
    ("DIFFERENT", "不同实体", "两侧是不同法律实体，无同一性证据"),
    ("UNKNOWN", "判不了", "依据不足——必须在 note 里写清什么证据能定案"),
]


def load_packet() -> list[dict]:
    return [json.loads(line) for line in PACKET.open(encoding="utf-8")]


def load_tokens() -> dict:
    if TOKENS.is_file():
        return json.loads(TOKENS.read_text(encoding="utf-8"))
    return {}


def save_tokens(t: dict) -> None:
    PRIVATE.mkdir(parents=True, exist_ok=True)
    TOKENS.write_text(json.dumps(t, indent=2), encoding="utf-8")
    os.chmod(TOKENS, 0o600)


def mint(annotator: str) -> str:
    tokens = load_tokens()
    if annotator in tokens:
        return tokens[annotator]
    tok = secrets.token_urlsafe(12)
    tokens[annotator] = tok
    save_tokens(tokens)
    return tok


def answers_path(tok: str) -> Path:
    ANSWERS.mkdir(parents=True, exist_ok=True)
    return ANSWERS / f"{hashlib.sha256(tok.encode()).hexdigest()[:16]}.json"


# Autosave fires on every radio click, and the server is threaded, so two
# requests can read-modify-write the same sheet. Without this lock they interleave
# and the file ends up with two JSON documents in it - which parses as garbage on
# the next read and takes the whole round down mid-sitting.
ANSWERS_LOCK = threading.Lock()


def load_answers(tok: str) -> dict:
    p = answers_path(tok)
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Never silently reset: keep the broken file next to the good one so a
        # half-finished sheet can be recovered by hand instead of re-answered.
        broken = p.with_suffix(".broken.json")
        if not broken.exists():
            broken.write_bytes(p.read_bytes())
        return {}


def save_answers(tok: str, ans: dict) -> None:
    p = answers_path(tok)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(ans, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)          # atomic: a reader never sees a half-written sheet


def update_answer(tok: str, iid: str, answer: dict) -> None:
    with ANSWERS_LOCK:
        ans = load_answers(tok)
        ans[iid] = answer
        save_answers(tok, ans)


def incomplete(ans: dict, packet: list[dict]) -> list[str]:
    """Ids that would make the sheet unusable: no label, no trap answer, or an
    UNKNOWN with no note."""
    bad = []
    for item in packet:
        a = ans.get(item["id"])
        if not a or not a.get("label") or a.get("level_trap") is None:
            bad.append(item["id"])
        elif a["label"] == "UNKNOWN" and not (a.get("note") or "").strip():
            bad.append(item["id"])
    return bad


def side_html(side: dict, tag: str) -> str:
    rows = [f'<div class="side-name">{html.escape(side["name"])}</div>']
    meta = []
    if side.get("country"):
        cc = str(side["country"])
        named = COUNTRY_NAME.get(cc)
        # "RU" and "Russia" are the same country; showing only the code invites the
        # annotator to score that as a mismatch.
        meta.append(f'国家/辖区 {html.escape(cc)}' + (f'（{named}）' if named else ""))
    if side.get("countries"):
        meta.append("OFAC 记录的国家 " + html.escape("、".join(side["countries"])))
    if side.get("addresses"):
        addrs = "；".join(a for a in side["addresses"] if a)
        if addrs:
            meta.append("地址 " + html.escape(addrs))
    if side.get("jurisdiction"):
        meta.append(f'jurisdiction {html.escape(str(side["jurisdiction"]))}')
    if side.get("registeredAs"):
        meta.append(f'注册号 {html.escape(str(side["registeredAs"]))}')
    if side.get("legalForm"):
        meta.append(f'法律形式 {html.escape(str(side["legalForm"]))}')
    if side.get("entityStatus"):
        meta.append(f'状态 {html.escape(str(side["entityStatus"]))}')
    if side.get("program"):
        meta.append(f'制裁项目 {html.escape(str(side["program"]))}')
    if side.get("entNum"):
        meta.append(f'OFAC 条目号 {html.escape(str(side["entNum"]))}')
    if meta:
        rows.append('<div class="meta">' + " · ".join(meta) + "</div>")
    if side.get("aliases"):
        al = "；".join(html.escape(a) for a in side["aliases"][:6])
        rows.append(f'<div class="alias"><span>别名</span>{al}</div>')
    if side.get("aliasTypes"):
        rows.append('<div class="alias">' + "；".join(html.escape(t) for t in side["aliasTypes"][:6]) + "</div>")
    return f'<div class="side" data-tag="{tag}"><div class="tag">{tag}</div>{"".join(rows)}</div>'


def render_page(tok: str, annotator: str, packet: list[dict], ans: dict) -> str:
    cards = []
    for n, item in enumerate(packet, start=1):
        a = ans.get(item["id"], {})
        radios = []
        for value, zh, desc in LABELS:
            checked = " checked" if a.get("label") == value else ""
            radios.append(
                f'<label class="opt"><input type="radio" name="L-{item["id"]}" value="{value}"{checked}>'
                f'<b>{zh}</b><span>{desc}</span></label>'
            )
        trap_yes = " checked" if a.get("level_trap") is True else ""
        trap_no = " checked" if a.get("level_trap") is False else ""
        note = html.escape(a.get("note") or "")
        cards.append(
            f'''<article class="card" id="{item["id"]}" data-id="{item["id"]}">
  <header><span class="num">{n:02d}</span><span class="pid">{item["id"]}</span></header>
  <div class="pair">{side_html(item["left"], "GLEIF")}{side_html(item["right"], "OFAC")}</div>
  <div class="opts">{"".join(radios)}</div>
  <div class="trap">层级/别名陷阱：
    <label><input type="radio" name="T-{item["id"]}" value="yes"{trap_yes}>是</label>
    <label><input type="radio" name="T-{item["id"]}" value="no"{trap_no}>否</label>
  </div>
  <div class="note"><input type="text" id="N-{item["id"]}" placeholder="note：判不了时必填，什么证据能定案" value="{note}"></div>
</article>'''
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>实体对标注 · 60 对</title>
<style>
  :root {{ --fg:#1c1f23; --muted:#6b7280; --line:#dcdfe4; --bg:#fbfbfc; --accent:#1d4ed8; --warn:#b45309; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,"Noto Sans CJK SC",sans-serif; color:var(--fg); background:var(--bg); line-height:1.55; }}
  header.bar {{ position:sticky; top:0; z-index:10; background:#fff; border-bottom:1px solid var(--line); padding:.7rem 1.2rem; display:flex; gap:1rem; align-items:center; flex-wrap:wrap; }}
  header.bar h1 {{ font-size:1rem; margin:0; }}
  .prog {{ color:var(--muted); font-size:.85rem; }}
  .bar button {{ font:inherit; padding:.35rem .8rem; border:1px solid var(--line); background:#fff; border-radius:6px; cursor:pointer; }}
  .bar button.primary {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
  .bar button[aria-disabled="true"] {{ opacity:.55; cursor:not-allowed; }}
  main {{ max-width:1060px; margin:0 auto; padding:1.2rem; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:1rem 1.1rem; margin-bottom:1rem; }}
  .card.done {{ border-left:4px solid #16a34a; }}
  .card.pending {{ border-left:4px solid #d1d5db; }}
  header {{ display:flex; gap:.6rem; align-items:baseline; margin-bottom:.6rem; }}
  .num {{ font-variant-numeric:tabular-nums; color:var(--muted); font-size:.85rem; }}
  .pid {{ font-weight:600; }}
  .pair {{ display:grid; grid-template-columns:1fr 1fr; gap:.8rem; }}
  .side {{ border:1px solid var(--line); border-radius:8px; padding:.6rem .7rem; background:#fcfcfd; }}
  .tag {{ font-size:.7rem; letter-spacing:.08em; color:var(--muted); }}
  .side-name {{ font-weight:600; margin:.15rem 0 .3rem; word-break:break-word; }}
  .meta {{ font-size:.78rem; color:var(--muted); }}
  .alias {{ font-size:.78rem; color:#374151; margin-top:.25rem; }}
  .alias span {{ color:var(--muted); margin-right:.4rem; }}
  .opts {{ display:flex; gap:.6rem; margin-top:.8rem; flex-wrap:wrap; }}
  .opt {{ border:1px solid var(--line); border-radius:8px; padding:.4rem .7rem; display:flex; gap:.45rem; align-items:baseline; cursor:pointer; background:#fff; }}
  .opt span {{ color:var(--muted); font-size:.78rem; }}
  .trap {{ margin-top:.6rem; font-size:.85rem; color:#374151; }}
  .trap label {{ margin-right:.9rem; }}
  .note {{ margin-top:.5rem; }}
  .note input {{ width:100%; font:inherit; font-size:.85rem; padding:.35rem .5rem; border:1px solid var(--line); border-radius:6px; }}
  #msg {{ display:none; margin:.6rem 1.2rem 0; padding:.6rem .9rem; border-radius:8px; background:#fef3c7; color:#7c2d12; border:1px solid #fcd34d; }}
  #msg.show {{ display:block; }}
  .howto {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:.7rem 1rem; margin-bottom:1.1rem; font-size:.9rem; }}
  .howto summary {{ cursor:pointer; font-weight:600; }}
  .howto ol {{ margin:.6rem 0 .4rem; padding-left:1.3rem; }}
  .howto li {{ margin-bottom:.55rem; }}
  .howto code {{ background:#f3f4f6; padding:.05rem .3rem; border-radius:4px; font-size:.86em; }}
  .howto .src {{ color:var(--muted); font-size:.8rem; margin-bottom:0; }}
</style>
</head>
<body>
<header class="bar">
  <h1>实体对标注 · 60 对</h1>
  <span class="prog" id="prog">0 / 60</span>
  <button class="primary" id="btn-export" aria-disabled="true">导出 JSONL</button>
  <button id="btn-copy" aria-disabled="true">复制 JSONL</button>
  <button id="btn-unknown">把剩余标为 UNKNOWN</button>
  <span class="prog" id="unsaved" style="display:none;color:#b45309"></span>
  <span class="prog">标注人：{html.escape(annotator)}</span>
</header>
<div id="msg" role="status"></div>
<main>
<details class="howto" open>
  <summary>怎么判：四步，按顺序看，能停就停</summary>
  <ol>
    <li><b>名字是不是同一件事的两种写法。</b>换语言、换缩写、换法律形式（GmbH / AG / Ltd / LLC / 有限责任公司）、换词序、旧名换新名，都算同一件事。<br>
        例：<code>ООО «РОМАШКА»</code> 与 <code>ROMASHKA LLC</code> —— 是同一件事的两种写法。</li>
    <li><b>国家是否一致。</b>左边 GLEIF 用两字母代码，右边 OFAC 用英文国名，<b>RU 就是 Russia / Russian Federation</b>，别把它看成两个国家。<br>
        国家不同，基本可以判不同实体——但先看下一步：跨国公司在好几个国家注册是常态。</li>
    <li><b>地址是否落在同一处。</b>OFAC 的地址是它掌握的全部地址（可能好几国），所以「地址里没有那个国家」不等于「不是同一家」；但「名称不同 + 国家不同 + 地址也不同」三样对不上，就可以判不同实体了。</li>
    <li><b>名字只共享一两个通用词，就判不同实体。</b><code>Capital</code>、<code>Group</code>、<code>International</code>、<code>Ventures</code>、<code>Trading</code>、<code>Limited Liability Company</code> 这类词两边满地都是，共用一个不算线索。</li>
  </ol>
  <p><b>结论的距离。</b>两侧没有共同标识符（OFAC 没有 LEI、没有注册号），所以你能给的最强答案是「同一实体」——它表示「按现有证据，两侧指同一家」，不是数学证明。这正是第 8 章要讲的事。</p>
  <p><b>唯一需要写字的标签是「判不了」。</b>选它就在 note 里写一句「还缺什么证据」（例如：需要注册号、需要股权）。没写这句，导出会被拦下。</p>
  <p><b>「层级/别名陷阱」勾选</b>：独立回答，不影响主标签。凡是「看着像但不是同一家」——母子公司、伞形基金与子基金、同一品牌不同城市的两个法人、改名前后、跨语言别名——勾「是」。</p>
  <p class="src">左侧 GLEIF：全球法人识别编码（LEI）的登记数据，CC0。右侧 OFAC：美国财政部的制裁名单（SDN）及其公布的地址。页面不给相似度分数，因为分数会把人带着走。</p>
</details>
{"".join(cards)}
</main>
<script>
const TOKEN = "@@TOKEN@@";
const TOTAL = 60;
let answers = @@ANSWERS@@;
let dirty = new Set();

function msg(text) {{
  const el = document.getElementById('msg');
  el.textContent = text;
  el.classList.add('show');
}}

function state(id) {{
  const a = answers[id] || {{}};
  const label = a.label || '';
  const trap = a.level_trap;
  const note = (a.note || '').trim();
  const ok = !!label && (trap === true || trap === false) && (label !== 'UNKNOWN' || note.length > 0);
  return {{ label, trap, note, ok }};
}}

function refresh() {{
  let done = 0;
  for (const card of document.querySelectorAll('.card')) {{
    const s = state(card.dataset.id);
    card.classList.toggle('done', s.ok);
    card.classList.toggle('pending', !s.ok);
    if (s.ok) done++;
  }}
  document.getElementById('prog').textContent = done + ' / ' + TOTAL;
  const ready = done === TOTAL;
  for (const id of ['btn-export', 'btn-copy']) {{
    const b = document.getElementById(id);
    b.setAttribute('aria-disabled', ready ? 'false' : 'true');
  }}
  return done;
}}

async function postAnswer(payload, attempt) {{
  attempt = attempt || 1;
  try {{
    const r = await fetch('/' + TOKEN + '/answer', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(payload),
    }});
    if (!r.ok) throw new Error('http ' + r.status);
    return true;
  }} catch (e) {{
    if (attempt >= 4) {{ unsaved.add(payload.id); renderUnsaved(); return false; }}
    await new Promise(r => setTimeout(r, 150 * attempt));
    return postAnswer(payload, attempt + 1);
  }}
}}

let unsaved = new Set();
function renderUnsaved() {{
  const el = document.getElementById('unsaved');
  el.textContent = unsaved.size ? '有 ' + unsaved.size + ' 条没存到服务器' : '';
  el.style.display = unsaved.size ? 'inline' : 'none';
}}

// Two fields on one card produce two saves, and they race: if the label's POST
// lands after the trap's, the trap value is overwritten with the null that was
// true a few milliseconds earlier. So saves are serialised per item and the last
// read of the DOM wins - a burst of clicks per card must not outrun its own state.
const inflight = new Map();
const queued = new Set();

async function save(id) {{
  const label = document.querySelector('input[name="L-' + id + '"]:checked');
  const trap = document.querySelector('input[name="T-' + id + '"]:checked');
  const note = document.getElementById('N-' + id).value;
  answers[id] = {{
    label: label ? label.value : '',
    level_trap: trap ? trap.value === 'yes' : null,
    note: note,
  }};
  refresh();

  if (inflight.has(id)) {{ queued.add(id); return; }}
  inflight.set(id, true);
  try {{
    const ok = await postAnswer({{ id: id, answer: answers[id] }});
    if (ok) {{ unsaved.delete(id); renderUnsaved(); }}
  }} finally {{
    inflight.delete(id);
    if (queued.has(id)) {{
      queued.delete(id);
      await save(id);
    }}
  }}
}}

document.addEventListener('change', (e) => {{
  const t = e.target;
  if (t.name && (t.name.startsWith('L-') || t.name.startsWith('T-'))) {{
    save(t.name.slice(2));
  }}
}});
document.addEventListener('input', (e) => {{
  const t = e.target;
  if (t.id && t.id.startsWith('N-')) {{
    clearTimeout(t._h);
    t._h = setTimeout(() => save(t.id.slice(2)), 350);
  }}
}});

// The page's own counter can be ahead of the server after a failed save, and an
// export built on it would be short a few rows with no warning. So the exits ask
// the server, and the local count is only what the annotator sees while working.
async function blocked() {{
  refresh();
  if (unsaved.size) {{
    msg('有 ' + unsaved.size + ' 条没存到服务器（网络抖动）。稍等或刷新页面，它们会重新提交。');
    return true;
  }}
  try {{
    const r = await fetch('/' + TOKEN + '/status');
    const s = await r.json();
    if (s.missing.length) {{
      msg('服务器上还有 ' + s.missing.length + ' 对没判完（' + s.missing.slice(0, 5).join('、') + '…）。判完了才能导出——判不了的那几对也要选 UNKNOWN 并写明什么证据能定案，那也算判完。');
      return true;
    }}
  }} catch (e) {{
    msg('连不上服务器，无法确认是否判完。刷新后再试。');
    return true;
  }}
  return false;
}}

document.getElementById('btn-export').addEventListener('click', async () => {{
  if (await blocked()) return;
  const a = document.createElement('a');
  a.href = '/' + TOKEN + '/export';
  a.download = 'labels.jsonl';
  document.body.appendChild(a);
  a.click();
  a.remove();
}});

// Clipboard API needs a secure context and a permission; a page served from a
// LAN address over plain http silently has neither. Fall back to the legacy
// textarea + execCommand path, and only then admit failure.
function copyText(text) {{
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    return navigator.clipboard.writeText(text);
  }}
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.top = '-1000px';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try {{ ok = document.execCommand && document.execCommand('copy'); }} catch (e) {{ ok = false; }}
  ta.remove();
  return ok ? Promise.resolve() : Promise.reject(new Error('no clipboard path'));
}}

document.getElementById('btn-copy').addEventListener('click', async () => {{
  if (await blocked()) return;
  fetch('/' + TOKEN + '/export')
    .then(r => r.text())
    .then(copyText)
    .then(() => msg('已复制 ' + TOTAL + ' 条。'))
    .catch(() => msg('复制失败（浏览器不允许写入剪贴板），请改用「导出 JSONL」。'));
}});

document.getElementById('btn-unknown').addEventListener('click', () => {{
  const pending = [...document.querySelectorAll('.card')].filter(c => !state(c.dataset.id).ok);
  if (!pending.length) {{ msg('没有剩余项。'); return; }}
  const share = pending.length / TOTAL;
  const warn = share > 0.25 ? '\\n\\n注意：这会一次放弃 ' + Math.round(share * 100) + '% 的条目，UNKNOWN 超过四分之一通常说明题面或手册有问题，先想一下。' : '';
  if (!confirm('把剩余 ' + pending.length + ' 对标为 UNKNOWN（并注明「依据不足」）？' + warn)) return;
  for (const c of pending) {{
    const id = c.dataset.id;
    const u = document.querySelector('input[name="L-' + id + '"][value="UNKNOWN"]');
    if (u) u.checked = true;
    const no = document.querySelector('input[name="T-' + id + '"][value="no"]');
    if (no) no.checked = true;
    const note = document.getElementById('N-' + id);
    if (!note.value.trim()) note.value = '依据不足';
    save(id);
  }}
  msg('已标注。UNKNOWN 仍需要你自己看一眼 note 是否说清。');
}});

refresh();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "cbg-annotate/1.1"
    # HTTP/1.0 closes the connection after every response; a page that autosaves
    # two fields per item then opens ~120 connections in a burst and some are
    # reset, silently losing saves. 1.1 keeps the socket and the client sees it.
    protocol_version = "HTTP/1.1"
    # listen() backlog defaults to 5. A burst of 120 clicks in one page load
    # overflows it and the refused connections look exactly like a broken save.
    request_queue_size = 128

    def log_message(self, fmt: str, *args) -> None:  # quieter
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8", extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _token(self) -> str | None:
        parts = urlparse(self.path).path.strip("/").split("/")
        return parts[0] if parts and parts[0] else None

    def do_GET(self) -> None:  # noqa: N802
        tok = self._token()
        tokens = load_tokens()
        if not tok or tok not in tokens.values():
            self._send(404, b"unknown link", "text/plain; charset=utf-8")
            return
        annotator = next(n for n, t in tokens.items() if t == tok)
        path = urlparse(self.path).path

        if path.endswith("/status"):
            packet = load_packet()
            ans = load_answers(tok)
            bad = incomplete(ans, packet)
            body = json.dumps(
                {"answered": len(packet) - len(bad), "total": len(packet), "missing": bad},
                ensure_ascii=False,
            ).encode()
            self._send(200, body, "application/json")
            return

        if path.endswith("/export"):
            packet = load_packet()
            ans = load_answers(tok)
            bad = incomplete(ans, packet)
            if bad:
                self._send(409, f"refused: {len(bad)} unlabelled ({', '.join(bad[:5])}...)".encode(), "text/plain; charset=utf-8")
                return
            out = []
            for item in packet:
                a = ans[item["id"]]
                out.append(
                    json.dumps(
                        {
                            "id": item["id"],
                            "label": a["label"],
                            "level_trap": a["level_trap"],
                            "note": a.get("note", ""),
                            "rater": annotator,
                        },
                        ensure_ascii=False,
                        sort_keys=True,
                    )
                )
            body = ("\n".join(out) + "\n").encode()
            self._send(200, body, "application/jsonl", {"Content-Disposition": 'attachment; filename="labels.jsonl"'})
            return

        packet = load_packet()
        ans = load_answers(tok)
        page = render_page(tok, annotator, packet, ans).replace("@@TOKEN@@", tok).replace(
            "@@ANSWERS@@", json.dumps(ans, ensure_ascii=False)
        )
        self._send(200, page.encode())

    def do_POST(self) -> None:  # noqa: N802
        tok = self._token()
        tokens = load_tokens()
        if not tok or tok not in tokens.values():
            self._send(404, b"unknown link", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        iid = payload.get("id")
        if iid:
            update_answer(tok, iid, payload.get("answer", {}))
        self._send(200, b'{"ok":true}', "application/json")


def local_addresses() -> list[str]:
    """Every IPv4 this host answers on, so the printed link is one the annotator
    can actually open. Loopback is included but never printed first: the round is
    usually run on a headless box and read from a laptop, where 127.0.0.1 is the
    one address that cannot work."""
    addrs: list[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))          # no packet is sent; this only selects a route
        addrs.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in addrs:
                addrs.append(ip)
    except OSError:
        pass
    for ip in ("127.0.0.1", "::1"):
        if ip not in addrs and ":" not in ip:
            addrs.append(ip)
    return addrs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotator")
    ap.add_argument("--port", type=int, default=8787)
    # Default to all interfaces: the annotator is normally at another machine.
    # The token in the path is the only access control, so the link is the secret.
    ap.add_argument("--bind", default="0.0.0.0", help="interface to bind (default 0.0.0.0)")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    host = local_addresses()[0] if args.bind in ("0.0.0.0", "::") else args.bind

    if args.list:
        for name, tok in sorted(load_tokens().items()):
            n = len(load_answers(tok))
            print(f"{name:12} answered {n:2}/60  http://{host}:{args.port}/{tok}/")
        return 0

    if not args.annotator:
        ap.error("--annotator is required unless --list")

    tok = mint(args.annotator)
    srv = ThreadingHTTPServer((args.bind, args.port), Handler)
    print(f"annotator {args.annotator}   (bound to {args.bind}:{args.port})")
    for ip in local_addresses() if args.bind in ("0.0.0.0", "::") else [args.bind]:
        print(f"  http://{ip}:{args.port}/{tok}/")
    print()
    print("  the token in the path is the only access control: treat the link as the password,")
    print("  send it privately, and stop the server when the round is done.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
