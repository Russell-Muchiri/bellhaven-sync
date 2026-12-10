import store, apply
from flask import Flask, render_template_string, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "local-review-app"          # only used to sign the flash messages
PERMANENT = {"CREATE", "CHOW", "DUPLICATE"}  # hard or impossible to undo (no delete in the API)
TABS = ["pending", "applied", "rejected", "failed", "superseded"]


def rows_for(p):
    """(label, before, after) lines a reviewer can read at a glance."""
    ch = p["changes"]
    if p["kind"] == "CHOW":
        rows = [("NEW account: " + k, "-", v) for k, v in ch["create"].items()]
        rows.append(("OLD account: chow_current_account", "", "(the new account's id)"))
        return rows
    if p["kind"] == "CREATE":
        return [(k, "-", v) for k, v in ch.items()]
    return [(k, p["before"].get(k, ""), v) for k, v in ch.items()]


PAGE = """
<!doctype html><title>Bellhaven review</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;background:#f6f5f0;color:#222}
 .tabs a{margin-right:14px;text-decoration:none;color:#2E5D50} .tabs a.on{font-weight:700;border-bottom:2px solid #2E5D50}
 .card{background:#fff;border:1px solid #ddd;border-radius:6px;padding:14px 18px;margin:14px 0}
 .kind{font:700 11px monospace;background:#2E5D50;color:#fff;border-radius:3px;padding:2px 7px}
 .low{background:#b3261e} .medium{background:#b58900} .high{background:#2E5D50}
 .conf{font:700 11px monospace;color:#fff;border-radius:3px;padding:2px 7px;margin-left:6px}
 table{border-collapse:collapse;margin:8px 0} td,th{padding:3px 12px 3px 0;text-align:left;font-size:14px}
 .old{color:#b3261e} .new{color:#1a7f37;font-weight:600} ul{margin:6px 0;font-size:13px;color:#444}
 .flash{background:#fff3cd;border:1px solid #e0c36a;padding:8px 12px;border-radius:4px;margin:10px 0}
 button{padding:6px 14px;margin-right:8px;cursor:pointer} .ok{background:#2E5D50;color:#fff;border:0;border-radius:4px}
 .no{background:#fff;border:1px solid #888;border-radius:4px} .rel{background:#eef3ff;padding:6px 10px;font-size:13px;border-radius:4px}
</style>
<h1>Bellhaven review queue</h1>
<div class="tabs">{% for t in tabs %}<a href="/?status={{t}}" class="{{'on' if t==status}}">{{t}} ({{counts.get(t,0)}})</a>{% endfor %}</div>
{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}
{% for p in items %}
<div class="card">
  <span class="kind">{{p.kind}}</span><span class="conf {{p.confidence}}">{{p.confidence}}</span>
  <b>&nbsp;{{p.account_name}}</b>{% if p.website_name and p.website_name != p.account_name %} <small>(website: {{p.website_name}})</small>{% endif %}
  <table>{% for label, before, after in p.rows %}
    <tr><td>{{label}}</td><td class="old">{{before}}</td><td>&rarr;</td><td class="new">{{after}}</td></tr>{% endfor %}</table>
  <ul>{% for e in p.evidence %}<li>{{e}}</li>{% endfor %}</ul>
  {% if p.related %}<div class="rel">Same location, other proposals: {% for r in p.related %}{{r.kind}} on {{r.account_name}}{{ ", " if not loop.last }}{% endfor %}. Review together.</div>{% endif %}
  {% if p.result %}<div><small>result: {{p.result}}</small></div>{% endif %}
  {% if status == 'pending' %}
  <form method="post" action="/approve/{{p.fingerprint}}" style="display:inline"
        {% if p.kind in permanent %}onsubmit="return confirm('This change is hard to undo (no delete in the CRM API). Approve?')"{% endif %}>
    <button class="ok">Approve</button></form>
  <form method="post" action="/reject/{{p.fingerprint}}" style="display:inline"><button class="no">Reject</button></form>
  {% elif status == 'rejected' %}
  <form method="post" action="/reopen/{{p.fingerprint}}"><button class="no">Reopen</button></form>
  {% elif status == 'failed' %}
  <form method="post" action="/retry/{{p.fingerprint}}"><button class="ok">Retry</button></form>
  {% endif %}
  <small style="color:#888">id {{p.fingerprint}}</small>
</div>
{% else %}<p>Nothing here.</p>{% endfor %}
"""


@app.get("/")
def index():
    status = request.args.get("status", "pending")
    conn = store.connect()
    items = store.list_by_status(conn, status)
    pending = store.list_by_status(conn, "pending")
    for p in items:
        p["rows"] = rows_for(p)
        p["related"] = [o for o in pending if o["fingerprint"] != p["fingerprint"]
                        and (o.get("website_name") and o["website_name"] == p.get("website_name"))]
    out = render_template_string(PAGE, items=items, status=status, tabs=TABS,
                                 counts=store.counts(conn), permanent=PERMANENT)
    conn.close()
    return out


def _back():
    return redirect(url_for("index", status=request.args.get("status", "pending")))


@app.post("/approve/<fp>")
def approve(fp):
    conn = store.connect()
    if store.set_status(conn, fp, ["pending"], "approved"):
        flash(apply.run(conn, fp))
    else:
        flash("Not pending, nothing done.")
    conn.close()
    return _back()


@app.post("/reject/<fp>")
def reject(fp):
    conn = store.connect()
    flash("Rejected." if store.set_status(conn, fp, ["pending"], "rejected") else "Not pending, nothing done.")
    conn.close()
    return _back()


@app.post("/reopen/<fp>")
def reopen(fp):
    conn = store.connect()
    flash("Reopened." if store.set_status(conn, fp, ["rejected"], "pending") else "Not rejected, nothing done.")
    conn.close()
    return _back()


@app.post("/retry/<fp>")
def retry(fp):
    conn = store.connect()
    flash(apply.run(conn, fp))
    conn.close()
    return _back()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
