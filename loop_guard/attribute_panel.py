"""In-page attribute HUD — spatial, semantic, temporal signals (Extractor Engine demo)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from loop_guard.attribute_views import ExtractedAttributes

if TYPE_CHECKING:
	from browser_use.browser.session import BrowserSession

_HUD_INSTALL_SCRIPT = """
(function() {
  if (document.getElementById('loop-guard-hud')) return;
  const style = document.createElement('style');
  style.textContent = `
    #loop-guard-hud {
      position: fixed; top: 12px; left: 12px; z-index: 2147483646;
      width: min(340px, 42vw); max-height: 70vh; overflow-y: auto;
      font: 12px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace;
      background: rgba(15, 23, 42, 0.94); color: #e2e8f0;
      border: 1px solid #475569; border-radius: 10px;
      box-shadow: 0 8px 32px rgba(0,0,0,.35);
      pointer-events: none;
    }
    #loop-guard-hud .lg-head {
      padding: 10px 12px; font-weight: 700; font-size: 11px;
      letter-spacing: .06em; text-transform: uppercase;
      background: #6366f1; color: #fff; border-radius: 9px 9px 0 0;
    }
    #loop-guard-hud .lg-body { padding: 8px 10px 12px; }
    #loop-guard-hud .lg-section {
      margin: 8px 0 4px; font-size: 10px; font-weight: 700;
      color: #94a3b8; text-transform: uppercase; letter-spacing: .08em;
    }
    #loop-guard-hud table { width: 100%; border-collapse: collapse; }
    #loop-guard-hud td { padding: 2px 0; vertical-align: top; }
    #loop-guard-hud td:first-child { color: #64748b; width: 38%; padding-right: 6px; }
    #loop-guard-hud .ok td:last-child { color: #4ade80; }
    #loop-guard-hud .bad td:last-child { color: #f87171; font-weight: 600; }
    #loop-guard-hud .lg-verdict {
      margin-top: 8px; padding: 8px; border-radius: 6px; font-size: 11px;
    }
    #loop-guard-hud .lg-verdict.block { background: #450a0a; color: #fecaca; border: 1px solid #991b1b; }
    #loop-guard-hud .lg-verdict.pass { background: #052e16; color: #bbf7d0; border: 1px solid #166534; }
  `;
  document.head.appendChild(style);
  const hud = document.createElement('div');
  hud.id = 'loop-guard-hud';
  hud.innerHTML = '<div class="lg-head">Loop Guard — Extractor Engine</div><div class="lg-body" id="loop-guard-hud-body">Waiting for evaluation…</div>';
  document.body.appendChild(hud);
})();
"""


async def ensure_attribute_hud(browser_session: BrowserSession) -> None:
	page = await browser_session.get_current_page()
	if page is None:
		return
	session_id = await page._ensure_session()
	await browser_session.cdp_client.send.Runtime.evaluate(
		params={'expression': _HUD_INSTALL_SCRIPT, 'returnByValue': True},
		session_id=session_id,
	)


async def update_attribute_hud(
	browser_session: BrowserSession,
	attributes: ExtractedAttributes,
	*,
	p_loop: float,
	suppress: bool,
	cause: str | None,
) -> None:
	await ensure_attribute_hud(browser_session)
	page = await browser_session.get_current_page()
	if page is None:
		return
	session_id = await page._ensure_session()

	verdict_cls = 'block' if suppress else 'pass'
	verdict_label = 'SUPPRESSED — action blocked before execution' if suppress else 'CLEARED — action may proceed'
	cause_line = f'Cause: {cause}' if cause else ''

	body_html = attributes.format_html()
	payload = {
		'bodyHtml': body_html,
		'verdictClass': verdict_cls,
		'verdictLabel': verdict_label,
		'pLoop': f'{p_loop:.2f}',
		'causeLine': cause_line,
		'plainText': attributes.format_panel_text(),
	}

	update_script = f"""
(function() {{
  const body = document.getElementById('loop-guard-hud-body');
  if (!body) return;
  const data = {json.dumps(payload)};
  body.innerHTML = data.bodyHtml +
    '<div class="lg-verdict ' + data.verdictClass + '">' +
    data.verdictLabel + '<br>p_loop=' + data.pLoop +
    (data.causeLine ? '<br>' + data.causeLine : '') + '</div>';
}})();
"""
	await browser_session.cdp_client.send.Runtime.evaluate(
		params={'expression': update_script, 'returnByValue': True},
		session_id=session_id,
	)
