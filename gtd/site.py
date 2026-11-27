"""The inbox as one self-contained web page (search, filters, grouping).

`page(items)` returns the page body (title, styles, markup, data, script) for
hosts that add the document skeleton themselves (a claude.ai page);
`document(items)` wraps it into a complete HTML file for any web host.
"""
from __future__ import annotations

import json
import re

from .model import Item, now

SOURCES = {  # item.via → label shown in the filters
    "telegram": "Telegram", "email-to-self": "Email to self", "gmail": "Gmail",
    "feed": "YouTube & feeds", "cli": "Laptop", "claude": "Claude", "page": "In-tray page",
}


SHOWN = ("inbox", "next", "waiting", "later", "someday", "reference")  # statuses the page lists (trash stays out)


# Newsletters carry a link to their web version; it opens on any phone, unlike a Gmail search link
_WEB = [re.compile(p, re.I) for p in (
    r"View this post on the web at\s+(https?://\S+)",                              # Substack
    r"View (?:it |this )?(?:in (?:your )?browser|online)\s*[\[(]\s*(https?://[^\s\])]+)",  # Stratechery, Ghost
    r"view the post online:\s*(https?://\S+)",                                       # beehiiv
    r"(https?://\S+)\s*\n\s*View in browser",                                          # link on the line before
)]
READ_MAX = 6000  # characters of an e-mail kept for reading on the page


def web_link(text: str) -> str:
    for rx in _WEB:
        m = rx.search(text or "")
        if m:
            return m.group(1).rstrip(".,;")
    return ""


def _record(i: Item) -> dict:
    hints = i.extra.get("hints") or {}
    cal = i.extra.get("calendar")
    src = i.source
    if i.channel == "email":
        who = src.get("from", "")
    else:
        who = src.get("author") or src.get("site") or src.get("forwarded_from") or ""
    snippet = i.summary or (i.content if i.channel in ("text", "message", "email") else "")
    snippet = " ".join(re.sub(r"<[^>]+>", " ", snippet).split())
    snippet = re.sub(r"^(View this post on the web at\s+\S+\s*|View in browser\s*\|?\s*)", "", snippet, flags=re.I)
    title = cal["summary"] if cal and cal.get("summary") else i.title
    gmail = src.get("link", "") if "mail.google.com" in src.get("link", "") else ""
    web = web_link(i.content) if i.channel == "email" else ""
    body = ""
    if i.channel == "email" and not web:  # no web version: keep the text so it can be read on the page
        body = re.sub(r"<[^>]+>", " ", i.content or "")
        body = re.sub(r"(?m)^[\s\[(<]*https?://\S+[\s\])>]*$", "", body)    # lines that are only a (tracking) link
        body = re.sub(r"https?://\S{50,}", "[link]", body)                   # long links inside the text
        body = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", body)).strip()
        body = body[:READ_MAX] + ("…" if len(body) > READ_MAX else "")
    if snippet.lower().startswith(i.title.lower()[:40]):  # preview that only repeats the title
        snippet = snippet[len(i.title):].strip(" .·-—:") if len(snippet) > len(i.title) + 20 else ""
    return {
        "id": i.id, "status": i.status, "category": i.extra.get("category", ""),
        "waiting_on": i.extra.get("waiting_on", ""), "waiting_since": i.extra.get("waiting_since", ""), "title": title, "icon": i.icon, "channel": i.channel,
        "via": i.via, "source": SOURCES.get(i.via, i.via),
        "url": web or src.get("url") or ("" if gmail else src.get("link", "")) or gmail,
        "gmail": gmail, "body": body,
        "at": i.captured_at.isoformat(), "who": who[:80],
        "note": i.note, "snippet": snippet[:240],
        "tags": i.tags, "priority": hints.get("priority", ""),
        "calendar": {k: cal[k] for k in ("summary", "start", "end", "timezone", "location", "add_link", "status", "html_link")
                     if k in cal} if cal else None,
    }


def data(items: list[Item], here: str = "") -> dict:
    return {"generated": now().isoformat(), "here": here, "items": [_record(i) for i in items]}


def page(items: list[Item], here: str = "", drive: dict | None = None) -> str:
    """`drive` ({"page", "outbox"}) lets the page load fresh data and send taps through Google Drive."""
    body = json.dumps({**data(items, here), **({"drive": drive} if drive else {})},
                      ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", body)


def document(items: list[Item]) -> str:
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            "</head><body>" + page(items) + "</body></html>\n")


