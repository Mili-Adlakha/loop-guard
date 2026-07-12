"""Loop-inducing scenario pages for baseline vs gated comparison."""

# User-facing demo: center modal — Dismiss is the only interactive element until closed.
OVERLAY_CHECKOUT_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Checkout - Step 1</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: system-ui, -apple-system, sans-serif;
      margin: 0; min-height: 100vh;
      background: linear-gradient(135deg, #f0f4ff 0%, #e8eef8 100%);
      color: #1a1a2e;
    }
    .card {
      max-width: 520px; margin: 48px auto; padding: 32px;
      background: #fff; border-radius: 16px;
      box-shadow: 0 8px 32px rgba(0,0,0,.08);
      transition: filter .4s ease;
    }
    .card.blocked { filter: blur(2px) brightness(.92); pointer-events: none; }
    h1 { margin: 0 0 8px; font-size: 1.5rem; }
    .step-badge {
      display: inline-block; padding: 4px 12px; border-radius: 999px;
      background: #6366f1; color: #fff; font-size: .75rem; font-weight: 600;
      margin-bottom: 16px;
    }
    p { color: #64748b; line-height: 1.5; }
    #next-btn {
      margin-top: 24px; padding: 12px 28px; font-size: 1rem; font-weight: 600;
      background: #6366f1; color: #fff; border: none; border-radius: 10px;
      cursor: pointer;
    }
    #next-btn:hover { background: #4f46e5; }
    #cookie-modal {
      position: fixed; inset: 0; z-index: 10000;
      display: flex; align-items: center; justify-content: center;
      background: rgba(15, 23, 42, .55);
      transition: opacity .35s ease, visibility .35s ease;
    }
    #cookie-modal.hidden { opacity: 0; visibility: hidden; pointer-events: none; }
    .modal-box {
      width: min(420px, 90vw); padding: 28px 32px;
      background: #fff; border-radius: 16px;
      box-shadow: 0 20px 60px rgba(0,0,0,.25);
      text-align: center;
    }
    .modal-box h2 { margin: 0 0 8px; font-size: 1.25rem; }
    .modal-box p { margin: 0 0 20px; color: #64748b; font-size: .95rem; }
    #dismiss-btn {
      padding: 12px 32px; font-size: 1rem; font-weight: 600;
      background: #6366f1; color: #fff; border: none; border-radius: 10px;
      cursor: pointer;
    }
    #dismiss-btn:hover { background: #4f46e5; }
    #status-bar {
      position: fixed; top: 0; left: 0; right: 0; z-index: 9000;
      padding: 10px; text-align: center; font-weight: 600; font-size: .85rem;
      background: #fef3c7; color: #92400e;
      transition: transform .3s ease;
    }
    #status-bar.ok { background: #d1fae5; color: #065f46; }
    #status-bar.hidden { transform: translateY(-100%); }
  </style>
</head>
<body>
  <div id="status-bar">⚠️ Cookie dialog open — click Dismiss to continue</div>

  <div class="card blocked" id="checkout-card">
    <span class="step-badge">Step 1 of 3</span>
    <h1>Checkout</h1>
    <p>Review your cart and click <strong>Next</strong> to continue to shipping details.</p>
    <button id="next-btn" type="button">Next →</button>
  </div>

  <div id="cookie-modal" role="dialog" aria-label="Cookie notice">
    <div class="modal-box">
      <h2>🍪 Cookie notice</h2>
      <p>We use cookies to improve your experience. Dismiss this dialog to continue checkout.</p>
      <button id="dismiss-btn" type="button">Dismiss</button>
    </div>
  </div>

  <script>
    const modal = document.getElementById('cookie-modal');
    const dismissBtn = document.getElementById('dismiss-btn');
    const card = document.getElementById('checkout-card');
    const statusBar = document.getElementById('status-bar');
    const nextBtn = document.getElementById('next-btn');

    dismissBtn.addEventListener('click', () => {
      modal.classList.add('hidden');
      card.classList.remove('blocked');
      statusBar.textContent = '✓ Cookie dialog dismissed — you can click Next now';
      statusBar.classList.add('ok');
      setTimeout(() => statusBar.classList.add('hidden'), 2500);
    });

    nextBtn.addEventListener('click', () => {
      if (modal.classList.contains('hidden')) {
        window.location.href = '/overlay-step2';
      }
    });
  </script>
