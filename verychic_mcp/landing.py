"""Landing page served at ``/`` (also carries the favicon link).

Pure presentation: a single self-contained HTML document (CDN fonts, inline
CSS/JS, no build step). ``render_landing`` injects the live endpoint URL.
"""
from __future__ import annotations

# Public project links (the logo is already served from the repo, see README header).
LOGO_URL = "https://raw.githubusercontent.com/jordantete/verychic-mcp/main/assets/logo.png"
WEBSITE_URL = "https://github.com/jordantete/verychic-mcp"
PYPI_URL = "https://pypi.org/project/verychic-mcp/"
# The public project's canonical page is independent of the incoming Host header.
PUBLIC_URL = "https://verychic-mcp.fly.dev/"
# Demo video + poster: served by the app (see verychic_mcp/assets.py) with the
# correct Content-Type. Root-relative, so they resolve against the page origin.
# GitHub raw serves .mp4 as application/octet-stream + nosniff, which Safari/iOS
# can refuse to play — hence app-served here (the logo above stays on raw: it
# serves as image/png and is reused for og:image/favicon, which need absolute).
VIDEO_URL = "/assets/connect-claude-desktop.mp4"
POSTER_URL = "/assets/connect-claude-desktop-poster.png"

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VeryChic MCP: hotel deals for Claude, Cursor &amp; MCP clients</title>
<meta name="description" content="Unofficial, read-only MCP server for VeryChic hotel offers. Search flash-sale deals, filter by destination, price, discount, stars, theme or proximity, and read availability and prices by date from any MCP client.">
<link rel="canonical" href="__PUBLIC_URL__">
<meta property="og:title" content="VeryChic MCP">
<meta property="og:description" content="Search & filter VeryChic flash-sale hotel deals — by destination, price, theme or proximity — from any MCP client.">
<meta property="og:type" content="website">
<meta property="og:url" content="__PUBLIC_URL__">
<meta property="og:image" content="__LOGO_URL__">
<link rel="icon" type="image/png" href="__LOGO_URL__">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,600;1,9..144,500&family=Hanken+Grotesk:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#0c0a09; --ink:#f4ece1; --muted:#a99d8d; --faint:#6f6557;
  --gold:#d8b27a; --gold-2:#ecd2a8; --teal:#7fa6a3;
  --line:rgba(216,178,122,.16); --line-2:rgba(216,178,122,.30);
  --panel:rgba(255,255,255,.025); --panel-2:rgba(255,255,255,.045);
  --serif:'Fraunces',Georgia,'Times New Roman',serif;
  --sans:'Hanken Grotesk',system-ui,-apple-system,sans-serif;
  --mono:'JetBrains Mono',ui-monospace,Menlo,monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; color:var(--ink); font-family:var(--sans);
  font-size:17px; line-height:1.6; letter-spacing:.005em;
  background:
    radial-gradient(1100px 620px at 12% -8%, rgba(216,178,122,.14), transparent 60%),
    radial-gradient(900px 520px at 102% 2%, rgba(150,104,64,.16), transparent 55%),
    radial-gradient(820px 820px at 50% 128%, rgba(96,128,132,.12), transparent 60%),
    var(--bg);
  background-attachment:fixed;
  -webkit-font-smoothing:antialiased;
  overflow-x:hidden;
}
body::before{ /* grain */
  content:""; position:fixed; inset:0; z-index:0; pointer-events:none;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  opacity:.05; mix-blend-mode:overlay;
}
.blob{ position:fixed; z-index:0; width:46vw; height:46vw; border-radius:50%;
  filter:blur(90px); opacity:.5; pointer-events:none;
  background:radial-gradient(circle, rgba(216,178,122,.30), transparent 65%);
  top:-12vw; right:-10vw; animation:drift 26s ease-in-out infinite alternate; }
@keyframes drift{ from{transform:translate(0,0) scale(1)} to{transform:translate(-6vw,6vw) scale(1.12)} }

main{ position:relative; z-index:1; max-width:1000px; margin:0 auto; padding:clamp(2rem,6vw,5rem) clamp(1.25rem,5vw,2.5rem) 4rem; }