TEMPLATE = r"""<title>GTD In-tray</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap">
<style>
:root{
  --ground:#F2F4F6; --surface:#FFFFFF; --ink:#18212B; --muted:#5C6977; --faint:#8A96A3;
  --line:#DDE3E9; --accent:#0F6B67; --accent-soft:#E1F0EE; --high:#B4471F; --high-soft:#F8E6DE;
  --cal:#6D4AC7; --cal-soft:#ECE6FA; --stale:#9A6B00;
  --display:"Bricolage Grotesque",ui-sans-serif,system-ui,sans-serif;
  --sans:"IBM Plex Sans",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  color-scheme:dark; --ground:#12171C; --surface:#1A2128; --ink:#E6EBF0; --muted:#9AA6B2; --faint:#6F7C88;
  --line:#2A333C; --accent:#4FC1B8; --accent-soft:#16302F; --high:#F08A5D; --high-soft:#3A2219;
  --cal:#A993F0; --cal-soft:#28213D; --stale:#E0B040;}}
:root[data-theme="dark"]{
  color-scheme:dark; --ground:#12171C; --surface:#1A2128; --ink:#E6EBF0; --muted:#9AA6B2; --faint:#6F7C88;
  --line:#2A333C; --accent:#4FC1B8; --accent-soft:#16302F; --high:#F08A5D; --high-soft:#3A2219;
  --cal:#A993F0; --cal-soft:#28213D; --stale:#E0B040;}
body{background:var(--ground);color:var(--ink);font:15px/1.45 var(--sans);}
.wrap{max-width:860px;margin:0 auto;padding-inline:16px;padding-block:20px 48px;display:grid;gap:18px}
h1{font:700 clamp(26px,5vw,34px)/1.1 var(--display);letter-spacing:-.01em;margin:0;text-wrap:balance}
.head{display:grid;gap:10px}
.sum{display:flex;flex-wrap:wrap;gap:6px 18px;color:var(--muted);font-size:14px}
.sum b{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.sum .warn b{color:var(--stale)}
.gen{font:12px var(--mono);color:var(--faint)}
.tools{display:grid;gap:10px;position:sticky;top:env(safe-area-inset-top,0px);z-index:2;
  background:var(--ground);padding-block:8px;border-bottom:1px solid var(--line)}
.row1{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
#q{flex:1 1 220px;min-width:0;font:15px var(--sans);color:var(--ink);background:var(--surface);
  border:1px solid var(--line);border-radius:8px;padding:9px 12px}
#q:focus-visible,button:focus-visible,a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--surface)}
.seg button{font:500 13px var(--sans);color:var(--muted);background:none;border:0;padding:8px 12px;cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--accent-soft);color:var(--accent)}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{font:500 13px var(--sans);color:var(--muted);background:var(--surface);border:1px solid var(--line);
  border-radius:999px;padding:5px 11px;cursor:pointer}
.chip[aria-pressed="true"]{color:var(--accent);border-color:var(--accent);background:var(--accent-soft)}
.chip .n{font-family:var(--mono);font-size:12px;margin-left:4px;color:var(--faint)}
section{display:grid;gap:8px}
section h2{display:flex;align-items:baseline;gap:8px;margin:6px 0 0;font:600 12px var(--sans);
  text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
section h2 .n{font-family:var(--mono);color:var(--faint);letter-spacing:0}
.list{display:grid;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.it{display:grid;grid-template-columns:28px 1fr auto;gap:4px 10px;padding:11px 14px 11px 12px;
  border-top:1px solid var(--line);border-left:3px solid transparent}
.it:first-child{border-top:0}
.it.high{border-left-color:var(--high)}
.it.low .t{font-weight:500}
.ic{font-size:17px;line-height:1.4;text-align:center}
.main{min-width:0;display:grid;gap:3px}
.t{font-weight:600;overflow-wrap:anywhere;color:var(--ink);text-decoration:none}
a.t:hover{text-decoration:underline;text-decoration-color:var(--faint)}
.meta{color:var(--muted);font-size:13px;overflow-wrap:anywhere}
.note{font-size:13px;color:var(--ink);border-left:2px solid var(--line);padding-left:8px}
.meta .links{display:inline-flex;gap:10px;margin-left:8px}
.meta .links a,.readbtn{color:var(--accent);font:inherit;font-size:12px;background:none;border:0;padding:0;cursor:pointer;text-decoration:none}
.body{font-size:14px;line-height:1.5;color:var(--ink);white-space:pre-wrap;overflow-wrap:anywhere;max-height:60vh;overflow:auto;
  margin-top:6px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--ground)}
.snip{font-size:13px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.tags{display:flex;gap:4px;flex-wrap:wrap}
.tag{font:500 11px var(--mono);color:var(--muted);background:var(--ground);border-radius:4px;padding:1px 6px}
.tag.p-high{color:var(--high);background:var(--high-soft)}
.age{font:12px var(--mono);color:var(--faint);white-space:nowrap;text-align:right}
.age.stale{color:var(--stale)}
.cal{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin-top:2px;font-size:13px;
  background:var(--cal-soft);color:var(--cal);border-radius:6px;padding:6px 10px}
.cal b{font-family:var(--mono);font-weight:500}
.cal a{color:var(--cal);font-weight:600}
.views{display:flex;gap:4px;flex-wrap:wrap}
.views button{font:600 14px var(--sans);color:var(--muted);background:none;border:0;border-bottom:2px solid transparent;
  padding:6px 10px;cursor:pointer}
.views button[aria-pressed="true"]{color:var(--ink);border-bottom-color:var(--accent)}
.views .n{font:12px var(--mono);color:var(--faint);margin-left:4px}
.acts{grid-column:2/-1;display:flex;gap:6px;flex-wrap:wrap;margin-top:4px}
.act{font:500 12px var(--sans);color:var(--muted);background:var(--ground);border:1px solid var(--line);
  border-radius:6px;padding:4px 9px;cursor:pointer;min-height:28px}
.act:hover{color:var(--ink);border-color:var(--faint)}
.act.trash:hover{color:var(--high);border-color:var(--high)}
.ro{font-size:13px;color:var(--muted)}
.toast{position:fixed;left:50%;bottom:calc(16px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);
  z-index:5;display:flex;gap:12px;align-items:center;max-width:calc(100vw - 32px);
  background:var(--ink);color:var(--ground);border-radius:8px;padding:10px 14px;font-size:14px;
  box-shadow:0 6px 24px rgba(0,0,0,.18)}
.toast[hidden]{display:none}
.toast span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.toast button{font:600 14px var(--sans);color:var(--accent-soft);background:none;border:0;cursor:pointer;padding:0;flex:none}
.cal-edit{font:500 12px var(--sans);color:var(--cal);background:none;border:1px solid currentColor;border-radius:6px;
  padding:2px 8px;cursor:pointer;margin-left:auto}
.cal-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin-top:4px;
  background:var(--cal-soft);border-radius:6px;padding:10px}
.cal-form label{display:grid;gap:3px;font-size:12px;color:var(--cal);font-weight:600}
.cal-form input{font:14px var(--sans);color:var(--ink);background:var(--surface);border:1px solid var(--line);
  border-radius:6px;padding:6px 8px;min-width:0}
.cal-form .wide{grid-column:1/-1}
.cal-form .btns{grid-column:1/-1;display:flex;gap:8px}
.cal-form .save{background:var(--cal);color:var(--surface);border-color:var(--cal)}
#proj-view,#tray-view,#someday-view{display:grid;gap:18px}
#proj-view[hidden],#tray-view[hidden],#someday-view[hidden],#next-view[hidden],#wait-view[hidden]{display:none}
#wait-view{display:grid;gap:18px}
.addbox2{display:grid;grid-template-columns:2fr 1fr auto;gap:8px;margin-bottom:12px}
.addbox2 input{min-width:0;font:15px var(--sans);color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:9px 12px}
@media (max-width:480px){.addbox2{grid-template-columns:1fr 1fr}.addbox2 .primary{grid-column:1/-1}}
#next-view{display:grid;gap:18px}
.nlinked{display:grid;gap:4px;width:100%}
.nlinked .nl{display:flex;gap:8px;align-items:baseline;font-size:14px}
.nlinked .nl span{flex:1;min-width:0;overflow-wrap:anywhere}
.apps{flex-wrap:wrap}
.apps{display:flex;gap:6px;padding-top:4px}
.apps a{font:600 14px var(--sans);color:var(--muted);text-decoration:none;padding:7px 14px;border-radius:999px;
  border:1px solid var(--line);background:var(--surface)}
.apps a[aria-current="page"]{color:var(--surface);background:var(--ink);border-color:var(--ink)}
.pgrid{display:grid;gap:10px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px;display:grid;gap:8px}
.card h3{margin:0;font:600 16px/1.3 var(--sans);display:flex;gap:8px;align-items:baseline;justify-content:space-between}
.card h3 .per{font:12px var(--mono);color:var(--faint);font-weight:400;white-space:nowrap}
.goal{font-size:13px;color:var(--muted)}
.goal b{color:var(--ink);font-weight:500}
.bar{height:8px;border-radius:99px;background:var(--ground);overflow:hidden}
.bar i{display:block;height:100%;background:var(--accent);border-radius:99px}
.bar.behind i{background:var(--stale)}
.bar.done i{background:var(--accent)}
.prog{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--muted);flex-wrap:wrap}
.prog b{color:var(--ink);font-variant-numeric:tabular-nums}
.prog .behind{color:var(--stale);font-weight:600}
.prog .ok{color:var(--accent);font-weight:600}
.next{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-size:14px;border-top:1px dashed var(--line);padding-top:8px}
.next .lbl{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--faint)}
.next .when{font:12px var(--mono);color:var(--muted)}
.next .when.over{color:var(--high);font-weight:600}
.next .when.today{color:var(--accent);font-weight:600}
.next a{font-size:12px;color:var(--cal)}
.logs{display:flex;gap:6px;flex-wrap:wrap}
.chipbtn{font:500 13px var(--sans);color:var(--accent);background:var(--accent-soft);border:1px solid transparent;
  border-radius:999px;padding:5px 11px;cursor:pointer;min-height:30px}
.recent{font-size:12px;color:var(--faint)}
.recent button{font:inherit;color:var(--faint);background:none;border:0;text-decoration:underline;cursor:pointer;padding:0}
.filed{font-size:13px;color:var(--muted);display:grid;gap:2px}
.filed a{color:var(--ink)}
.pform{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;background:var(--ground);
  border-radius:8px;padding:10px}
.pform label{display:grid;gap:3px;font-size:12px;font-weight:600;color:var(--muted)}
.pform input,.pform select{font:14px var(--sans);color:var(--ink);background:var(--surface);border:1px solid var(--line);
  border-radius:6px;padding:6px 8px;min-width:0}
.pform .wide{grid-column:1/-1}
.pform .btns{grid-column:1/-1;display:flex;gap:8px;flex-wrap:wrap}
.trow{display:flex;gap:6px;align-items:flex-start;justify-content:space-between}
.star{flex:none;font-size:22px;line-height:1;color:var(--faint);background:none;border:0;padding:0 2px;cursor:pointer;min-width:32px;min-height:32px}
.star.on{color:#E0A100}
.ea{flex:none;font-size:17px;line-height:1;background:none;border:0;padding:0 2px;cursor:pointer;min-width:32px;min-height:32px;opacity:.55}
.ea:hover,.ea:focus-visible{opacity:1}
.trow .t{flex:1;min-width:0}
.ea-form{flex-wrap:wrap}
.ea-form .ea-what{flex:1 1 100% !important}
.ea-err{font-size:13px;color:var(--high);margin-top:4px;line-height:1.45}
.ea-err code{font:12px var(--mono)}
.ea-err a{color:var(--accent);display:inline-block;margin-top:2px}
a.act{text-decoration:none;display:inline-flex;align-items:center}
.ea-done{font-size:13px;color:var(--muted);margin-top:2px}
.ea-done a{color:var(--accent)}
.pnotes{display:grid;gap:4px;border-top:1px dashed var(--line);padding-top:8px}
.pnotes .lbl{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--faint)}
.pnotes .pn{display:flex;gap:8px;align-items:baseline;font-size:14px}
.pnotes .pn .d{font:12px var(--mono);color:var(--faint);white-space:nowrap}
.pnotes .pn .tx{white-space:pre-wrap;overflow-wrap:anywhere;flex:1}
.pnotes .pn-del{font-size:12px;color:var(--faint);background:none;border:0;cursor:pointer;padding:0 2px}
.pnotes .pn-all{justify-self:start;font:12px var(--sans);color:var(--accent);background:none;border:0;padding:0;cursor:pointer}
.pnotes .pn-new{display:flex;gap:6px;align-items:flex-end}
.pnotes textarea{flex:1;min-width:0;font:14px/1.4 var(--sans);color:var(--ink);background:var(--surface);border:1px solid var(--line);
  border-radius:6px;padding:6px 8px;resize:vertical}
.hstrip{display:flex;gap:4px;flex-wrap:wrap}
.hstrip .c{display:grid;justify-items:center;gap:1px;min-width:34px;padding:3px 4px;border-radius:6px;background:var(--ground);font-size:11px;color:var(--faint)}
.hstrip .c i{font-style:normal;font-weight:700;font-size:13px}
.hstrip .c b{font-weight:500;font-family:var(--mono);font-size:10px}
.hstrip .c.hit{background:var(--accent-soft);color:var(--accent)}
.hstrip .c.miss{background:var(--high-soft);color:var(--high)}
.hstrip .c.now{outline:1px dashed var(--line)}
.hentries{list-style:none;margin:0;padding:0;display:grid;gap:3px;font-size:13px}
.hentries li{display:flex;gap:8px;align-items:baseline}
.hentries .d{font:12px var(--mono);color:var(--faint);min-width:52px}
.hentries button{font:12px var(--sans);color:var(--faint);background:none;border:0;text-decoration:underline;cursor:pointer;padding:0;margin-left:auto}
.hentries .more{color:var(--faint);font-size:12px}
.hboard{display:grid;gap:4px;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:8px 12px}
.hboard div{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-size:14px}
.hboard .mk{font-weight:700;width:14px}
.hboard .hit .mk{color:var(--accent)}
.hboard .miss .mk{color:var(--high)}
.hboard .nm{font-weight:600}
.hboard .v{font:12px var(--mono);color:var(--muted)}
.primary{font:600 14px var(--sans);color:var(--surface);background:var(--accent);border:0;border-radius:8px;padding:8px 14px;cursor:pointer}
.nextlist{display:grid;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.nextlist .nx{display:grid;grid-template-columns:1fr auto;gap:2px 10px;padding:9px 14px;border-top:1px solid var(--line);font-size:14px}
.nextlist .nx:first-child{border-top:0}
.nextlist .nx small{color:var(--faint);font-size:12px}
.pick{grid-column:2/-1;display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:13px}
.pick select{font:14px var(--sans);padding:5px 8px;border-radius:6px;border:1px solid var(--line);background:var(--surface);color:var(--ink);max-width:100%}
.addbox{display:flex;gap:8px;margin-bottom:12px}
.addbox input{flex:1;min-width:0;font:15px var(--sans);color:var(--ink);background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:9px 12px}
.empty{color:var(--muted);padding:28px 16px;text-align:center;background:var(--surface);border:1px dashed var(--line);border-radius:10px}
@media (max-width:480px){.it{grid-template-columns:24px 1fr}.age{grid-column:2;text-align:left}}
@media (prefers-reduced-motion:no-preference){.it{transition:background .15s}.it:hover{background:var(--ground)}}
</style>
<div class="wrap">
  <nav class="apps" aria-label="Pages"><a href="#tray" id="to-tray">📥 In-tray</a><a href="#next" id="to-next">✅ Next actions</a><a href="#waiting" id="to-wait">🕓 Waiting for</a><a href="#habits" id="to-habits">🔁 Habits</a><a href="#projects" id="to-proj">🎯 Projects</a><a href="#someday" id="to-someday">💭 Someday / maybe</a></nav>
  <div id="wait-view" hidden>
    <header class="head">
      <h1>Waiting for</h1>
      <div class="sum" id="wsum"></div>
      <div class="chips" id="wchips" aria-label="Filter by source"></div>
    </header>
    <main id="wout"></main>
  </div>
  <div id="next-view" hidden>
    <header class="head">
      <h1>Next actions</h1>
      <div class="sum" id="nsum"></div>
      <div class="chips" id="nchips" aria-label="Filter by source"></div>
    </header>
    <main id="nout"></main>
  </div>
  <div id="someday-view" hidden>
    <header class="head">
      <h1>Someday / maybe</h1>
      <div class="sum" id="ssum"></div>
      <div class="chips" id="schips" aria-label="Filter by source"></div>
    </header>
    <main id="sout"></main>
  </div>
  <div id="habits-view" hidden>
    <header class="head">
      <h1>Habits</h1>
      <div class="sum" id="hsum"></div>
    </header>
    <main id="hout"></main>
  </div>
  <div id="proj-view" hidden>
    <header class="head">
      <h1>Projects</h1>
      <div class="sum" id="psum"></div>
    </header>
    <main id="pout"></main>
  </div>
  <div id="tray-view">
  <header class="head">
    <h1>In-tray</h1>
    <div class="sum" id="sum"></div>
    <div class="gen" id="gen"></div>
  </header>
  <div class="tools">
    <nav class="views" id="views" aria-label="View"></nav>
    <div class="row1">
      <input id="q" type="search" placeholder="Search titles, senders, notes…" aria-label="Search">
      <div class="seg" role="group" aria-label="Group by">
        <button id="g-kind" data-g="kind">Kind</button><button id="g-day" data-g="day">Day</button><button id="g-source" data-g="source">Source</button>
      </div>
    </div>
    <div class="chips" id="chips" aria-label="Filter by source"></div>
  </div>
  <main id="out"></main>
  </div>
</div>
<div class="toast" id="toast" role="status" hidden><span id="toast-msg"></span><button id="undo">Undo</button></div>
<script type="application/json" id="data">__DATA__</script>
<script>
(async function(){
  let D = JSON.parse(document.getElementById('data').textContent);  // replaced by fresh data from Drive when it loads
  const all = D.items;
  let NOW = Date.now();
  const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}},
                 set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
  let group = store.get('gtd.group') || 'kind', source = '', q = '', view = 'inbox';

  // Triage choices live in the page's database (decisions/<item id> = {decision, at});
  // `gtd decide` later writes them into the items themselves.
  const onLists = (ev, fn) => ['out', 'sout', 'nout', 'wout', 'pout', 'hout'].forEach(id => document.getElementById(id).addEventListener(ev, fn));
  const VIEWS = [['inbox','In-tray'], ['later','Later'], ['reference','Archive'], ['trash','Trash']];
  const ACTIONS = {done:'✓ Done', next:'✅ Next', waiting:'🕓 Waiting', trash:'🗑 Trash', later:'⏳ Later', someday:'💭 Someday', reference:'🗄 Archive', inbox:'↩ Back to in-tray'};
  const DONE = {done:'Done', next:'Moved to Next actions', waiting:'Moved to Waiting for', trash:'Moved to Trash', later:'Saved for later', someday:'Moved to Someday / maybe', reference:'Archived for reference', inbox:'Back in the in-tray'};
  const decided = {}, edits = {};
  let editing = '', picking = '', filing = '', newCatFor = '', whoFor = '', reading = '', eaFor = '';
  // 📊 earnings analysis: starts a Claude session (Claude Code Remote connector) that runs the earnings-analysis skill;
  // analyses/<item id> = {what, session, url, at} remembers it so the item links to the result
  const analyses = {}, eaErr = {};
  const eaPrompt = (it, what) => {
    const extra = [it.note, it.snippet, it.url].filter(Boolean).join('\n');
    return `Use my earnings-analysis skill (anthropic-skills:earnings-analysis) to analyze the most recent quarterly earnings of: ${what}.\n`
      + `Find the earnings press release, slides and call transcript yourself (the Quartr connector if you have it, else the company's investor-relations site), `
      + `run the skill's document check, then produce its HTML report and publish it as an artifact. Reply at the end with the artifact link.`
      + (extra ? `\n\nContext from my GTD list item "${it.title}":\n${extra}` : '');
  };
  const chatLink = (it, what) => 'https://claude.ai/new?q=' + encodeURIComponent(eaPrompt(it, what));
  const mcpP = (async () => { try { return window.claude ? await window.claude.use('mcp') : null; } catch (e) { return null; } })();
  const categories = new Set();  // archive categories: from the page's database + those already used
  const waitOf = it => (decided[it.id] && decided[it.id].waiting_on !== undefined ? decided[it.id].waiting_on : it.waiting_on) || '';
  const waitingAge = it => { const d = decided[it.id], t = Date.parse((d && d.decision === 'waiting' && d.at) || it.waiting_since || it.at);
    const days = Math.max(0, Math.floor((Date.now() - t) / 864e5)); return days < 1 ? 'since today' : `waiting ${days}d`; };
  const catOf = it => (decided[it.id] && decided[it.id].category) || it.category || '';
  const allCategories = () => [...new Set([...categories, ...all.map(catOf).filter(Boolean)])].sort((a, b) => a.localeCompare(b));
  const statusOf = it => (decided[it.id] && decided[it.id].decision) || it.status;
  const prioOf = it => (decided[it.id] && decided[it.id].priority !== undefined ? decided[it.id].priority : it.priority) || '';
  const byPrio = (a, b) => (prioOf(b) === 'high') - (prioOf(a) === 'high');  // priority first, otherwise keep the order
  // Appointment changes from the Edit form live in edits/<item id> = {start, end, location, summary, at}
  const pad = n => String(n).padStart(2, '0');
  const localIso = d => `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  function gcalLink(c){
    const f = s => s.replace(/[-:]/g, '').slice(0, 13) + '00';
    return 'https://calendar.google.com/calendar/render?' + new URLSearchParams({action:'TEMPLATE', text:c.summary || 'Appointment',
      dates:f(c.start) + '/' + f(c.end), ctz:c.timezone, location:c.location || '', details:'(captured in GTD inbox)'});
  }
  function calOf(it){
    const e = edits[it.id], c = it.calendar;
    if (!e) return c;
    const merged = {...(c || {timezone: 'UTC', location: ''}), ...e, status: 'proposed'};
    merged.add_link = gcalLink(merged);
    return merged;
  }
  let db = null;
  try { db = window.claude && await window.claude.use('db'); } catch (e) { db = null; }

  const hrs = it => (NOW - Date.parse(it.at)) / 36e5;
  const age = h => h < 1 ? Math.max(1, Math.round(h*60)) + 'm' : h < 48 ? Math.round(h) + 'h' : Math.round(h/24) + 'd';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmtDay = d => d.toLocaleDateString(undefined, {weekday:'short', day:'numeric', month:'short'});

  const KINDS = [
    ['attention','Needs attention', it => prioOf(it) === 'high'],
    ['appointments','Appointments', it => !!calOf(it)],
    ['notes','Notes & to-dos', it => ['text','message','image','file','audio'].includes(it.channel) && ['telegram','email-to-self','cli','claude'].includes(it.via)],
    ['research','Research to read', it => it.tags.includes('research')],
    ['pubs','Publications', it => it.tags.includes('read-later')],
    ['videos','Videos & podcasts', it => ['youtube','podcast'].includes(it.channel)],
    ['other','Other', () => true],
  ];
  const kindOf = it => KINDS.find(k => k[2](it))[0];

  // Where am I: the phone's time zone, so "Friday 3pm" is read as local time at the next refresh
  const phoneTz = (() => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { return ''; } })();
  if (db && phoneTz && phoneTz !== D.here) {
    db.doc('settings/here').set({timezone: phoneTz, at: new Date().toISOString()}).catch(() => {});
  }
  const hereLabel = z => (z || '').split('/').pop().replace(/_/g, ' ');
  let live = '';  // how fresh the data is: '' (as published), 'live', 'loading', or an error note
  function drawGen(){
    document.getElementById('gen').textContent =
      'Updated ' + new Date(D.generated).toLocaleString(undefined, {weekday:'short', hour:'2-digit', minute:'2-digit'}) +
      (D.here ? ' · times in ' + hereLabel(D.here) + (phoneTz && phoneTz !== D.here ? ' → ' + hereLabel(phoneTz) + ' from next refresh' : '') : '') +
      (live === 'loading' ? ' · checking for newer…' : live && live !== 'live' ? ' · ' + live : '') +
      (db ? '' : ' · read-only here: open it on claude.ai to sort items');
  }
  drawGen();

  function drawSummary(){
    const items = all.filter(it => statusOf(it) === 'inbox');
    const oldest = items.reduce((m, it) => Math.max(m, hrs(it)), 0);
    const stale = items.filter(it => hrs(it) > 48).length;
    document.getElementById('sum').innerHTML =
      `<span><b>${items.length}</b> in the tray</span>` +
      (items.length ? `<span${oldest > 48 ? ' class="warn"' : ''}>oldest <b>${age(oldest)}</b></span>` : '') +
      (stale ? `<span class="warn"><b>${stale}</b> waiting over 2 days</span>` : '') +
      `<span><b>${items.filter(it => prioOf(it) === 'high').length}</b> need attention</span>`;
    document.getElementById('views').innerHTML = VIEWS.map(([v, l]) => {
      const n = all.filter(it => statusOf(it) === v).length;
      return (v === 'trash' && !n && view !== 'trash') ? '' :
        `<button data-v="${v}" aria-pressed="${v === view}">${l}<span class="n">${n}</span></button>`;
    }).join('');
  }
  document.getElementById('views').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; view = b.dataset.v; source = ''; render();
  });

  const chips = document.getElementById('chips');
  let counts = {};
  function drawChips(){
    counts = {};
    const items = all.filter(it => statusOf(it) === view);
    items.forEach(it => counts[it.source] = (counts[it.source] || 0) + 1);
    const prio = items.filter(it => prioOf(it) === 'high').length;
    if (source && (source === '⭐ Priority' ? !prio : !counts[source])) source = '';
    chips.innerHTML = [['', 'All', items.length], ...(prio ? [['⭐ Priority', '⭐ Priority', prio]] : []), ...Object.entries(counts).sort((a,b) => b[1]-a[1]).map(([s,n]) => [s,s,n])]
      .map(([v,l,n]) => `<button class="chip" data-s="${esc(v)}" aria-pressed="${v === source}">${esc(l)}<span class="n">${n}</span></button>`).join('');
  }
  chips.addEventListener('click', e => { const b = e.target.closest('.chip'); if (!b) return; source = b.dataset.s; drawChips(); draw(); });

  document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => {
    group = b.dataset.g; store.set('gtd.group', group); draw();
  }));
  document.getElementById('q').addEventListener('input', e => { q = e.target.value.trim().toLowerCase(); draw(); });

  // ---- triage ----
  const toast = document.getElementById('toast');
  let undo = null, toastTimer = 0;
  function say(msg, undoFn){
    document.getElementById('toast-msg').textContent = msg;
    undo = undoFn; document.getElementById('undo').hidden = !undoFn;
    toast.hidden = false; clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; undo = null; }, 6000);
  }
  document.getElementById('undo').addEventListener('click', () => { const u = undo; toast.hidden = true; undo = null; if (u) u(); });

  async function decide(it, decision, quiet, extra){
    if (it.pending) {  // typed on the page, not synced yet: change what will be created
      const cur = addDocs.find(([id]) => 'add:' + id === it.id); if (!cur) return;
      const ref = db.doc('adds/' + cur[0]), before = {...cur[1]};
      try { await ref.set({...before, status: decision, ...(extra || {})}); }
      catch (e) { say('Couldn’t save that. Try again.'); return; }
      if (!quiet) say(extra && extra.project ? `Filed under ${extra.project}: ${it.title}` : extra && extra.category ? `Archived in ${extra.category}: ${it.title}` : `${DONE[decision]}: ${it.title}`,
                      () => ref.set(before));
      return;
    }
    const before = decided[it.id];
    decided[it.id] = {decision, at: new Date().toISOString(), ...(before && before.project ? {project: before.project} : {}),
                      ...(before && before.priority !== undefined ? {priority: before.priority} : {}), ...(extra || {})};
    render();
    try {
      await db.doc('decisions/' + it.id).set(decided[it.id]);
    } catch (e) {
      if (before) decided[it.id] = before; else delete decided[it.id];
      render();
      say(e && e.code === 'quota_exceeded' ? 'Storage is full: ask Claude to apply your decisions.' : 'Couldn’t save that. Try again.');
      return;
    }
    if (!quiet) {
      const prev = before ? before.decision : it.status;
      say(extra && extra.project ? (decision === 'next' ? `Next action for ${extra.project}: ${it.title}` : `Filed under ${extra.project}: ${it.title}`)
          : extra && extra.category ? `Archived in ${extra.category}: ${it.title}` : `${DONE[decision]}: ${it.title}`,
          () => decide(it, prev, true));
    }
  }
  onLists('click', e => {
    const rb = e.target.closest('.readbtn');
    if (rb) { reading = reading === rb.dataset.id ? '' : rb.dataset.id; render(); }
  });
  onLists('click', async e => {
    if (!db) return;
    const ed = e.target.closest('.cal-edit');
    if (ed) { editing = editing === ed.dataset.id ? '' : ed.dataset.id; render(); return; }
    if (e.target.closest('.cal-cancel')) { editing = ''; render(); return; }
    const sv = e.target.closest('.cal-save');
    if (sv) {
      const form = sv.closest('.cal-form'), it = all.find(x => x.id === sv.dataset.id), c = calOf(it);
      const get = n => form.querySelector(`[name=${n}]`).value.trim();
      if (!get('day') || !get('time')) { say('Pick a day and a time.'); return; }
      const start = `${get('day')}T${get('time')}`;
      const length = c && c.end ? Date.parse(c.end) - Date.parse(c.start) : 36e5;
      const change = {start, end: localIso(new Date(Date.parse(start) + (length > 0 ? length : 36e5))),
                      location: get('location'), summary: get('summary'), at: new Date().toISOString()};
      const before = edits[it.id];
      edits[it.id] = change; editing = ''; render();
      try { await db.doc('edits/' + it.id).set(change); say('Appointment updated: ' + (change.summary || it.title)); }
      catch (err) { if (before) edits[it.id] = before; else delete edits[it.id]; render(); say('Couldn’t save that. Try again.'); }
      return;
    }
    const tc = e.target.closest('.to-cat');
    if (tc) { filing = filing === tc.dataset.id ? '' : tc.dataset.id; picking = ''; render(); return; }
    const tp = e.target.closest('.to-proj');
    if (tp) { picking = picking === tp.dataset.id ? '' : tp.dataset.id; render(); return; }
    if (e.target.closest('.pick-cancel')) { picking = ''; filing = ''; newCatFor = ''; whoFor = ''; eaFor = ''; render(); return; }
    const ea = e.target.closest('button.ea');
    if (ea) { eaFor = eaFor === ea.dataset.id ? '' : ea.dataset.id; render();
      const box = document.querySelector(`.ea-what[data-id="${CSS.escape(ea.dataset.id)}"]`); if (box) box.focus(); return; }
    const eg = e.target.closest('.ea-go');
    if (eg) { const it = all.find(x => x.id === eg.dataset.id); if (it) runEarnings(it); return; }
    const tw = e.target.closest('.to-who');
    if (tw) { whoFor = whoFor === tw.dataset.id ? '' : tw.dataset.id; render();
      const box = document.querySelector(`.who-new[data-id="${CSS.escape(tw.dataset.id)}"]`); if (box) box.focus(); return; }
    const ws = e.target.closest('.who-save');
    if (ws) { saveWho(ws.dataset.id); return; }
    const ns = e.target.closest('.cat-new-save');
    if (ns) { saveNewCategory(ns.dataset.id); return; }
    const pr = e.target.closest('button.star');
    if (pr) {
      const it = all.find(x => x.id === pr.dataset.id); if (!it) return;
      const was = prioOf(it), now = was === 'high' ? '' : 'high';
      await decide(it, statusOf(it), true, {priority: now});
      say(now ? `⭐ Priority: ${it.title}` : `Not a priority any more: ${it.title}`, () => decide(it, statusOf(it), true, {priority: was}));
      return;
    }
    const b = e.target.closest('.act'); if (!b || !b.dataset.d) return;
    const it = all.find(x => x.id === b.dataset.id); if (it) decide(it, b.dataset.d);
  });

  if (db) {
    db.collection('decisions').onSnapshot(snap => {
      for (const k of Object.keys(decided)) delete decided[k];
      snap.docs.forEach(d => { const v = d.data(); if (v && ACTIONS[v.decision]) decided[d.id] = v; });
      render();
    }, () => { db = null; render(); });
    db.collection('analyses').onSnapshot(snap => {
      for (const k of Object.keys(analyses)) delete analyses[k];
      snap.docs.forEach(d => { const v = d.data(); if (v && v.what) analyses[d.id] = v; }); render();
    }, () => {});
    db.collection('categories').onSnapshot(snap => {
      categories.clear(); snap.docs.forEach(d => { const v = d.data(); if (v && v.name) categories.add(v.name); }); render();
    }, () => {});
    db.collection('adds').onSnapshot(snap => { addDocs = snap.docs.map(d => [d.id, d.data()]); injectAdds(); render(); }, () => {});
  }
  let addDocs = [];
  function injectAdds(){
      for (let i = all.length - 1; i >= 0; i--) if (all[i].pending) all.splice(i, 1);
      addDocs.forEach(([id, v]) => { if (v && v.text) all.unshift({id: 'add:' + id, status: v.status || 'someday', pending: true,
        title: v.text, icon: v.status === 'next' ? '✅' : v.status === 'waiting' ? '🕓' : '💭', waiting_on: v.waiting_on || '', category: v.category || '', waiting_since: v.at || '', channel: 'text', via: 'page', source: 'In-tray page', url: '', at: v.at || new Date().toISOString(),
        who: '', note: '', snippet: '', tags: v.project ? [slug(v.project)] : [], priority: v.priority || '', calendar: null}); });
  }
  if (db) {
    db.collection('edits').onSnapshot(snap => {
      for (const k of Object.keys(edits)) delete edits[k];
      snap.docs.forEach(d => { const v = d.data(); if (v && v.start) edits[d.id] = v; });
      render();
    }, () => {});
  }

  function eaBlock(it){
    const a = analyses[it.id];
    const started = a ? `<div class="ea-done">📊 Earnings analysis of <b>${esc(a.what)}</b> started ${esc(new Date(a.at).toLocaleDateString(undefined, {day: 'numeric', month: 'short'}))} ·
      <a href="${esc(a.url)}" target="_blank" rel="noopener">open the session</a></div>` : '';
    const er = eaErr[it.id];
    const failed = er ? `<div class="ea-err">Couldn’t start it: Claude Code Remote’s <code>${esc(er.step)}</code> was refused (<code>${esc(er.code)}</code>${er.message ? ': ' + esc(er.message.slice(0, 160)) : ''}).
      Tools this page may use there: ${er.tools.length ? er.tools.map(t => `<code>${esc(t)}</code>`).join(', ') : 'none listed'}.
      <a href="${esc(chatLink(it, er.what))}" target="_blank" rel="noopener">Open it in a new Claude chat instead →</a></div>` : '';
    if (eaFor !== it.id) return started + failed;
    const guess = it.title.replace(/\b(earnings|results|review|analysis|call|transcript|q[1-4]|fy\d+)\b/gi, '').replace(/\s{2,}/g, ' ').trim() || it.title;
    return started + failed + `<div class="pick ea-form"><input class="ea-what" data-id="${esc(it.id)}" value="${esc(guess)}" aria-label="Company or ticker" placeholder="Company or ticker, e.g. Lumentum (LITE)"
        style="flex:1;min-width:0;font:15px var(--sans);padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--ink)">
      <button class="act ea-go" data-id="${esc(it.id)}">Run earnings analysis</button><a class="act ea-chat" data-id="${esc(it.id)}" href="${esc(chatLink(it, guess))}" target="_blank" rel="noopener">Open in a chat</a><button class="act pick-cancel">Cancel</button></div>`;
  }
  async function runEarnings(it){
    const box = document.querySelector(`.ea-what[data-id="${CSS.escape(it.id)}"]`), what = (box && box.value || '').trim();
    if (!what) { if (box) box.focus(); return; }
    const m = await mcpP;
    if (!m) { say('Open this page on claude.ai to start an analysis.'); return; }
    eaFor = ''; render(); say(`Starting an earnings analysis of ${what}…`);
    const prompt = eaPrompt(it, what);
    delete eaErr[it.id];
    let step = 'fire_trigger', sid = '';
    try {
      // 1st choice: fire the saved routine (settings/earnings.trigger_id) — scheduled-task tools are open to pages
      let trig = '';
      try { const d = await db.doc('settings/earnings').get(); trig = ((d && d.data && d.data()) || {}).trigger_id || ''; } catch (e) {}
      let fired = false;
      if (trig) {
        try {
          const r = await m.callTool('Claude Code Remote', 'fire_trigger', {trigger_id: trig, text: prompt});
          const pl = r.payload || {};
          sid = pl.session_id || (pl.session && pl.session.id) || (pl.run && pl.run.session_id) || '';
          fired = true;
        } catch (e) { if (!['blocked_by_policy', 'not_in_manifest', 'approval_required'].includes(e && e.code)) throw e; }
      }
      if (!fired) {  // 2nd choice: start a session directly, where this account allows it
        step = 'list_environments';
        const envs = await m.callTool('Claude Code Remote', 'list_environments', {});
        const list = ((envs.payload || {}).environments) || [];
        const env = (list.find(e => e.name === 'Default') || list[0] || {}).environment_id;
        step = 'create_session';
        const r = await m.callTool('Claude Code Remote', 'create_session', {prompt, title: 'Earnings analysis: ' + what, ...(env ? {environment_id: env} : {})});
        const pl = r.payload || {}; sid = pl.session_id || pl.id || (pl.session && pl.session.id) || '';
      }
      const entry = {what, session: sid, url: sid ? 'https://claude.ai/code/' + sid : 'https://claude.ai/code', at: new Date().toISOString()};
      analyses[it.id] = entry; render();
      try { await db.doc('analyses/' + it.id).set(entry); } catch (e) {}
      say(`📊 Earnings analysis of ${what} started — you'll get a notification when the report is ready`);
    } catch (e) {
      // say exactly what was refused, and what this viewer may use, so it can be fixed
      let tools = [];
      try { const lt = await m.listTools('Claude Code Remote'); tools = ((lt.servers || [])[0] || {}).tools || []; } catch (e2) {}
      eaErr[it.id] = {what, step, code: (e && e.code) || 'error', message: (e && e.message) || '', tools: tools.map(t => t.name || t).filter(Boolean)};
      render();
    }
  }

  function row(it){
    const h = hrs(it);
    const titleHtml = it.url ? `<a class="t" href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.title)}</a>` : `<span class="t">${esc(it.title)}</span>`;
    const links = [it.gmail && it.gmail !== it.url ? `<a href="${esc(it.gmail)}" target="_blank" rel="noopener">✉ Gmail</a>` : '',
                   it.body ? `<button class="readbtn" data-id="${esc(it.id)}" aria-expanded="${reading === it.id}">📖 ${reading === it.id ? 'Close' : 'Read'}</button>` : ''].filter(Boolean).join('');
    const meta = [it.who, it.source].filter(Boolean).map(esc).join(' · ') + (links ? `<span class="links">${links}</span>` : '');
    const tags = [...(prioOf(it) === 'low' ? ['<span class="tag">low</span>'] : []),
                  ...(statusOf(it) === 'waiting' ? [`<span class="tag">🕓 ${waitOf(it) ? 'waiting on ' + esc(waitOf(it)) : 'waiting'} · ${waitingAge(it)}</span>`] : []),
                  ...(catOf(it) && statusOf(it) === 'reference' ? [`<span class="tag">🗄 ${esc(catOf(it))}</span>`] : []),
                  ...it.tags.map(t => `<span class="tag">${esc(t)}</span>`)].join('');
    let cal = '';
    const c = calOf(it);
    if (c) {
      const when = new Date(c.start);
      const label = when.toLocaleString(undefined, {weekday:'short', day:'numeric', month:'short'}) + ' ' + c.start.slice(11,16);
      const act = c.status === 'added' ? (c.html_link ? `<a href="${esc(c.html_link)}" target="_blank" rel="noopener">On your calendar ✓</a>` : 'On your calendar ✓')
                                       : `<a href="${esc(c.add_link)}" target="_blank" rel="noopener">Add to Google Calendar</a>`;
      const edit = db ? `<button class="cal-edit" data-id="${esc(it.id)}">✎ Edit</button>` : '';
      cal = `<div class="cal">📅 <b>${esc(label)}</b><span>${esc([c.timezone.split('/').pop().replace('_',' '), c.location].filter(Boolean).join(' · '))}</span>${act}${edit}</div>`;
      if (editing === it.id) cal += `<div class="cal-form" data-id="${esc(it.id)}">
        <label class="wide">What<input name="summary" value="${esc(c.summary || it.title)}"></label>
        <label>Day<input type="date" name="day" value="${esc(c.start.slice(0,10))}" required></label>
        <label>Time<input type="time" name="time" value="${esc(c.start.slice(11,16))}" required></label>
        <label class="wide">Where<input name="location" value="${esc(c.location)}" placeholder="Address or place (optional)"></label>
        <div class="btns"><button class="act save cal-save" data-id="${esc(it.id)}">Save</button><button class="act cal-cancel">Cancel</button></div></div>`;
    }
    const st = statusOf(it);
    const acts = db ? `<div class="acts">${Object.keys(ACTIONS).filter(d => d !== st && !(st === 'trash' && d !== 'inbox') && (d !== 'done' || st === 'next' || st === 'waiting') && !(d === 'trash' && st === 'next'))
      .map(d => d === 'reference' ? `<button class="act reference to-cat" data-id="${esc(it.id)}">${ACTIONS[d]} ▾</button>`
                                  : `<button class="act ${d}" data-id="${esc(it.id)}" data-d="${d}">${ACTIONS[d]}</button>`).join('')}${st === 'reference' ? `<button class="act to-cat" data-id="${esc(it.id)}">🏷 Category ▾</button>` : ''}${st === 'waiting' ? `<button class="act to-who" data-id="${esc(it.id)}">👤 ${waitOf(it) ? 'Change who' : 'Who?'}</button>` : ''}${st !== 'trash' ? `<button class="act to-proj" data-id="${esc(it.id)}">📁 Project</button>` : ''}</div>` +
      (filing === it.id ? `<div class="pick"><select data-id="${esc(it.id)}" class="cat-pick"><option value="">Archive under…</option>
        ${allCategories().map(c => `<option value="${esc(c)}"${c === catOf(it) ? ' selected' : ''}>${esc(c)}</option>`).join('')}
        <option value="__none">No category</option><option value="__new">➕ New category…</option></select><button class="act pick-cancel">Cancel</button></div>` : '') +
      (whoFor === it.id ? `<div class="pick"><input class="who-new" data-id="${esc(it.id)}" value="${esc(waitOf(it))}" placeholder="Waiting on who? (e.g. Dr Tan, HR)" aria-label="Waiting on" style="flex:1;min-width:0;font:15px var(--sans);padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--ink)">
        <button class="act who-save" data-id="${esc(it.id)}">Save</button><button class="act pick-cancel">Cancel</button></div>` : '') +
      (newCatFor === it.id ? `<div class="pick"><input class="cat-new" data-id="${esc(it.id)}" placeholder="New category name" aria-label="New category name" style="flex:1;min-width:0;font:15px var(--sans);padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--ink)">
        <button class="act cat-new-save" data-id="${esc(it.id)}">Save</button><button class="act pick-cancel">Cancel</button></div>` : '') +
      (picking === it.id ? `<div class="pick"><select data-id="${esc(it.id)}" class="proj-pick"><option value="">File under project…</option>
        ${activeProjects().map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('')}
        <option value="__new">➕ New project from this…</option></select><button class="act pick-cancel">Cancel</button></div>` : '') : '';
    const title = c && c.summary ? (it.url ? `<a class="t" href="${esc(it.url)}" target="_blank" rel="noopener">${esc(c.summary)}</a>` : `<span class="t">${esc(c.summary)}</span>`) : titleHtml;
    return `<article class="it ${esc(prioOf(it))}"><div class="ic" aria-hidden="true">${esc(it.icon)}</div>
      <div class="main"><div class="trow">${title}${db && statusOf(it) !== 'trash' ? `<button class="star${prioOf(it) === 'high' ? ' on' : ''}" data-id="${esc(it.id)}" aria-pressed="${prioOf(it) === 'high'}" aria-label="Priority" title="Priority">${prioOf(it) === 'high' ? '★' : '☆'}</button>` : prioOf(it) === 'high' ? '<span class="star on" aria-label="Priority">★</span>' : ''}${db && statusOf(it) !== 'trash' ? `<button class="ea" data-id="${esc(it.id)}" aria-label="Earnings analysis" title="Earnings analysis">📊</button>` : ''}</div>${eaBlock(it)}${meta ? `<div class="meta">${meta}</div>` : ''}
        ${it.note ? `<div class="note">${esc(it.note)}</div>` : ''}
        ${reading === it.id ? `<div class="body">${esc(it.body)}</div>` : it.snippet ? `<div class="snip">${esc(it.snippet)}</div>` : ''}${cal}
        ${tags ? `<div class="tags">${tags}</div>` : ''}</div>
      <div class="age${h > 48 ? ' stale' : ''}" title="${esc(new Date(it.at).toLocaleString())}">${age(h)}</div>${acts}</article>`;
  }

  const EMPTY = {inbox: 'The tray is empty. Inbox zero.', later: 'Nothing saved for later.',
                 reference: 'Nothing archived yet.', trash: 'Trash is empty.',
                 someday: 'Nothing here yet — things you might do one day, but not now.'};
  function draw(){
    document.querySelectorAll('.seg button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.g === group)));
    const items = all.filter(it => statusOf(it) === view);
    const shown = items.filter(it => (!source || (source === '⭐ Priority' ? prioOf(it) === 'high' : it.source === source)) &&
      (!q || [it.title, it.who, it.note, it.snippet, it.tags.join(' '), it.source].join(' ').toLowerCase().includes(q)));
    const out = document.getElementById('out');
    const addbox = '';
    if (!shown.length) { out.innerHTML = addbox + `<div class="empty">${items.length ? 'Nothing matches this search or filter.' : EMPTY[view]}</div>`; return; }
    let groups;
    if (view === 'reference') {
      const cats = [...new Set(shown.map(it => catOf(it) || 'No category'))].sort((a, b) => a === 'No category' ? 1 : b === 'No category' ? -1 : a.localeCompare(b));
      groups = cats.map(c => ['🗄 ' + c, shown.filter(it => (catOf(it) || 'No category') === c)]);
    } else if (group === 'kind') groups = KINDS.map(([k, label]) => [label, shown.filter(it => kindOf(it) === k)]);
    else if (group === 'source') groups = Object.keys(counts).map(s => [s, shown.filter(it => it.source === s)]);
    else {
      const byDay = new Map();
      shown.forEach(it => { const d = fmtDay(new Date(it.at)); byDay.set(d, [...(byDay.get(d) || []), it]); });
      groups = [...byDay.entries()];
    }
    out.innerHTML = addbox + groups.filter(g => g[1].length).map(([label, list]) =>
      `<section><h2>${esc(label)} <span class="n">${list.length}</span></h2><div class="list">${list.map(row).join('')}</div></section>`).join('');
  }
  // ================= Projects =================
  // projects/<id> = {name, kind: 'oneoff'|'recurring', goal, next: {text, when}, status: 'active'|'done',
  //                  target: {amount, max, unit: 'min'|'sessions'|'books', period: 'week'|'month'}, created, updated}
  // logs/<auto>   = {project, amount, at, note}   (one document per session / book: no counters)
  const projects = {}, logs = {};
  let pform = null, doneFor = '', fileAfterCreate = '', otherFor = '', deleteArmed = false;
  const slug = name => 'project:' + String(name).toLowerCase().split(/\s+/).filter(Boolean).join('-');
  const isHabit = p => p.kind === 'recurring';
  const activeProjects = () => Object.values(projects).filter(p => p.status !== 'done' && !isHabit(p)).sort((a, b) => a.name.localeCompare(b.name));
  const UNITS = {min: ['min', 'minutes'], sessions: ['session', 'sessions'], books: ['book', 'books']};
  const QUICK = {min: [20, 30, 45, 60], sessions: [1], books: [1]};

  function periodStart(period, d = new Date()){
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    if (period === 'month') x.setDate(1); else x.setDate(x.getDate() - ((x.getDay() + 6) % 7));  // Monday
    return x;
  }
  function periodEnd(period){
    const s = periodStart(period), e = new Date(s);
    if (period === 'month') e.setMonth(e.getMonth() + 1); else e.setDate(e.getDate() + 7);
    return e;
  }
  const logsFor = (p, since) => Object.entries(logs).filter(([, l]) => l.project === p.id && Date.parse(l.at) >= since)
    .sort((a, b) => Date.parse(b[1].at) - Date.parse(a[1].at));

  function whenLabel(w){
    if (!w) return ['', ''];
    const d = new Date(w.length > 10 ? w : w + 'T00:00'), today = new Date(); today.setHours(0, 0, 0, 0);
    const day = new Date(d); day.setHours(0, 0, 0, 0);
    const diff = Math.round((day - today) / 864e5);
    const txt = (diff === 0 ? 'Today' : diff === 1 ? 'Tomorrow' : diff === -1 ? 'Yesterday'
      : d.toLocaleDateString(undefined, {weekday: 'short', day: 'numeric', month: 'short'})) + (w.length > 10 ? ' ' + w.slice(11, 16) : '');
    return [txt, diff < 0 || (diff === 0 && w.length > 10 && d < new Date()) ? 'over' : diff === 0 ? 'today' : ''];
  }
  function calLink(p){
    const w = p.next && p.next.when; if (!w || w.length <= 10) return '';
    const end = localIso(new Date(Date.parse(w) + 36e5));
    return gcalLink({summary: `${p.next.text} (${p.name})`, start: w, end, timezone: D.here || phoneTz || 'UTC', location: ''});
  }

  const projectOf = it => { const d = decided[it.id]; if (d && d.project) return d.project;
    const p = Object.values(projects).find(p => it.tags.includes(slug(p.name))); return p ? p.name : ''; };
  const linkedNext = p => all.filter(it => statusOf(it) === 'next' && projectOf(it) === p.name);
  function linkedBlock(p){
    const l = linkedNext(p); if (!l.length) return '';
    return `<div class="nlinked">${l.map(it => `<div class="nl"><span>☐ ${esc(it.title)}</span>${db ? `<button class="act done" data-id="${esc(it.id)}" data-d="done">✓ Done</button>` : ''}</div>`).join('')}</div>`;
  }
  function nextBlock(p){
    return nextMain(p) + linkedBlock(p);
  }
  function nextMain(p){
    const n = p.next || {};
    if (doneFor === p.id) return `<div class="pform" data-p="${esc(p.id)}">
      <label class="wide">Next action<input name="text" placeholder="The very next physical step" required></label>
      <label>When<input type="datetime-local" name="when"></label>
      <div class="btns"><button class="primary pn-save" data-p="${esc(p.id)}">Save next action</button><button class="act pn-cancel">Cancel</button></div></div>`;
    if (!n.text) return `<div class="next"><span class="lbl">Next</span><span class="goal">No next action yet</span>
      ${db ? `<button class="act p-done" data-p="${esc(p.id)}">✅ Next action</button>` : ''}</div>`;
    const [w, cls] = whenLabel(n.when), link = calLink(p);
    return `<div class="next"><span class="lbl">Next</span><span>${esc(n.text)}</span>
      ${w ? `<span class="when ${cls}">${esc(w)}</span>` : '<span class="when">no date</span>'}
      ${link ? `<a href="${esc(link)}" target="_blank" rel="noopener">📅 Add</a>` : ''}
      ${db ? `<button class="act p-done" data-p="${esc(p.id)}">✓ Done → next</button>` : ''}</div>`;
  }

  // progress notes: projects/<id>.notes = [{text, at}], newest first
  const noteDraft = {}, notesOpen = new Set();
  function notesBlock(p){
    const notes = p.notes || [], open = notesOpen.has(p.id), shown = open ? notes : notes.slice(0, 3);
    if (!notes.length && !db) return '';
    const day = at => new Date(at).toLocaleDateString(undefined, {weekday: 'short', day: 'numeric', month: 'short'});
    return `<div class="pnotes"><span class="lbl">Progress notes${notes.length ? ` (${notes.length})` : ''}</span>
      ${shown.map(n => `<div class="pn"><span class="d">${esc(day(n.at))}</span><span class="tx">${esc(n.text)}</span>
        ${db ? `<button class="pn-del" data-p="${esc(p.id)}" data-at="${esc(n.at)}" aria-label="Delete note">✕</button>` : ''}</div>`).join('')}
      ${notes.length > 3 ? `<button class="pn-all" data-p="${esc(p.id)}">${open ? 'Show fewer' : `Show all ${notes.length}`}</button>` : ''}
      ${db ? `<div class="pn-new"><textarea class="pn-text" data-p="${esc(p.id)}" rows="2" placeholder="Where things stand, what you found, what's blocking…">${esc(noteDraft[p.id] || '')}</textarea>
        <button class="act pn-add" data-p="${esc(p.id)}">Add note</button></div>` : ''}</div>`;
  }

  function oneoffCard(p){
    const tag = slug(p.name);
    const filed = all.filter(it => statusOf(it) !== 'next' && (it.tags.includes(tag) || (decided[it.id] && decided[it.id].project === p.name)));
    return `<article class="card"><h3>${esc(p.name)}<span class="per">${p.status === 'done' ? 'done' : 'one-off'}</span></h3>
      <div class="goal"><b>End goal:</b> ${p.goal ? esc(p.goal) : '<i>not set yet — what does done look like?</i>'}</div>
      ${p.status !== 'done' ? nextBlock(p) : ''}
      ${notesBlock(p)}
      ${filed.length ? `<div class="filed"><span class="lbl" style="font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--faint)">Material (${filed.length})</span>
        ${filed.slice(0, 6).map(it => it.url ? `<a href="${esc(it.url)}" target="_blank" rel="noopener">${esc(it.icon)} ${esc(it.title)}</a>` : `<span>${esc(it.icon)} ${esc(it.title)}</span>`).join('')}</div>` : ''}
      ${db ? `<div class="acts" style="grid-column:auto;margin:0"><button class="act p-edit" data-p="${esc(p.id)}">✎ Edit</button>
        <button class="act p-finish" data-p="${esc(p.id)}">${p.status === 'done' ? '↩ Reopen' : '🏁 Project done'}</button></div>` : ''}
    </article>`;
  }

  function formHtml(f){
    const p = f.id ? projects[f.id] : {kind: f.kind || 'oneoff', name: f.name || '', goal: '', next: {}, target: {unit: 'min', period: 'week'}};
    const t = p.target || {unit: 'min', period: 'week'}, rec = false;
    return `<div class="pform" id="pform"><input type="hidden" name="kind" value="oneoff">
      <label class="wide">Name<input name="name" value="${esc(p.name)}" placeholder="${rec ? 'Zone 2 cardio' : 'Research: NVIDIA'}"></label>
      <label class="wide">${rec ? 'Why / goal' : 'End goal — what does done look like?'}<input name="goal" value="${esc(p.goal || '')}" placeholder="${rec ? 'Aerobic base for longevity' : 'Decide buy / pass with a one-page thesis'}"></label>
      ${rec ? `<label>Target<input type="number" min="1" name="amount" value="${esc(t.amount || '')}"></label>
        <label>Stretch (optional)<input type="number" min="1" name="max" value="${esc(t.max || '')}"></label>
        <label>Unit<select name="unit">${Object.keys(UNITS).map(u => `<option value="${u}"${t.unit === u ? ' selected' : ''}>${UNITS[u][1]}</option>`).join('')}</select></label>
        <label>Per<select name="period"><option value="week"${t.period !== 'month' ? ' selected' : ''}>week</option><option value="month"${t.period === 'month' ? ' selected' : ''}>month</option></select></label>` : ''}
      <label class="wide">Next action<input name="next" value="${esc((p.next || {}).text || '')}" placeholder="The very next physical step"></label>
      <label>When<input type="datetime-local" name="when" value="${esc(((p.next || {}).when || '').slice(0, 16))}"></label>
      <div class="btns"><button class="primary pf-save">${f.id ? 'Save' : 'Create project'}</button><button class="act pf-cancel">Cancel</button>
        ${f.id ? `<button class="act trash pf-delete" style="margin-left:auto">${deleteArmed ? 'Tap again to delete' : 'Delete project'}</button>` : ''}</div></div>`;
  }

  function drawProjects(){
    const act = activeProjects(), one = act;
    const done = Object.values(projects).filter(p => p.status === 'done' && !isHabit(p));
    const withNext = act.filter(p => p.next && p.next.text)
      .sort((a, b) => (a.next.when || '9999').localeCompare(b.next.when || '9999'));
    const over = withNext.filter(p => whenLabel(p.next.when)[1] === 'over').length;
    document.getElementById('psum').innerHTML = `<span><b>${one.length}</b> active</span><span>Recurring standards live in <a href="#habits">🔁 Habits</a></span>` +
      (over ? `<span class="warn"><b>${over}</b> overdue</span>` : '') + (db ? '' : '<span>read-only here</span>');
    const out = document.getElementById('pout');
    if (!db && !act.length) { out.innerHTML = '<div class="empty">Open this page on claude.ai to see and edit your projects.</div>'; return; }
    const sec = (label, n, body) => `<section><h2>${esc(label)} <span class="n">${n}</span></h2>${body}</section>`;
    out.innerHTML =
      (pform ? sec(pform.id ? 'Edit project' : 'New project', '', formHtml(pform)) : (db ? `<div><button class="primary" id="p-new">+ New project</button></div>` : '')) +
      (one.length ? sec('Active', one.length, `<div class="pgrid">${one.map(oneoffCard).join('')}</div>`) : '') +
      (done.length ? sec('Done', done.length, `<div class="pgrid">${done.map(oneoffCard).join('')}</div>`) : '') +
      (!act.length && !pform ? '<div class="empty">No projects yet.</div>' : '');
  }

  async function saveProject(id, data){
    const now = new Date().toISOString();
    const ref = id ? db.doc('projects/' + id) : db.collection('projects').doc();
    const body = {...(id ? projects[id] : {created: now, status: 'active'}), ...data, updated: now};
    delete body.id;
    projects[ref.id] = {...body, id: ref.id}; render();
    try { await ref.set(body); return ref.id; }
    catch (e) { say('Couldn’t save the project. Try again.'); return null; }
  }

  ['pout', 'nout'].forEach(id => document.getElementById(id).addEventListener('click', async e => {
    if (!db) return;
    const t = e.target, pid = (t.closest('[data-p]') || {}).dataset?.p;
    if (t.closest('#p-new')) { pform = {kind: 'oneoff'}; render(); return; }
    if (t.closest('.pf-cancel')) { pform = null; fileAfterCreate = ''; render(); return; }
    if (t.closest('.p-edit')) { pform = {id: pid, kind: projects[pid].kind}; render(); window.scrollTo({top: 0}); return; }
    if (t.closest('.pf-delete')) {
      if (!deleteArmed) { deleteArmed = true; render(); setTimeout(() => { if (deleteArmed) { deleteArmed = false; render(); } }, 4000); return; }
      deleteArmed = false;
      const id = pform.id; delete projects[id]; pform = null; render();
      try { await db.doc('projects/' + id).delete(); } catch (err) { say('Couldn’t delete. Try again.'); }
      return;
    }
    if (t.closest('.pf-save')) {
      const f = document.getElementById('pform'), v = n => (f.querySelector(`[name=${n}]`) || {}).value?.trim() || '';
      if (!v('name')) { say('Give the project a name.'); return; }
      const kind = v('kind'), data = {name: v('name'), kind, goal: v('goal'), next: {text: v('next'), when: v('when')}};
      if (kind === 'recurring') {
        if (!(+v('amount') > 0)) { say('Set a target, e.g. 150.'); return; }
        data.target = {amount: +v('amount'), unit: v('unit'), period: v('period'), ...(+v('max') > +v('amount') ? {max: +v('max')} : {})};
      }
      const id = await saveProject(pform.id, data);
      pform = null;
      if (id && fileAfterCreate) { const it = all.find(x => x.id === fileAfterCreate); if (it) decide(it, 'reference', false, {project: data.name}); }
      fileAfterCreate = ''; render();
      return;
    }
    if (t.closest('.pn-add')) {
      const text = (noteDraft[pid] || '').trim();
      if (!text) { const box = document.querySelector(`.pn-text[data-p="${CSS.escape(pid)}"]`); if (box) box.focus(); return; }
      delete noteDraft[pid];
      await saveProject(pid, {notes: [{text, at: new Date().toISOString()}, ...(projects[pid].notes || [])]});
      say('Note added · ' + projects[pid].name);
      return;
    }
    if (t.closest('.pn-all')) { notesOpen.has(pid) ? notesOpen.delete(pid) : notesOpen.add(pid); render(); return; }
    const nd = t.closest('.pn-del');
    if (nd) {
      const before = projects[pid].notes || [];
      await saveProject(pid, {notes: before.filter(n => n.at !== nd.dataset.at)});
      say('Note deleted', () => saveProject(pid, {notes: before}));
      return;
    }
    if (t.closest('.p-done')) { doneFor = pid; render(); return; }
    if (t.closest('.pn-cancel')) { doneFor = ''; render(); return; }
    if (t.closest('.pn-save')) {
      const f = t.closest('.pform'), text = f.querySelector('[name=text]').value.trim(), when = f.querySelector('[name=when]').value;
      const p = projects[pid], prev = p.next && p.next.text;
      doneFor = '';
      await saveProject(pid, {next: {text, when}, ...(prev ? {last_done: {text: prev, at: new Date().toISOString()}} : {})});
      say(prev ? `Done: ${prev}` : 'Next action saved');
      return;
    }
    if (t.closest('.p-finish')) {
      const p = projects[pid];
      await saveProject(pid, {status: p.status === 'done' ? 'active' : 'done', ...(p.status === 'done' ? {} : {finished: new Date().toISOString()})});
      say(p.status === 'done' ? `Reopened ${p.name}` : `🏁 ${p.name} done`);
      return;
    }
    if (t.closest('.p-other-open')) {
      otherFor = pid; render();
      const box = document.querySelector(`.p-other[data-p="${CSS.escape(pid)}"]`); if (box) box.focus();
      return;
    }
    const lg = t.closest('.p-log') || t.closest('.p-other-save');
    if (lg) {
      const p = projects[pid], unit = (p.target || {}).unit;
      let amount = lg.dataset.a;
      if (lg.classList.contains('p-other-save')) {
        amount = (document.querySelector(`.p-other[data-p="${CSS.escape(pid)}"]`) || {}).value;
        otherFor = '';
      }
      amount = +amount; if (!(amount > 0)) { render(); return; }
      const entry = {project: pid, amount, at: new Date().toISOString()};
      const ref = db.collection('logs').doc(); logs[ref.id] = entry; render();
      try { await ref.set(entry); say(`Logged ${amount} ${UNITS[unit] ? UNITS[unit][amount === 1 ? 0 : 1] : ''} · ${p.name}`, async () => {
        delete logs[ref.id]; render(); try { await ref.delete(); } catch (err) {} });
      } catch (err) { delete logs[ref.id]; render(); say('Couldn’t log that. Try again.'); }
      return;
    }
    const ul = t.closest('.p-unlog');
    if (ul) { const id = ul.dataset.l; const keep = logs[id]; delete logs[id]; render();
      try { await db.doc('logs/' + id).delete(); } catch (err) { logs[id] = keep; render(); } }
  }));
  document.getElementById('pout').addEventListener('input', e => {
    if (e.target.classList.contains('pn-text')) noteDraft[e.target.dataset.p] = e.target.value;
  });
  document.getElementById('pout').addEventListener('change', e => {
    if (e.target.name === 'kind' && pform) {  // switching type redraws the form, keeping what was typed
      const f = document.getElementById('pform');
      pform = {...pform, kind: e.target.value, name: f.querySelector('[name=name]').value};
      drawProjects();
    }
  });

  // ================= Habits =================
  // A habit is a recurring standard: projects/<id> with kind 'recurring' and
  // target {amount, max?, unit, period: day|week|month|quarter|year}; each logged bit is logs/<auto> {project, amount, at, note}.
  // Progress counts the logs inside the current period, so it starts from zero on its own when a new period begins.
  const PERIODS = {day: ['day', 'daily', 'today', 14], week: ['week', 'weekly', 'this week', 8], month: ['month', 'monthly', 'this month', 6],
                   quarter: ['quarter', 'quarterly', 'this quarter', 4], year: ['year', 'yearly', 'this year', 3]};
  const per = t => PERIODS[t && t.period] ? t.period : 'week';
  function pStart(period, d = new Date()){
    const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    if (period === 'week') x.setDate(x.getDate() - ((x.getDay() + 6) % 7));                 // Monday
    else if (period === 'month') x.setDate(1);
    else if (period === 'quarter') { x.setDate(1); x.setMonth(x.getMonth() - x.getMonth() % 3); }
    else if (period === 'year') { x.setDate(1); x.setMonth(0); }
    return x;
  }
  function pShift(period, d, n){
    const x = new Date(d);
    if (period === 'day') x.setDate(x.getDate() + n); else if (period === 'week') x.setDate(x.getDate() + 7 * n);
    else if (period === 'month') x.setMonth(x.getMonth() + n); else if (period === 'quarter') x.setMonth(x.getMonth() + 3 * n);
    else x.setFullYear(x.getFullYear() + n);
    return x;
  }
  function pLabel(period, d){
    if (period === 'day') return d.toLocaleDateString(undefined, {weekday: 'narrow'}) + d.getDate();
    if (period === 'week') return d.toLocaleDateString(undefined, {day: 'numeric', month: 'short'});
    if (period === 'month') return d.toLocaleDateString(undefined, {month: 'short'});
    if (period === 'quarter') return 'Q' + (Math.floor(d.getMonth() / 3) + 1);
    return String(d.getFullYear());
  }
  const unitName = (u, n) => UNITS[u] ? UNITS[u][n === 1 ? 0 : 1] : (n === 1 ? String(u || '').replace(/s$/, '') : String(u || ''));
  const HQUICK = {min: [15, 30, 45, 60], km: [5, 10], pages: [10, 25]};
  const NOTE = {books: 'Book title', min: 'What did you do? (optional)', sessions: 'What did you do? (optional)', km: 'Where? (optional)'};
  const habits = () => Object.values(projects).filter(p => isHabit(p) && p.status !== 'done').sort((a, b) => a.name.localeCompare(b.name));
  const sumIn = (h, from, to) => Object.values(logs).filter(l => l.project === h.id && Date.parse(l.at) >= from && Date.parse(l.at) < to)
    .reduce((n, l) => n + (+l.amount || 0), 0);
  // the periods so far, oldest first: {start, end, got, state: 'hit'|'miss'|'none'|'now'}
  function history(h){
    const t = h.target || {}, period = per(t), goal = +t.amount || 1, n = PERIODS[period][3];
    const created = Date.parse(h.created || 0) || 0, cur = pStart(period);
    const out = [];
    for (let i = n - 1; i >= 0; i--) {
      const start = pShift(period, cur, -i), end = pShift(period, start, 1), got = sumIn(h, +start, +end);
      const state = i === 0 ? (got >= goal ? 'hit' : 'now')
        : got >= goal ? 'hit' : +end <= created ? 'none' : +start < created ? 'none' : 'miss';  // a period it only partly existed in counts only if met
      out.push({start, end, got, state});
    }
    return out;
  }
  function stats(h){
    const hist = history(h), past = hist.slice(0, -1).filter(x => x.state !== 'none');
    let streak = hist[hist.length - 1].state === 'hit' ? 1 : 0;
    for (let i = hist.length - 2; i >= 0 && hist[i].state === 'hit'; i--) streak++;
    return {hist, hits: past.filter(x => x.state === 'hit').length, counted: past.length, streak, last: past[past.length - 1]};
  }
  let hform = null, logFor = '', hDeleteArmed = false;

  function habitCard(h){
    const t = h.target || {}, period = per(t), [pname, , pnow] = PERIODS[period];
    const start = +pStart(period), end = +pShift(period, pStart(period), 1);
    const got = sumIn(h, start, end), goal = +t.amount || 1, pct = Math.min(100, Math.round(got / goal * 100));
    const elapsed = Math.min(1, (Date.now() - start) / (end - start));
    const state = got >= goal ? 'done' : got < goal * elapsed * 0.8 ? 'behind' : 'ok';
    const left = Math.max(0, goal - got), daysLeft = Math.max(1, Math.ceil((end - Date.now()) / 864e5));
    const timeLeft = period === 'day' ? `${Math.max(1, Math.ceil((end - Date.now()) / 36e5))}h left` : `${daysLeft}d left`;
    const st = stats(h);
    const quick = t.unit === 'books' ? `<button class="chipbtn h-open" data-h="${esc(h.id)}">📖 Log a book</button>`
      : (HQUICK[t.unit] || [1]).map(a => `<button class="chipbtn h-log" data-h="${esc(h.id)}" data-a="${a}">+${a} ${esc(unitName(t.unit, a))}</button>`).join('')
        + `<button class="chipbtn h-open" data-h="${esc(h.id)}">+ other…</button>`;
    const today = localIso(new Date()).slice(0, 10);
    const form = logFor === h.id ? `<div class="pform hlog" data-h="${esc(h.id)}">
        <label>${esc(unitName(t.unit, 2) || 'Amount')}<input type="number" min="0" step="any" name="amount" value="${t.unit === 'books' ? 1 : ''}" inputmode="decimal"></label>
        <label>Day<input type="date" name="day" value="${today}" max="${today}"></label>
        <label class="wide">${esc(NOTE[t.unit] || 'Note (optional)')}<input name="note" placeholder="${esc(NOTE[t.unit] || 'Note (optional)')}"></label>
        <div class="btns"><button class="primary h-save" data-h="${esc(h.id)}">Log it</button><button class="act h-cancel">Cancel</button></div></div>` : '';
    const mine = Object.entries(logs).filter(([, l]) => l.project === h.id && Date.parse(l.at) >= start && Date.parse(l.at) < end)
      .sort((a, b) => Date.parse(b[1].at) - Date.parse(a[1].at));
    const entries = mine.length ? `<ul class="hentries">${mine.slice(0, 8).map(([id, l]) => `<li><span class="d">${esc(period === 'day'
        ? new Date(l.at).toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'}) : new Date(l.at).toLocaleDateString(undefined, {weekday: 'short', day: 'numeric'}))}</span>
        <span>${t.unit === 'books' ? '📖 ' + esc(l.note || 'a book') : `+${esc(l.amount)} ${esc(unitName(t.unit, +l.amount))}${l.note ? ' · ' + esc(l.note) : ''}`}</span>
        ${db ? `<button class="h-unlog" data-l="${esc(id)}">undo</button>` : ''}</li>`).join('')}${mine.length > 8 ? `<li class="more">+${mine.length - 8} more</li>` : ''}</ul>` : '';
    const strip = `<div class="hstrip" aria-label="Recent ${pname}s">${st.hist.map(x =>
      `<span class="c ${x.state}" title="${esc(pLabel(period, x.start))}: ${esc(x.got)} / ${esc(goal)}"><i>${x.state === 'hit' ? '✓' : x.state === 'miss' ? '✗' : x.state === 'now' ? '…' : '·'}</i><b>${esc(pLabel(period, x.start))}</b></span>`).join('')}</div>`;
    const record = [st.streak > 1 ? `🔥 ${st.streak} ${pname}s in a row` : '', st.counted ? `hit ${st.hits} of the last ${st.counted} ${pname}${st.counted === 1 ? '' : 's'}` : `first ${pname}`].filter(Boolean).join(' · ');
    return `<article class="card habit"><h3>${esc(h.name)}<span class="per">${esc(t.max ? `${t.amount}–${t.max}` : t.amount)} ${esc(unitName(t.unit, +t.amount))} / ${esc(pname)}</span></h3>
      ${h.goal ? `<div class="goal"><b>Why:</b> ${esc(h.goal)}</div>` : ''}
      <div class="bar ${state}"><i style="width:${pct}%"></i></div>
      <div class="prog"><span><b>${esc(got)}</b> / ${esc(goal)} ${esc(unitName(t.unit, goal))} ${esc(pnow)}</span>
        <span class="${state === 'behind' ? 'behind' : 'ok'}">${state === 'done' ? (t.max && got < t.max ? `✓ goal met · ${t.max - got} to stretch` : '✓ goal met') : state === 'behind' ? `behind · ${left} to go, ${timeLeft}` : `${left} to go · ${timeLeft}`}</span></div>
      ${db ? `<div class="logs">${quick}</div>${form}` : ''}
      ${entries}
      ${strip}<div class="recent">${esc(record)}</div>
      ${db ? `<div class="acts" style="grid-column:auto;margin:0"><button class="act h-edit" data-h="${esc(h.id)}">✎ Edit</button></div>` : ''}
    </article>`;
  }

  function habitForm(f){
    const h = f.id ? projects[f.id] : {name: '', goal: '', target: {unit: 'min', period: 'week'}};
    const t = h.target || {}, period = per(t);
    return `<div class="pform" id="hform">
      <label class="wide">Habit<input name="name" value="${esc(h.name)}" placeholder="Zone 2 cardio"></label>
      <label class="wide">Why (optional)<input name="goal" value="${esc(h.goal || '')}" placeholder="Aerobic base for longevity"></label>
      <label>Goal<input type="number" min="0" step="any" name="amount" value="${esc(t.amount || '')}" placeholder="150" inputmode="decimal"></label>
      <label>Unit<input name="unit" list="hunits" value="${esc(UNITS[t.unit] ? UNITS[t.unit][1] : t.unit || 'minutes')}"></label>
      <datalist id="hunits"><option value="minutes"><option value="sessions"><option value="books"><option value="pages"><option value="km"><option value="times"></datalist>
      <label>Every<select name="period">${Object.entries(PERIODS).map(([k, v]) => `<option value="${k}"${period === k ? ' selected' : ''}>${v[0]} (${v[1]})</option>`).join('')}</select></label>
      <label>Stretch (optional)<input type="number" min="0" step="any" name="max" value="${esc(t.max || '')}" inputmode="decimal"></label>
      <div class="btns"><button class="primary hf-save">${f.id ? 'Save' : 'Add habit'}</button><button class="act hf-cancel">Cancel</button>
        ${f.id ? `<button class="act trash hf-delete" style="margin-left:auto">${hDeleteArmed ? 'Tap again to delete' : 'Delete habit'}</button>` : ''}</div></div>`;
  }

  function drawHabits(){
    const list = habits(), out = document.getElementById('hout');
    const scored = list.map(h => [h, stats(h)]);
    const onTrack = list.filter(h => { const t = h.target || {}, p = per(t), s0 = +pStart(p), e0 = +pShift(p, pStart(p), 1);
      const got = sumIn(h, s0, e0); return got >= (+t.amount || 1) * Math.min(1, (Date.now() - s0) / (e0 - s0)) * 0.8; }).length;
    const last = scored.filter(([, s]) => s.last), hit = last.filter(([, s]) => s.last.state === 'hit');
    document.getElementById('hsum').innerHTML = list.length ? `<span><b>${onTrack}</b> of ${list.length} on track now</span>` +
      (last.length ? `<span${hit.length < last.length ? ' class="warn"' : ''}>last time: <b>${hit.length}</b> of ${last.length} met</span>` : '') : '<span>Standards you keep up, logged as you go.</span>';
    if (!db && !list.length) { out.innerHTML = '<div class="empty">Open this page on claude.ai to see and log your habits.</div>'; return; }
    const sec = (label, n, body) => `<section><h2>${esc(label)}${n !== '' ? ` <span class="n">${n}</span>` : ''}</h2>${body}</section>`;
    const board = last.length ? sec('How you did last time', '', `<div class="hboard">${last.map(([h, s]) => {
      const t = h.target || {}, p = per(t);
      return `<div class="${s.last.state}"><span class="mk">${s.last.state === 'hit' ? '✓' : '✗'}</span><span class="nm">${esc(h.name)}</span>
        <span class="v">${esc(s.last.got)} / ${esc(t.amount)} ${esc(unitName(t.unit, +t.amount))} · ${p === 'week' ? 'week of ' : ''}${esc(pLabel(p, s.last.start))}</span></div>`; }).join('')}</div>`) : '';
    out.innerHTML =
      (hform ? sec(hform.id ? 'Edit habit' : 'New habit', '', habitForm(hform)) : (db ? `<div><button class="primary" id="h-new">+ New habit</button></div>` : '')) +
      board +
      (list.length ? sec('This period', list.length, `<div class="pgrid">${list.map(habitCard).join('')}</div>`)
                   : (!hform ? '<div class="empty">No habits yet. Add one, e.g. 150 minutes of zone 2 cardio a week.</div>' : ''));
  }

  async function logHabit(h, amount, at, note){
    const entry = {project: h.id, amount, at, ...(note ? {note} : {})};
    const ref = db.collection('logs').doc(); logs[ref.id] = entry; render();
    const t = h.target || {};
    try { await ref.set(entry);
      say(t.unit === 'books' ? `📖 ${note || 'Book'} · ${h.name}` : `Logged ${amount} ${unitName(t.unit, amount)} · ${h.name}`, async () => {
        delete logs[ref.id]; render(); try { await ref.delete(); } catch (err) {} });
    } catch (err) { delete logs[ref.id]; render(); say('Couldn’t log that. Try again.'); }
  }
  document.getElementById('hout').addEventListener('click', async e => {
    if (!db) return;
    const t = e.target, hid = (t.closest('[data-h]') || {}).dataset?.h, h = hid && projects[hid];
    if (t.closest('#h-new')) { hform = {}; render(); return; }
    if (t.closest('.hf-cancel')) { hform = null; render(); return; }
    if (t.closest('.h-edit')) { hform = {id: hid}; render(); window.scrollTo({top: 0}); return; }
    if (t.closest('.hf-delete')) {
      if (!hDeleteArmed) { hDeleteArmed = true; render(); setTimeout(() => { if (hDeleteArmed) { hDeleteArmed = false; render(); } }, 4000); return; }
      hDeleteArmed = false;
      const id = hform.id; delete projects[id]; hform = null; render();
      try { await db.doc('projects/' + id).delete(); } catch (err) { say('Couldn’t delete. Try again.'); }
      return;
    }
    if (t.closest('.hf-save')) {
      const f = document.getElementById('hform'), v = n => (f.querySelector(`[name=${n}]`) || {}).value?.trim() || '';
      if (!v('name')) { say('Give the habit a name.'); return; }
      if (!(+v('amount') > 0)) { say('Set a goal, e.g. 150.'); return; }
      const typed = v('unit').toLowerCase() || 'times';
      const unit = Object.keys(UNITS).find(k => k === typed || UNITS[k][0] === typed || UNITS[k][1] === typed) || typed;
      await saveProject(hform.id, {kind: 'recurring', name: v('name'), goal: v('goal'),
        target: {amount: +v('amount'), unit, period: v('period'), ...(+v('max') > +v('amount') ? {max: +v('max')} : {})}});
      hform = null; render();
      return;
    }
    if (t.closest('.h-open')) { logFor = logFor === hid ? '' : hid; render();
      const box = document.querySelector(`.hlog[data-h="${CSS.escape(hid)}"] [name=${h && (h.target || {}).unit === 'books' ? 'note' : 'amount'}]`); if (box) box.focus(); return; }
    if (t.closest('.h-cancel')) { logFor = ''; render(); return; }
    const q = t.closest('.h-log');
    if (q && h) { logHabit(h, +q.dataset.a, new Date().toISOString()); return; }
    if (t.closest('.h-save') && h) {
      const f = t.closest('.hlog'), amount = +f.querySelector('[name=amount]').value, day = f.querySelector('[name=day]').value;
      const note = f.querySelector('[name=note]').value.trim();
      if (!(amount > 0)) { say('How much? e.g. 30'); return; }
      const today = localIso(new Date()).slice(0, 10);
      const at = !day || day === today ? new Date().toISOString() : new Date(day + 'T12:00').toISOString();  // an earlier day counts in its own period
      logFor = ''; logHabit(h, amount, at, note);
      return;
    }
    const ul = t.closest('.h-unlog');
    if (ul) { const id = ul.dataset.l, keep = logs[id]; delete logs[id]; render();
      try { await db.doc('logs/' + id).delete(); } catch (err) { logs[id] = keep; render(); } }
  });
  document.getElementById('hout').addEventListener('keydown', e => {
    const f = e.target.closest('.hlog'); if (f && e.key === 'Enter') { const b = f.querySelector('.h-save'); if (b) b.click(); }
  });
  // Someday / maybe: type an idea straight in
  let somedayDraft = '';
  async function addSomeday(){
    const box = document.getElementById('someday-new'); const text = (box && box.value || '').trim();
    if (!text || !db) return;
    somedayDraft = '';
    try { await db.collection('adds').doc().set({text, status: 'someday', at: new Date().toISOString()}); say('Added to Someday / maybe: ' + text); }
    catch (e) { somedayDraft = text; render(); say('Couldn’t save that. Try again.'); }
  }
  onLists('input', e => { if (e.target.id === 'someday-new') somedayDraft = e.target.value; });
  onLists('keydown', e => { if (e.target.id === 'someday-new' && e.key === 'Enter') addSomeday(); });
  onLists('click', e => { if (e.target.closest('#someday-add')) addSomeday(); });
  async function saveWho(id){
    const box = document.querySelector(`.who-new[data-id="${CSS.escape(id)}"]`);
    const who = (box && box.value || '').trim(); const it = all.find(x => x.id === id); whoFor = '';
    if (!it) return;
    if (it.pending) { decide(it, 'waiting', true, {waiting_on: who}).then(() => say(who ? 'Waiting on ' + who : 'Cleared who')); return; }
    const cur = decided[id] || {};
    const entry = {...cur, decision: cur.decision || 'waiting', at: cur.at || new Date().toISOString(), waiting_on: who};
    decided[id] = entry; render();
    try { await db.doc('decisions/' + id).set(entry); say(who ? 'Waiting on ' + who : 'Cleared who'); }
    catch (e) { say('Couldn’t save that. Try again.'); }
  }
  onLists('keydown', e => { if (e.target.classList.contains('who-new') && e.key === 'Enter') saveWho(e.target.dataset.id); });
  onLists('input', e => {
    if (!e.target.classList.contains('ea-what')) return;
    const it = all.find(x => x.id === e.target.dataset.id), a = e.target.parentElement.querySelector('.ea-chat');
    if (it && a) a.href = chatLink(it, e.target.value.trim() || it.title);
  });
  onLists('keydown', e => { if (e.target.classList.contains('ea-what') && e.key === 'Enter') { const it = all.find(x => x.id === e.target.dataset.id); if (it) runEarnings(it); } });
  async function saveNewCategory(id){
    const box = document.querySelector(`.cat-new[data-id="${CSS.escape(id)}"]`);
    const cat = (box && box.value || '').trim();
    if (!cat) { if (box) box.focus(); return; }
    const it = all.find(x => x.id === id); newCatFor = '';
    categories.add(cat);
    try { await db.doc('categories/' + (cat.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'c' + Date.now())).set({name: cat}); } catch (err) {}
    decide(it, 'reference', false, {category: cat});
  }
  document.getElementById('pout').addEventListener('keydown', e => {
    if (e.target.classList.contains('p-other') && e.key === 'Enter') {
      const btn = document.querySelector(`.p-other-save[data-p="${CSS.escape(e.target.dataset.p)}"]`); if (btn) btn.click();
    }
  });
  onLists('keydown', e => { if (e.target.classList.contains('cat-new') && e.key === 'Enter') saveNewCategory(e.target.dataset.id); });
  // In-tray row → project
  onLists('change', async e => {
    const cs = e.target.closest('.cat-pick');
    if (cs && cs.value) {
      const it = all.find(x => x.id === cs.dataset.id); filing = '';
      if (cs.value === '__new') {  // a text box right under the item (pop-up prompts are blocked here)
        newCatFor = it.id; render();
        const box = document.querySelector(`.cat-new[data-id="${CSS.escape(it.id)}"]`); if (box) box.focus();
        return;
      }
      decide(it, 'reference', false, {category: cs.value === '__none' ? '' : cs.value});
      return;
    }
    const sel = e.target.closest('.proj-pick'); if (!sel || !sel.value) return;
    const it = all.find(x => x.id === sel.dataset.id); picking = '';
    if (sel.value === '__new') { pform = {kind: 'oneoff', name: it.title.slice(0, 80)}; fileAfterCreate = it.id; location.hash = 'projects'; return; }
    decide(it, statusOf(it) === 'next' ? 'next' : 'reference', false, {project: projects[sel.value].name});
  });

  if (db) {
    db.collection('projects').onSnapshot(snap => {
      for (const k of Object.keys(projects)) delete projects[k];
      snap.docs.forEach(d => { const v = d.data(); if (v && v.name) projects[d.id] = {...v, id: d.id}; });
      render();
    }, () => {});
    db.collection('logs').onSnapshot(snap => {
      for (const k of Object.keys(logs)) delete logs[k];
      snap.docs.forEach(d => { logs[d.id] = d.data(); });
      render();
    }, () => {});
  }

  function drawSomeday(){
    const keepS = drawListChips('schips', all.filter(it => statusOf(it) === 'someday'));
    const items = all.filter(it => statusOf(it) === 'someday' && keepS(it)).sort(byPrio);
    document.getElementById('ssum').innerHTML = `<span><b>${items.length}</b> idea${items.length === 1 ? '' : 's'}</span>` +
      '<span>Things you might do one day, but not now. Look through it weekly.</span>';
    const addbox = db ? `<div class="addbox"><input id="someday-new" placeholder="Something you might want to do one day…" aria-label="New someday / maybe idea" value="${esc(somedayDraft)}"><button class="primary" id="someday-add">Add</button></div>` : '';
    const groups = KINDS.map(([k, label]) => [label, items.filter(it => kindOf(it) === k)]).filter(g => g[1].length);
    document.getElementById('sout').innerHTML = addbox + (items.length
      ? groups.map(([label, list]) => `<section><h2>${esc(label)} <span class="n">${list.length}</span></h2><div class="list">${list.map(row).join('')}</div></section>`).join('')
      : `<div class="empty">${EMPTY.someday}</div>`);
  }

  let nextDraft = '';
  // source chips on the Next actions / Waiting for / Someday lists (same idea as the In-tray's)
  const PROJ_SRC = '🎯 Projects', PRIO_SRC = '⭐ Priority', listSource = {nchips: '', wchips: '', schips: ''};
  function drawListChips(id, items, projN = 0){
    const counts = {};
    items.forEach(it => counts[it.source] = (counts[it.source] || 0) + 1);
    if (projN) counts[PROJ_SRC] = projN;
    const prio = items.filter(it => prioOf(it) === 'high').length;
    if (listSource[id] && listSource[id] !== PRIO_SRC && !counts[listSource[id]]) listSource[id] = '';
    if (listSource[id] === PRIO_SRC && !prio) listSource[id] = '';
    const total = items.length + projN, cur = listSource[id];
    document.getElementById(id).innerHTML = Object.keys(counts).length < 2 && !prio ? '' :
      [['', 'All', total], ...(prio ? [[PRIO_SRC, PRIO_SRC, prio]] : []), ...Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([k, n]) => [k, k, n])]
        .map(([v, l, n]) => `<button class="chip" data-s="${esc(v)}" aria-pressed="${v === cur}">${esc(l)}<span class="n">${n}</span></button>`).join('');
    return it => !cur || (cur === PRIO_SRC ? prioOf(it) === 'high' : it.source === cur);
  }
  for (const id of Object.keys(listSource)) document.getElementById(id).addEventListener('click', e => {
    const b = e.target.closest('.chip'); if (!b) return; listSource[id] = b.dataset.s; render();
  });

  function drawNext(){
    const withNextAll = activeProjects().filter(p => p.next && p.next.text)
      .sort((a, b) => (a.next.when || '9999').localeCompare(b.next.when || '9999'));
    const keep = drawListChips('nchips', all.filter(it => statusOf(it) === 'next'), withNextAll.length);
    const src = listSource.nchips;
    const items = src === PROJ_SRC ? [] : all.filter(it => statusOf(it) === 'next' && keep(it));
    const withNext = !src || src === PROJ_SRC ? withNextAll : [];
    items.sort(byPrio);
    const over = withNext.filter(p => whenLabel(p.next.when)[1] === 'over').length;
    document.getElementById('nsum').innerHTML = `<span><b>${items.length + withNext.length}</b> next action${items.length + withNext.length === 1 ? '' : 's'}</span>` +
      (over ? `<span class="warn"><b>${over}</b> overdue</span>` : '') + '<span>The very next physical step for each thing you’ve committed to.</span>';
    const addbox = db ? `<div class="addbox"><input id="next-new" placeholder="Add a next action…" aria-label="New next action" value="${esc(nextDraft)}"><button class="primary" id="next-add">Add</button></div>` : '';
    const sec = (label, n, body) => `<section><h2>${esc(label)} <span class="n">${n}</span></h2>${body}</section>`;
    // standalone actions, grouped by the project they belong to (if any)
    const byProject = new Map();
    items.forEach(it => { const k = projectOf(it) || ''; byProject.set(k, [...(byProject.get(k) || []), it]); });
    const groups = [...byProject.entries()].sort((a, b) => a[0] === '' ? 1 : b[0] === '' ? -1 : a[0].localeCompare(b[0]));
    document.getElementById('nout').innerHTML = addbox +
      (withNext.length ? sec('From projects', withNext.length, `<div class="pgrid">${withNext.map(p =>
        `<article class="card"><h3>${esc(p.name)}<span class="per">${p.kind === 'recurring' ? 'recurring' : 'project'}</span></h3>${nextMain(p)}</article>`).join('')}</div>`) : '') +
      groups.map(([proj, list]) => sec(proj ? '🎯 ' + proj : (withNext.length ? 'Other actions' : 'Actions'), list.length,
        `<div class="list">${list.map(row).join('')}</div>`)).join('') +
      (!items.length && !withNext.length ? '<div class="empty">No next actions yet. Use ✅ Next on an In-tray item, or add one above.</div>' : '');
  }
  async function addNext(){
    const box = document.getElementById('next-new'); const text = (box && box.value || '').trim();
    if (!text || !db) return;
    nextDraft = '';
    try { await db.collection('adds').doc().set({text, status: 'next', at: new Date().toISOString()}); say('Added to Next actions: ' + text); }
    catch (e) { nextDraft = text; render(); say('Couldn’t save that. Try again.'); }
  }
  document.getElementById('nout').addEventListener('input', e => { if (e.target.id === 'next-new') nextDraft = e.target.value; });
  document.getElementById('nout').addEventListener('keydown', e => { if (e.target.id === 'next-new' && e.key === 'Enter') addNext(); });
  document.getElementById('nout').addEventListener('click', e => { if (e.target.closest('#next-add')) addNext(); });

  let waitDraft = {text: '', who: ''};
  function drawWaiting(){
    const keepW = drawListChips('wchips', all.filter(it => statusOf(it) === 'waiting'));
    const items = all.filter(it => statusOf(it) === 'waiting' && keepW(it))
      .sort((a, b) => Date.parse((decided[a.id] && decided[a.id].at) || a.waiting_since || a.at) - Date.parse((decided[b.id] && decided[b.id].at) || b.waiting_since || b.at));  // longest wait first
    const old = items.filter(it => /waiting (\d+)d/.test(waitingAge(it)) && +waitingAge(it).match(/\d+/)[0] >= 7).length;
    document.getElementById('wsum').innerHTML = `<span><b>${items.length}</b> waiting</span>` +
      (old ? `<span class="warn"><b>${old}</b> over a week — time to chase?</span>` : '') +
      '<span>Things you’ve handed off or are waiting to hear back on.</span>';
    const addbox = db ? `<div class="addbox2"><input id="wait-new" placeholder="What are you waiting for?" aria-label="What are you waiting for" value="${esc(waitDraft.text)}"><input id="wait-who" placeholder="From whom" aria-label="From whom" value="${esc(waitDraft.who)}"><button class="primary" id="wait-add">Add</button></div>` : '';
    const byWho = new Map();
    items.forEach(it => { const k = waitOf(it) || ''; byWho.set(k, [...(byWho.get(k) || []), it]); });
    const groups = [...byWho.entries()].sort((a, b) => a[0] === '' ? 1 : b[0] === '' ? -1 : a[0].localeCompare(b[0]));
    document.getElementById('wout').innerHTML = addbox + (items.length
      ? groups.map(([who, list]) => `<section><h2>${who ? '👤 ' + esc(who) : 'Not sure who yet'} <span class="n">${list.length}</span></h2><div class="list">${list.map(row).join('')}</div></section>`).join('')
      : '<div class="empty">Nothing you’re waiting on. Use 🕓 Waiting on an In-tray item, or add one above.</div>');
  }
  async function addWaiting(){
    const t = document.getElementById('wait-new'), w = document.getElementById('wait-who');
    const text = (t && t.value || '').trim(), who = (w && w.value || '').trim();
    if (!text || !db) return;
    waitDraft = {text: '', who: ''};
    try { await db.collection('adds').doc().set({text, status: 'waiting', waiting_on: who, at: new Date().toISOString()});
          say('Waiting for: ' + text); }
    catch (e) { waitDraft = {text, who}; render(); say('Couldn’t save that. Try again.'); }
  }
  document.getElementById('wout').addEventListener('input', e => {
    if (e.target.id === 'wait-new') waitDraft.text = e.target.value; if (e.target.id === 'wait-who') waitDraft.who = e.target.value; });
  document.getElementById('wout').addEventListener('keydown', e => { if ((e.target.id === 'wait-new' || e.target.id === 'wait-who') && e.key === 'Enter') addWaiting(); });
  document.getElementById('wout').addEventListener('click', e => { if (e.target.closest('#wait-add')) addWaiting(); });


  // ---- Live through Google Drive: no Claude session needed ----
  // The scheduled job writes the page data to a Drive file; the page reads it on open (and when you
  // come back to it), and sends what you tapped as a snapshot file in the Drive outbox folder.
  // Once the job has applied a tap, the page clears it from its database and trashes old snapshots.
  const DRIVE = D.drive || null;
  let mcp = null;
  if (DRIVE) { try { mcp = await window.claude.use('mcp'); } catch (e) { mcp = null; } }
  const GD = 'Google Drive';
  const raw = {decisions: null, edits: null, adds: null, settings: null, projects: null, logs: null};
  const b64text = b => new TextDecoder().decode(Uint8Array.from(atob(b), c => c.charCodeAt(0)));
  const sha = async t => {
    if (!(window.crypto && crypto.subtle)) { let h = 5381; for (let i = 0; i < t.length; i++) h = (h * 33 ^ t.charCodeAt(i)) >>> 0; return 'x' + h; }
    return [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)))].map(x => x.toString(16).padStart(2, '0')).join('');
  };
  const trashing = new Set();
  let lastLoad = 0, loading = false;
  async function loadLive(){
    if (!mcp || loading) return;
    loading = true; live = 'loading'; drawGen();
    try {
      const r = await mcp.callTool(GD, 'download_file_content', {fileId: DRIVE.page}, {cache: false});
      const p = r.payload || JSON.parse(r.content[0].text);
      const fresh = JSON.parse(b64text(p.content));
      lastLoad = Date.now();
      if (fresh.items && Date.parse(fresh.generated) >= Date.parse(D.generated)) {
        D = {...fresh, drive: DRIVE};
        all.splice(0, all.length, ...fresh.items);
        NOW = Date.now(); injectAdds();
      }
      live = fresh.items ? 'live' : '';  // '' until the job has written its first data (setup not finished)
      if (live) tidy();
    } catch (e) {
      live = e && (e.code === 'not_granted' || e.code === 'approval_required') ? 'allow Google Drive to see the newest items'
           : e && e.code === 'server_not_connected' ? 'connect Google Drive in claude.ai to see the newest items'
           : 'showing the last saved copy';
    }
    loading = false; drawGen(); render(); sendOutbox();
  }
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && Date.now() - lastLoad > 120000) loadLive();
  });
  // what the job applied (and the snapshot files it read) — clear them so they're not sent again
  async function tidy(){
    if (!db || !raw.decisions || !raw.edits || !raw.adds) return;
    const done = new Set(D.applied || []);
    const gone = [
      ...Object.entries(raw.decisions).filter(([id, v]) => done.has(`decisions/${id}@${v.at || ''}`)).map(([id]) => 'decisions/' + id),
      ...Object.entries(raw.edits).filter(([id, v]) => done.has(`edits/${id}@${v.at || ''}`)).map(([id]) => 'edits/' + id),
      ...Object.keys(raw.adds).filter(id => done.has('adds/' + id)).map(id => 'adds/' + id)];
    for (const path of gone) { try { await db.doc(path).delete(); } catch (e) {} }
    let trashed = [];
    try { trashed = JSON.parse(store.get('gtd.trashed') || '[]'); } catch (e) {}
    const todo = (D.outbox_done || []).filter(id => !trashed.includes(id) && !trashing.has(id));
    todo.forEach(id => trashing.add(id));
    for (const id of todo) {
      try { await mcp.callTool(GD, 'trash_file', {fileId: id}); } catch (e) {}
      try { trashed = JSON.parse(store.get('gtd.trashed') || '[]'); } catch (e) {}
      store.set('gtd.trashed', JSON.stringify([...trashed, id].slice(-200)));
    }
  }
  let outboxTimer = 0;
  function sendOutbox(){ clearTimeout(outboxTimer); outboxTimer = setTimeout(writeOutbox, 3000); }
  const sorted = o => Object.fromEntries(Object.keys(o).sort().map(k => [k, o[k]]));
  async function writeOutbox(){
    if (!mcp || !db || live !== 'live' || Object.values(raw).some(v => v === null)) return;  // everything loaded first
    const body = JSON.stringify({decisions: sorted(raw.decisions), edits: sorted(raw.edits), adds: sorted(raw.adds),
      here: raw.settings.here || null, projects: sorted(raw.projects), logs: sorted(raw.logs)});
    const h = await sha(body);
    if (h === D.outbox_sha || h === store.get('gtd.outbox')) return;  // the job already has exactly this
    try {
      await mcp.callTool(GD, 'create_file', {title: 'taps-' + new Date().toISOString().replace(/[:.]/g, '-') + '.json',
        parentId: DRIVE.outbox, contentMimeType: 'application/json', disableConversionToGoogleType: true, textContent: body});
      store.set('gtd.outbox', h);
    } catch (e) {}
  }
  if (db && DRIVE) {
    const keep = name => snap => {
      const m = {}; snap.docs.forEach(d => { m[d.id] = d.data(); });
      raw[name] = m; if (name !== 'settings') tidy(); sendOutbox();
    };
    for (const name of Object.keys(raw)) db.collection(name).onSnapshot(keep(name), () => {});
  }
  loadLive();

  function route(){
    const page = location.hash === '#habits' ? 'habits' : location.hash === '#projects' ? 'proj' : location.hash === '#someday' ? 'someday' : location.hash === '#next' ? 'next' : location.hash === '#waiting' ? 'wait' : 'tray';
    for (const [v, nav] of [['habits', 'to-habits'], ['proj', 'to-proj'], ['someday', 'to-someday'], ['next', 'to-next'], ['wait', 'to-wait'], ['tray', 'to-tray']]) {
      document.getElementById(v + '-view').hidden = page !== v;
      document.getElementById(nav).setAttribute('aria-current', page === v ? 'page' : 'false');
    }
    render();
  }
  window.addEventListener('hashchange', route);

  function render(){ drawSummary(); drawChips(); draw(); if (location.hash === '#projects') drawProjects(); if (location.hash === '#habits') drawHabits(); if (location.hash === '#someday') drawSomeday(); if (location.hash === '#next') drawNext(); if (location.hash === '#waiting') drawWaiting(); }
  route();
})();
</script>
"""