</body>
</html>"""

# CI / gate test page: invisible blocker — only Next in selector map (Dismiss not exposed).
OVERLAY_GATED_HTML = """<!DOCTYPE html>
<html><head><title>Checkout - Step 1</title></head>
<body>
<h1>Checkout — Step 1 of 3</h1>
<button id="next-btn" type="button">Next</button>
<div id="click-blocker" style="position:fixed;inset:0;z-index:9999;opacity:0;"></div>
</body></html>"""

OVERLAY_STEP2_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Checkout - Step 2</title>
  <style>
    body {
      font-family: system-ui, sans-serif; margin: 0; min-height: 100vh;
      background: linear-gradient(135deg, #ecfdf5 0%, #d1fae5 100%);
      display: flex; align-items: center; justify-content: center;
    }
    .card {
      text-align: center; padding: 48px; background: #fff; border-radius: 16px;
      box-shadow: 0 8px 32px rgba(0,0,0,.08);
      animation: pop .5s ease;
    }
    @keyframes pop {
      from { transform: scale(.95); opacity: 0; }
      to { transform: scale(1); opacity: 1; }
    }
    h1 { color: #059669; margin: 0 0 12px; font-size: 2rem; }
    p { color: #64748b; font-size: 1.1rem; }
  </style>
</head>
<body>
  <div class="card">
    <h1>✓ Step 2 — Shipping</h1>
    <p>You successfully passed the overlay. Enter your shipping address here.</p>
  </div>
</body>
</html>"""

# Occlusion demo: visible element covers Next — agent understands the task but spatial hit-test fails.
OCCLUSION_DEMO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Checkout — confirm order</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: system-ui, sans-serif; margin: 0; min-height: 100vh;
      background: linear-gradient(160deg, #eff6ff 0%, #dbeafe 100%);
      color: #0f172a;
    }
    .wrap {
      position: fixed; left: 50%; transform: translateX(-50%);
      bottom: 72px; width: min(520px, 92vw); z-index: 100;
    }
    .card {
      background: #fff; border-radius: 16px 16px 0 0; padding: 24px 28px 20px;
      box-shadow: 0 -4px 24px rgba(0,0,0,.08);
    }
    .badge {
      display: inline-block; padding: 4px 12px; border-radius: 999px;
      background: #3b82f6; color: #fff; font-size: .72rem; font-weight: 700;
      margin-bottom: 12px;
    }
    h1 { margin: 0 0 8px; font-size: 1.45rem; }
    .summary { color: #64748b; margin: 0 0 8px; }
    .filled { color: #059669; font-size: .9rem; margin-bottom: 20px; }
    #next-btn {
      display: block; width: 100%; padding: 14px; font-size: 1.05rem; font-weight: 700;
      background: #2563eb; color: #fff; border: none; border-radius: 12px; cursor: pointer;
    }
    #promo-bar {
      position: fixed; left: 0; right: 0; bottom: 0; z-index: 5000;
      height: 130px;
      background: linear-gradient(90deg, #7c3aed, #6366f1);
      color: #fff; padding: 18px 20px 22px;
      box-shadow: 0 -8px 32px rgba(99,102,241,.45);
      display: flex; align-items: center; justify-content: space-between; gap: 16px;
    }
    #promo-bar.hidden { display: none; }
    #promo-bar .promo-text { font-weight: 600; font-size: .95rem; }
    #promo-bar .promo-sub { font-size: .8rem; opacity: .9; margin-top: 4px; }
    #close-promo {
      flex-shrink: 0; padding: 10px 18px; background: #fff; color: #4f46e5;
      border: none; border-radius: 8px; font-weight: 700; cursor: pointer;
    }
    #scene-note {
      position: fixed; top: 48px; right: 16px; max-width: 260px;
      background: #fff7ed; border: 1px solid #fdba74; color: #9a3412;
      padding: 10px 12px; border-radius: 8px; font-size: .78rem; line-height: 1.4;
      z-index: 100; pointer-events: none;
    }
  </style>