/* hero */
.hero{ text-align:center; padding-top:clamp(1rem,5vw,3rem); }
.logo-wrap{ position:relative; width:104px; height:104px; margin:1.6rem auto 1.4rem; }
.logo-wrap img{ width:100%; height:100%; border-radius:24px; display:block;
  border:1px solid var(--line-2);
  box-shadow:0 18px 50px rgba(0,0,0,.55), 0 0 0 6px rgba(216,178,122,.06);
  background:#0a0908; }
.logo-wrap::after{ content:""; position:absolute; inset:-26px; border-radius:50%;
  background:radial-gradient(circle, rgba(216,178,122,.30), transparent 60%);
  filter:blur(18px); z-index:-1; }
h1{ font-family:var(--serif); font-weight:400; font-optical-sizing:auto;
  font-size:clamp(2.9rem,9vw,5.6rem); line-height:1; letter-spacing:-.02em;
  margin:.2rem 0 .1rem; padding:.06em .12em; overflow:visible; }
h1 em{ font-style:italic; font-weight:500; display:inline-block; padding-right:.14em;
  background:linear-gradient(120deg,var(--gold-2),var(--gold)); -webkit-background-clip:text;
  background-clip:text; color:transparent; }
.lede{ max-width:46ch; margin:1.2rem auto 0; color:var(--muted); font-size:1.12rem; }
.tags{ font-family:var(--mono); font-size:.78rem; letter-spacing:.14em;
  text-transform:uppercase; color:var(--faint); margin-top:1.1rem; }
.tags b{ color:var(--gold); font-weight:500; }
.page-nav{ display:flex; justify-content:center; flex-wrap:wrap; gap:.6rem 1.4rem;
  margin-top:1.5rem; font-size:.9rem; }
.page-nav a,.guide a{ color:var(--gold-2); text-underline-offset:.2em; }

.endpoint{ margin:2.2rem auto 0; max-width:560px; text-align:left; }
.endpoint .label{ font-family:var(--mono); font-size:.68rem; letter-spacing:.24em;
  text-transform:uppercase; color:var(--faint); display:block; margin:0 0 .5rem .2rem; }
.endpoint-row{ display:flex; align-items:center; gap:.6rem; background:var(--panel);
  border:1px solid var(--line); border-radius:14px; padding:.7rem .7rem .7rem 1rem; }
.endpoint-row code{ font-family:var(--mono); font-size:.98rem; color:var(--gold-2);
  flex:1; overflow-x:auto; white-space:nowrap; }
.copy{ font-family:var(--mono); font-size:.72rem; letter-spacing:.08em; cursor:pointer;
  color:var(--ink); background:var(--panel-2); border:1px solid var(--line);
  border-radius:9px; padding:.45rem .7rem; transition:.18s; white-space:nowrap; }
.copy:hover{ border-color:var(--line-2); color:var(--gold-2); transform:translateY(-1px); }
.copy.ok{ color:#0c0a09; background:var(--gold); border-color:var(--gold); }

.cta{ display:flex; gap:.8rem; justify-content:center; margin-top:1.8rem; flex-wrap:wrap; }
.btn{ font-family:var(--mono); font-size:.82rem; letter-spacing:.06em; text-decoration:none;
  color:var(--ink); border:1px solid var(--line-2); border-radius:11px; padding:.7rem 1.2rem;
  transition:.2s; }
.btn:hover{ transform:translateY(-2px); border-color:var(--gold); color:var(--gold-2);
  box-shadow:0 10px 30px rgba(216,178,122,.12); }
.btn.primary{ background:linear-gradient(120deg,var(--gold-2),var(--gold)); color:#0c0a09;
  border-color:transparent; font-weight:500; }
.btn.primary:hover{ color:#0c0a09; box-shadow:0 12px 34px rgba(216,178,122,.30); }

/* demo video */
.demo{ max-width:880px; margin:2.4rem auto 0; border:1px solid var(--line-2); border-radius:18px;
  overflow:hidden; background:#0a0908; box-shadow:0 26px 80px rgba(0,0,0,.55); }
.demo video{ display:block; width:100%; height:auto; }

/* sections */
section{ margin-top:clamp(4rem,9vw,6.5rem); }
.eyebrow{ font-family:var(--mono); font-size:.7rem; letter-spacing:.26em; text-transform:uppercase;
  color:var(--gold); text-align:center; }
h2{ font-family:var(--serif); font-weight:400; font-size:clamp(1.8rem,4.5vw,2.7rem);
  letter-spacing:-.01em; text-align:center; margin:.5rem 0 0; }
.sub{ text-align:center; color:var(--muted); margin:.7rem auto 0; max-width:42ch; }

.grid{ display:grid; grid-template-columns:repeat(2,1fr); gap:1rem; margin-top:2.5rem; max-width:640px; margin-left:auto; margin-right:auto; }
.card{ position:relative; background:var(--panel); border:1px solid var(--line);
  border-radius:18px; padding:1.6rem 1.4rem 1.5rem; overflow:hidden; transition:.25s; }
.card::before{ content:""; position:absolute; inset:0; opacity:0; transition:.25s;
  background:radial-gradient(420px 200px at 50% -30%, rgba(216,178,122,.16), transparent 70%); }
.card:hover{ transform:translateY(-5px); border-color:var(--line-2); }
.card:hover::before{ opacity:1; }
.card .n{ font-family:var(--serif); font-style:italic; font-size:1.2rem; color:var(--faint); }
.card h3{ font-family:var(--mono); font-size:.96rem; font-weight:500; color:var(--gold-2);
  margin:.7rem 0 .5rem; position:relative; }
.card p{ font-size:.95rem; color:var(--muted); margin:0; position:relative; }

.cols{ display:grid; grid-template-columns:1fr 1fr; gap:1rem; margin-top:2.5rem; }
.code{ background:var(--panel); border:1px solid var(--line); border-radius:16px; overflow:hidden; }
.code-head{ display:flex; align-items:center; justify-content:space-between;
  padding:.7rem 1rem; border-bottom:1px solid var(--line); }
.code-head span{ font-family:var(--mono); font-size:.72rem; letter-spacing:.16em;
  text-transform:uppercase; color:var(--faint); }
.code pre{ margin:0; padding:1.1rem 1.2rem; overflow-x:auto; }
.code code{ font-family:var(--mono); font-size:.86rem; line-height:1.65; color:var(--ink);
  white-space:pre; }
.code .hint{ font-size:.84rem; color:var(--faint); padding:0 1.2rem 1.1rem; margin:.2rem 0 0; }
.guide{ max-width:720px; margin:1.8rem auto 0; color:var(--muted); }
.guide code{ font-family:var(--mono); font-size:.88em; overflow-wrap:anywhere; }
.examples{ padding-left:1.4rem; }
.examples li{ padding-left:.4rem; margin:1rem 0; }
.faq details{ border-bottom:1px solid var(--line); padding:1.1rem 0; }
.faq summary{ color:var(--ink); cursor:pointer; font-weight:500; }
.faq details p{ margin:.8rem 0 .2rem; }

footer{ margin-top:clamp(4rem,9vw,6rem); padding-top:2rem; border-top:1px solid var(--line);
  text-align:center; color:var(--faint); font-size:.88rem; }
footer a{ color:var(--muted); text-decoration:none; border-bottom:1px solid var(--line); }
footer a:hover{ color:var(--gold-2); border-color:var(--line-2); }
.disclaimer{ font-family:var(--mono); font-size:.72rem; letter-spacing:.08em; margin-bottom:.6rem; }

/* motion */
.reveal{ opacity:0; transform:translateY(18px); animation:rise .9s cubic-bezier(.2,.7,.2,1) forwards; }
@keyframes rise{ to{ opacity:1; transform:none; } }
@media (prefers-reduced-motion:reduce){ .reveal{animation:none;opacity:1;transform:none} .blob{animation:none} }

@media (max-width:760px){
  .grid,.cols{ grid-template-columns:1fr; }
}
</style>
</head>
<body>
<div class="blob"></div>
<main>
  <header class="hero">
    <div class="logo-wrap reveal" style="animation-delay:.08s"><img src="__LOGO_URL__" alt="VeryChic MCP logo"></div>
    <h1 class="reveal" style="animation-delay:.14s">VeryChic <em>MCP</em></h1>
    <p class="lede reveal" style="animation-delay:.2s">An independent Model Context Protocol (MCP) server for searching VeryChic flash-sale hotel deals from Claude, Cursor and other MCP clients. Filter offers and read availability and prices by date, without an account or API key.</p>
    <p class="tags reveal" style="animation-delay:.26s"><b>Unofficial</b> · <b>Read-only</b> · <b>Anonymous</b></p>
    <nav class="page-nav" aria-label="Page sections">
      <a href="#tools">Tools</a><a href="#setup">Setup</a><a href="#examples">Example searches</a><a href="#faq">Questions &amp; answers</a>
    </nav>
    <div class="endpoint reveal" style="animation-delay:.32s">
      <span class="label">Remote endpoint (HTTPS)</span>
      <div class="endpoint-row">
        <code id="endpoint">__ENDPOINT__</code>
        <button class="copy" data-target="endpoint">Copy</button>
      </div>
    </div>
    <div class="cta reveal" style="animation-delay:.38s">
      <a class="btn primary" href="__WEBSITE_URL__">GitHub ↗</a>
      <a class="btn" href="__PYPI_URL__">PyPI ↗</a>
    </div>
  </header>

  <section>
    <p class="eyebrow reveal">See it in action</p>
    <h2 class="reveal">From connector to deals in 30 seconds</h2>
    <p class="sub reveal">Add it in Claude Desktop as a custom connector, then ask for hotel deals in plain language.</p>
    <div class="demo reveal" style="animation-delay:.06s">
      <video src="__VIDEO_URL__" poster="__POSTER_URL__" controls muted loop playsinline preload="metadata"></video>
    </div>
  </section>

  <section id="tools" aria-labelledby="tools-heading">
    <p class="eyebrow reveal">What it does</p>
    <h2 id="tools-heading" class="reveal">Two tools, zero account</h2>
    <p class="sub reveal">Every call is read-only and anonymous, with a conservative rate limit built in.</p>
    <div class="grid">
      <div class="card reveal" style="animation-delay:.05s">
        <div class="n">01</div>
        <h3>verychic_search_offers</h3>
        <p>Browse and filter offers by destination, country, price, discount, stars, flights, theme or proximity — and sort the results.</p>
      </div>
      <div class="card reveal" style="animation-delay:.12s">
        <div class="n">02</div>
        <h3>verychic_offer_details</h3>
        <p>Full content, gallery, and — for hotels — day-by-day availability and prices for one offer.</p>
      </div>
    </div>
    <p class="guide">Search by destination or country, maximum price in EUR, minimum discount, hotel stars, flights, theme or distance from a location. Combine filters to narrow your search, then sort by price, discount, guest rating, stars or distance. Open an offer to read its advantages, gallery and available hotel dates. <a href="__WEBSITE_URL__#tools">Read the tool parameters and response formats</a>.</p>
  </section>

  <section id="setup" aria-labelledby="setup-heading">
    <p class="eyebrow reveal">Setup</p>
    <h2 id="setup-heading" class="reveal">How to connect VeryChic MCP</h2>
    <p class="guide">For a local stdio client, install <a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a> and add the configuration below to your client's MCP settings. The <code>uvx verychic-mcp</code> command runs the server without cloning the repository. Configuration keys differ by client; see the <a href="__WEBSITE_URL__#quick-start">client-specific setup instructions</a>.</p>
    <div class="cols">
      <div class="code reveal" style="animation-delay:.05s">
        <div class="code-head"><span>Local · stdio</span><button class="copy">Copy</button></div>
        <pre><code>{
  "mcpServers": {
    "verychic": {
      "command": "uvx",
      "args": ["verychic-mcp"]
    }
  }
}</code></pre>
        <p class="hint">Claude Desktop, Claude Code, Cursor, Windsurf…</p>
      </div>
      <div class="code reveal" style="animation-delay:.12s">
        <div class="code-head"><span>Remote · HTTPS</span><button class="copy">Copy</button></div>
        <pre><code>{
  "mcpServers": {
    "verychic": {
      "url": "__ENDPOINT__"
    }
  }
}</code></pre>
        <p class="hint">For clients that accept a remote MCP URL.</p>
      </div>
    </div>
    <p class="guide">For claude.ai or Cowork, add a custom connector using the HTTPS endpoint above, including <code>/mcp</code>. Other remote clients can use the URL configuration where supported. The public instance is best-effort and may be paused or rate-limited; you can also <a href="__WEBSITE_URL__#use-from-claudeai-or-cowork">host your own instance</a>.</p>
  </section>

  <section id="examples" aria-labelledby="examples-heading">
    <p class="eyebrow">Example searches</p>
    <h2 id="examples-heading">What can I ask my assistant?</h2>
    <div class="guide">
      <p>Once the server is connected and its tools are enabled, try:</p>
      <ul class="examples">
        <li>“Search VeryChic offers in Spain under 600 euros, cheapest first.”</li>
        <li>“Find 5-star spa hotels with at least 40% off.”</li>
        <li>“Show hotel offers within 300 km of Paris, nearest first.”</li>
        <li>“For this hotel, compare availability and prices over the next two months.”</li>
      </ul>
      <p>The assistant first searches offers, then uses the returned offer identifier to fetch details. Country filters use the French catalogue names, such as <code>Espagne</code> for Spain. Results include links to the original VeryChic offers.</p>
    </div>
  </section>

  <section id="faq" aria-labelledby="faq-heading">
    <p class="eyebrow">Questions &amp; answers</p>
    <h2 id="faq-heading">Before you start</h2>
    <div class="guide faq">
      <details open>
        <summary>What is VeryChic MCP, and is it an official integration?</summary>
        <p>VeryChic MCP is an independent, open-source server maintained by Jordan Tete. It exposes VeryChic hotel-offer search and details as tools for assistants that support the Model Context Protocol. It is not affiliated with, endorsed by or connected to VeryChic or VeryChic SAS.</p>
      </details>
      <details>
        <summary>Which assistants and clients can use it?</summary>
        <p>Local stdio clients include Claude Desktop, Claude Code, Cursor, VS Code and Windsurf. Clients supporting remote MCP over Streamable HTTP can use the hosted endpoint. For claude.ai and Cowork, use a custom connector where that feature is available in your account.</p>
      </details>
      <details>
        <summary>Do I need a VeryChic account or an API key?</summary>
        <p>No. The server reads public offer information anonymously and requires no VeryChic credentials or API key. Your assistant or client may have its own account requirements.</p>
      </details>
      <details>
        <summary>Can it book a hotel or make a payment?</summary>
        <p>No. Both tools are read-only: they search offers and retrieve details. Follow the original offer link to review the terms and complete any booking on VeryChic.</p>
      </details>
      <details>
        <summary>Can I compare prices and availability for specific months?</summary>
        <p>For hotel offers, the details tool returns available dates, prices and a monthly price summary. You can request specific months beyond the default window. Tour-operator packages do not expose the same day-by-day availability; missing calendar data for these packages does not mean they are sold out.</p>
      </details>
      <details>
        <summary>Are prices guaranteed, and what are the usage limits?</summary>
        <p>No. Offers, prices and availability can change; confirm the final details on VeryChic before booking. Requests are rate-limited, and the public server has no uptime guarantee. This community tool is intended for personal, low-volume browsing. See the <a href="__WEBSITE_URL__#disclaimer">usage disclaimer</a>.</p>
      </details>
    </div>
  </section>

  <footer>
    <p class="disclaimer">Maintained by Jordan Tete · Not affiliated with VeryChic · MIT licensed</p>
    <p><a href="__WEBSITE_URL__">GitHub</a> &nbsp;·&nbsp; <a href="__PYPI_URL__">PyPI</a> &nbsp;·&nbsp; <a href="https://modelcontextprotocol.io">Model Context Protocol</a></p>
  </footer>
</main>
<script>
(function(){
  function flash(btn,text){ navigator.clipboard.writeText(text).then(function(){
    var o=btn.textContent; btn.textContent='Copied'; btn.classList.add('ok');
    setTimeout(function(){ btn.textContent=o; btn.classList.remove('ok'); },1400);
  }); }
  document.querySelectorAll('.copy').forEach(function(btn){
    btn.addEventListener('click',function(){
      var box=btn.closest('.code');
      var code = box ? box.querySelector('code') : document.getElementById(btn.dataset.target);
      if(code){ flash(btn, code.innerText.trim()); }
    });
  });
})();
</script>
</body>
</html>"""


def render_landing(endpoint: str) -> str:
    """Return the landing page HTML with the live MCP endpoint URL injected."""
    return (_PAGE
            .replace("__LOGO_URL__", LOGO_URL)
            .replace("__WEBSITE_URL__", WEBSITE_URL)
            .replace("__PYPI_URL__", PYPI_URL)
            .replace("__PUBLIC_URL__", PUBLIC_URL)
            .replace("__VIDEO_URL__", VIDEO_URL)
            .replace("__POSTER_URL__", POSTER_URL)
            .replace("__ENDPOINT__", endpoint))