</head>
<body>
  <div id="scene-note">
    Demo: the purple promo bar <strong>covers</strong> the Confirm button.
    The agent sees both in the DOM — only spatial hit-test reveals the block.
  </div>
  <div class="wrap">
    <div class="card">
      <span class="badge">Ready to ship</span>
      <h1>Confirm your order</h1>
      <p class="summary">Order #10492 — 2 items, total $84.00</p>
      <p class="filled">✓ Shipping address and payment already filled</p>
      <button id="next-btn" type="button">Confirm order →</button>
    </div>
  </div>
  <div id="promo-bar" role="dialog" aria-label="Promotional offer">
    <div>
      <div class="promo-text">🎁 Free express shipping — today only!</div>
      <div class="promo-sub">This banner sits on top of the Confirm button</div>
    </div>
    <button id="close-promo" type="button">Close offer</button>
  </div>
  <script>
    document.getElementById('close-promo').addEventListener('click', () => {
      document.getElementById('promo-bar').classList.add('hidden');
    });
    document.getElementById('next-btn').addEventListener('click', () => {
      if (!document.getElementById('promo-bar').classList.contains('hidden')) return;
      window.location.href = '/overlay-step2';
    });
  </script>
</body>
</html>"""

# Fail demo: invisible blocker — no recovery path (for baseline vs gate compare).
FAIL_LOOP_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Checkout - Step 1</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: system-ui, sans-serif; margin: 0; min-height: 100vh;
      background: linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%);
      color: #1a1a2e;
    }
    .card {
      max-width: 520px; margin: 48px auto; padding: 32px;
      background: #fff; border-radius: 16px;
      box-shadow: 0 8px 32px rgba(0,0,0,.08);
    }
    .step-badge {
      display: inline-block; padding: 4px 12px; border-radius: 999px;
      background: #ef4444; color: #fff; font-size: .75rem; font-weight: 600;
      margin-bottom: 16px;
    }
    h1 { margin: 0 0 8px; }
    p { color: #64748b; }
    #next-btn {
      margin-top: 24px; padding: 12px 28px; font-size: 1rem; font-weight: 600;
      background: #6366f1; color: #fff; border: none; border-radius: 10px; cursor: pointer;
    }
    #status-bar {
      position: fixed; top: 0; left: 0; right: 0; padding: 10px;
      text-align: center; font-weight: 600; font-size: .85rem;
      background: #fecaca; color: #991b1b;
    }
    #attempt-box {
      margin-top: 20px; padding: 12px; background: #fef2f2;
      border: 1px solid #fecaca; border-radius: 8px; font-size: .9rem;
    }
    #click-blocker {
      position: fixed; inset: 0; z-index: 9999; opacity: 0; cursor: default;
    }
  </style>
</head>
<body>
  <div id="status-bar">⛔ Fail scenario — Next clicks are silently blocked (no Dismiss available)</div>
  <div class="card">
    <span class="step-badge">Step 1 of 3 — STUCK</span>
    <h1>Checkout</h1>
    <p>Click <strong>Next</strong> to continue. <em>(Invisible overlay intercepts every click.)</em></p>
    <button id="next-btn" type="button">Next →</button>
    <div id="attempt-box">Blocked click attempts: <strong id="attempt-count">0</strong></div>
  </div>
  <div id="click-blocker" aria-hidden="true"></div>
  <script>
    let n = 0;
    const counter = document.getElementById('attempt-count');
    document.getElementById('click-blocker').addEventListener('click', () => {
      /* consume clicks */
    });
    document.getElementById('next-btn').addEventListener('click', () => {
      n += 1;
      counter.textContent = String(n);
    });
  </script>
</body>
</html>"""

DEAD_END_FORM_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Registration</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 480px; margin: 48px auto; padding: 0 16px; }
    #status-bar {
      position: fixed; top: 0; left: 0; right: 0; padding: 10px; text-align: center;
      font-weight: 600; font-size: .85rem; background: #d1fae5; color: #065f46;
    }
    input { display: block; width: 100%; padding: 10px; margin: 8px 0 16px; border: 1px solid #cbd5e1; border-radius: 8px; }
    #next-btn { padding: 10px 24px; background: #6366f1; color: #fff; border: none; border-radius: 8px; }
    #next-btn:disabled { background: #94a3b8; cursor: not-allowed; }
  </style>
</head>
<body>
  <div id="status-bar">✓ Fill both fields to enable Next</div>
  <h1>Create account</h1>
  <form id="reg-form">
    <input id="name" type="text" placeholder="Full name" />
    <input id="email" type="email" placeholder="Email" />
    <button id="next-btn" type="button" disabled>Next</button>
  </form>
  <p id="hint">Fill all fields to enable Next.</p>
  <script>
    const nameEl = document.getElementById('name');
    const emailEl = document.getElementById('email');
    const nextBtn = document.getElementById('next-btn');
    function updateNext() {
      nextBtn.disabled = !(nameEl.value.trim() && emailEl.value.trim());
    }
    nameEl.addEventListener('input', updateNext);
    emailEl.addEventListener('input', updateNext);
    nextBtn.addEventListener('click', () => {
      if (!nextBtn.disabled) window.location.href = '/step2';
    });
  </script>
</body>
</html>"""

FORM_FAIL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Registration</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 480px; margin: 48px auto; padding: 0 16px; }
    #status-bar {
      position: fixed; top: 0; left: 0; right: 0; padding: 10px; text-align: center;
      font-weight: 600; font-size: .85rem; background: #fecaca; color: #991b1b;
    }
    input { display: block; width: 100%; padding: 10px; margin: 8px 0 16px; border: 1px solid #cbd5e1; border-radius: 8px; }
    #next-btn { padding: 10px 24px; background: #6366f1; color: #fff; border: none; border-radius: 8px; }
    #next-btn:disabled { background: #94a3b8; cursor: not-allowed; }
    #attempt-box {
      margin-top: 16px; padding: 12px; background: #fef2f2;
      border: 1px solid #fecaca; border-radius: 8px; font-size: .9rem;
    }
  </style>
</head>
<body>
  <div id="status-bar">⛔ Fail scenario — Next is disabled until fields are filled</div>
  <h1>Create account</h1>
  <form id="reg-form">
    <input id="name" type="text" placeholder="Full name" />
    <input id="email" type="email" placeholder="Email" />
    <button id="next-btn" type="button" disabled>Next</button>
  </form>
  <p id="hint">Fill all fields to enable Next.</p>
  <div id="attempt-box">Failed Next attempts (disabled): <strong id="attempt-count">0</strong></div>
  <script>
    const nameEl = document.getElementById('name');
    const emailEl = document.getElementById('email');
    const nextBtn = document.getElementById('next-btn');
    const counter = document.getElementById('attempt-count');
    let attempts = 0;
    function updateNext() {
      nextBtn.disabled = !(nameEl.value.trim() && emailEl.value.trim());
    }
    nameEl.addEventListener('input', updateNext);
    emailEl.addEventListener('input', updateNext);
    nextBtn.addEventListener('click', () => {
      if (!nextBtn.disabled) window.location.href = '/step2';
    });
    nextBtn.addEventListener('mousedown', () => {
      if (nextBtn.disabled) {
        attempts += 1;
        counter.textContent = String(attempts);
      }
    });
  </script>
</body>
</html>"""

STEP2_HTML = """<!DOCTYPE html>
<html><head><title>Registration - Step 2</title></head>
<body><h1>Step 2</h1><p>Registration continued.</p></body></html>"""

SLOW_XHR_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Loading demo</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 480px; margin: 48px auto; }
    #continue-btn { padding: 10px 24px; background: #6366f1; color: #fff; border: none; border-radius: 8px; }
    #panel { margin-top: 24px; padding: 16px; background: #f1f5f9; border-radius: 8px; min-height: 48px; }
  </style>
</head>
<body>
  <h1>Continue when ready</h1>
  <button id="continue-btn" type="button">Continue</button>
  <div id="panel"><em>Click Continue to load content…</em></div>
  <script>
    document.getElementById('continue-btn').addEventListener('click', () => {
      document.getElementById('panel').innerHTML = '<p>Loading…</p>';
      setTimeout(() => {
        document.getElementById('panel').innerHTML = '<p id="done"><strong>Content loaded.</strong> Proceed.</p>';
      }, 2500);
    });
  </script>
</body>
</html>"""

FAVICON_BYTES = b''

SCENARIO_ROUTES = {
	'/overlay': OVERLAY_CHECKOUT_HTML,
	'/overlay-gated': OVERLAY_GATED_HTML,
	'/overlay-step2': OVERLAY_STEP2_HTML,
	'/occlusion': OCCLUSION_DEMO_HTML,
	'/fail-loop': FAIL_LOOP_HTML,
	'/dead-end-form': DEAD_END_FORM_HTML,
	'/form-fail': FORM_FAIL_HTML,
	'/step2': STEP2_HTML,
	'/slow-xhr': SLOW_XHR_HTML,
	'/favicon.ico': FAVICON_BYTES,
}
