"""Styling constants for the digital twin Gradio app.

The brand palette lives in the `--twin-*` custom properties at the top of `CSS`, not as
Python constants — nothing on the Python side needs the hex values.
"""

EXAMPLES = [
    "How has Seyi led quality engineering teams?",
    "What is Seyi's experience with Databricks and data quality testing?",
    "What experience does Seyi have with agentic workflows and generative AI?",
    "Which roles is Seyi currently considering?",
]

CSS = """
:root {
  --twin-gold: #ecad0a;
  --twin-blue: #209dd7;
  --twin-purple: #753991;
  --twin-bg: #0d0d10;
  --twin-surface: #16161b;
  --twin-surface-2: #1c1c22;
  --twin-border: #2a2a32;
  --twin-border-strong: #3a3a44;
  --twin-text: #ececef;
  --twin-muted: #a5a5af;
  /* Text-bearing variants of the blue accent. `--twin-blue` stays #209dd7 for borders
     and hovers, but white on it is only 3.06:1 — below AA — so filled bubbles use the
     darker tone instead (5.60:1). */
  --twin-blue-bubble: #17708f;
  --twin-link: var(--twin-gold);
}

/* Light mode: Gradio adds `.dark` to <body> when dark; absence = light.
   Only the neutral palette flips — gold/blue/purple accents stay identical. */
body:not(.dark) {
  --twin-bg: #f4f4f6;
  --twin-surface: #ffffff;
  --twin-surface-2: #ededf0;
  --twin-border: #dcdce2;
  --twin-border-strong: #b8b8c0;
  --twin-text: #1a1a20;
  --twin-muted: #5a5a62;
  /* Gold on a light background is 1.81:1 — unreadable. Links get a dark amber in
     light mode (5.93:1) while keeping the same hue family as the gold accent. */
  --twin-link: #7a5800;
}

footer, .built-with, .show-api, .api-docs { display: none !important; }

html, body, gradio-app { background: var(--twin-bg) !important; }

/* ---------- Stable layout ---------- */
.gradio-container {
  background: var(--twin-bg) !important;
  color: var(--twin-text) !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
  width: 100% !important;
  max-width: 880px !important;
  min-width: 0 !important;
  margin: 0 auto !important;
  padding: 32px 24px 48px !important;
}
.gradio-container .main, .gradio-container .contain, .gradio-container .wrap {
  width: 100% !important;
  max-width: 100% !important;
  min-width: 0 !important;
}
.gradio-container * { min-width: 0; }

/* ---------- Header ---------- */
#twin-app h1 {
  color: var(--twin-text) !important;
  font-size: 26px !important;
  font-weight: 700 !important;
  letter-spacing: -0.02em !important;
  border-left: 3px solid var(--twin-gold);
  padding-left: 12px !important;
  margin: 4px 0 8px !important;
  text-align: left !important;
}
#twin-app .twin-role-line {
  color: var(--twin-text) !important;
  font-size: 14px !important;
  font-weight: 600 !important;
  margin: 0 0 4px !important;
}
#twin-app .twin-disclosure {
  color: var(--twin-muted) !important;
  font-size: 12px !important;
  font-style: italic;
  margin: 4px 0 16px !important;
}

/* ---------- Expertise chips ---------- */
#twin-chips {
  display: flex !important;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0 0 16px !important;
}
#twin-chips .twin-chip {
  display: inline-block;
  font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  padding: 5px 10px;
  border: 1px solid var(--twin-border-strong);
  color: var(--twin-text);
  background: var(--twin-surface-2);
}
#twin-chips .twin-chip:nth-child(4n+1) { border-color: var(--twin-gold); }
#twin-chips .twin-chip:nth-child(4n+2) { border-color: var(--twin-blue); }
#twin-chips .twin-chip:nth-child(4n+3) { border-color: var(--twin-purple); }

/* ---------- Privacy note / footer ---------- */
#twin-app .twin-privacy-note {
  color: var(--twin-muted) !important;
  font-size: 12px !important;
  margin: 12px 0 0 !important;
}
#twin-app .twin-footer {
  display: flex;
  align-items: center;
  gap: 14px;
  color: var(--twin-muted) !important;
  font-size: 12px !important;
  margin: 20px 0 0 !important;
  padding-top: 14px !important;
  border-top: 1px solid var(--twin-border) !important;
}
/* Gradio's own `.prose` styling colours anchors and SVGs inside a gr.HTML block and
   beats a plain `#twin-app .twin-footer a` rule — confirmed live: the anchor stayed one
   fixed colour across both themes while its parent <p> flipped correctly. Inheriting
   from that <p>, at a specificity Gradio's prose rules don't reach, is what actually
   holds. */
#twin-app p.twin-footer a,
#twin-app p.twin-footer a:link,
#twin-app p.twin-footer a:visited {
  display: inline-flex;
  align-items: center;
  color: inherit !important;
  text-decoration: none !important;
}
#twin-app p.twin-footer a:hover,
#twin-app p.twin-footer a:focus-visible { color: var(--twin-link) !important; }
#twin-app p.twin-footer a svg {
  width: 20px;
  height: 20px;
  color: inherit !important;
  fill: currentColor !important;
  stroke: none !important;
}

/* ---------- Sharp corners on structural pieces ---------- */
#twin-chatbot, #twin-chatbot *, #twin-app .block, #twin-app .form,
#twin-app button, #twin-app input, #twin-app textarea,
#twin-app .examples button {
  border-radius: 0 !important;
}

/* ---------- Block surfaces ---------- */
#twin-app .block, #twin-app .form { background: transparent !important; box-shadow: none !important; }

/* ---------- Hide the Chatbot label / header strip ---------- */
#twin-chatbot > .block-label,
#twin-chatbot > label,
#twin-chatbot .label-wrap,
#twin-chatbot .block-label,
#twin-chatbot > .label-container {
  display: none !important;
}

/* ---------- Chatbot frame ----------
   Stronger border than the rest of the page so the chat reads as its own surface
   rather than blending into the landing content above it. */
#twin-chatbot {
  background: var(--twin-surface) !important;
  border: 1px solid var(--twin-border-strong) !important;
  min-height: 460px !important;
  box-shadow: none !important;
}
#twin-chatbot .placeholder, #twin-chatbot .placeholder * { color: var(--twin-muted) !important; }

/* ---------- Message rows: strip parent backgrounds ---------- */
#twin-app .message-row,
#twin-app .message-row > div,
#twin-app .message-row .role,
#twin-app .message-wrap, #twin-app .bubble-wrap {
  background: transparent !important;
  border: 0 !important;
  box-shadow: none !important;
}

/* ---------- Reset borders on every bubble variant first ---------- */
#twin-app .message-row .message,
#twin-app .message-row .message-bubble,
#twin-app .message-row .bubble {
  border: 0 !important;
  box-shadow: none !important;
  padding: 6px 10px !important;
}

/* ---------- Bubble backgrounds (broad to cover Gradio variants) ---------- */
#twin-app .message-row.user-row .message,
#twin-app .message-row.user-row .message-bubble,
#twin-app .message-row.user-row .bubble,
#twin-app .message-row[data-role="user"] .message,
#twin-app .message-row[data-role="user"] .message-bubble {
  background: var(--twin-blue-bubble) !important;
  color: #ffffff !important;
}

#twin-app .message-row.bot-row .message,
#twin-app .message-row.bot-row .message-bubble,
#twin-app .message-row.bot-row .bubble,
#twin-app .message-row[data-role="assistant"] .message,
#twin-app .message-row[data-role="assistant"] .message-bubble {
  background: var(--twin-surface-2) !important;
  color: var(--twin-text) !important;
}

/* ---------- Purple stripe ----------
   Apply to every common bubble class for assistant rows (we don't know which
   one the running Gradio uses), then suppress on any *nested* instance so the
   stripe lands on the outermost matching element only — exactly one stripe. */
#twin-app .message-row.bot-row .message,
#twin-app .message-row.bot-row .bubble,
#twin-app .message-row.bot-row .message-bubble,
#twin-app .message-row[data-role="assistant"] .message,
#twin-app .message-row[data-role="assistant"] .bubble,
#twin-app .message-row[data-role="assistant"] .message-bubble {
  border-left: 2px solid var(--twin-purple) !important;
}

#twin-app .message-row.bot-row .message .message,
#twin-app .message-row.bot-row .message .bubble,
#twin-app .message-row.bot-row .message .message-bubble,
#twin-app .message-row.bot-row .bubble .message,
#twin-app .message-row.bot-row .bubble .bubble,
#twin-app .message-row.bot-row .bubble .message-bubble,
#twin-app .message-row.bot-row .message-bubble .message,
#twin-app .message-row.bot-row .message-bubble .bubble,
#twin-app .message-row.bot-row .message-bubble .message-bubble,
#twin-app .message-row[data-role="assistant"] .message .message,
#twin-app .message-row[data-role="assistant"] .message .bubble,
#twin-app .message-row[data-role="assistant"] .message .message-bubble,
#twin-app .message-row[data-role="assistant"] .bubble .message,
#twin-app .message-row[data-role="assistant"] .bubble .bubble,
#twin-app .message-row[data-role="assistant"] .bubble .message-bubble,
#twin-app .message-row[data-role="assistant"] .message-bubble .message,
#twin-app .message-row[data-role="assistant"] .message-bubble .bubble,
#twin-app .message-row[data-role="assistant"] .message-bubble .message-bubble {
  border-left: 0 !important;
}

/* ---------- Uniform font size in bubbles ----------
   The "first paragraph different size" was caused by a leaky `.prose p:first-of-type`
   selector. Force every paragraph in a bubble to the same size. */
#twin-app .message-row .message,
#twin-app .message-row .message-bubble,
#twin-app .message-row .bubble {
  font-size: 14px !important;
  line-height: 1.55 !important;
}
#twin-app .message-row .message p,
#twin-app .message-row .message-bubble p,
#twin-app .message-row .bubble p,
#twin-app .message-row .prose p {
  font-size: 14px !important;
  line-height: 1.55 !important;
  margin: 0 0 8px !important;
  color: inherit !important;
}
#twin-app .message-row .message p:last-child,
#twin-app .message-row .message-bubble p:last-child,
#twin-app .message-row .bubble p:last-child,
#twin-app .message-row .prose p:last-child { margin-bottom: 0 !important; }

/* Strip stray internal borders/backgrounds from anything inside a bubble */
#twin-app .message-row .message *,
#twin-app .message-row .message-bubble *,
#twin-app .message-row .bubble * {
  background: transparent !important;
  border-color: transparent !important;
  box-shadow: none !important;
  color: inherit !important;
}
#twin-app .message-row .message a,
#twin-app .message-row .message-bubble a {
  color: var(--twin-link) !important;
  text-decoration: underline;
}
/* User bubbles are a dark fill in both themes — a light-mode link colour chosen for a
   pale background would vanish on it, so links there stay light. */
#twin-app .message-row.user-row .message a,
#twin-app .message-row[data-role="user"] .message a,
#twin-app .message-row.user-row .message-bubble a,
#twin-app .message-row[data-role="user"] .message-bubble a {
  color: #ffffff !important;
}

/* ---------- Input row alignment ---------- */
#twin-app .input-row,
#twin-app .gr-input-row,
#twin-app .chat-input-row,
#twin-app form[class*="input"] { align-items: stretch !important; }

#twin-app textarea, #twin-app input[type="text"] {
  background: var(--twin-surface) !important;
  border: 1px solid var(--twin-border) !important;
  color: var(--twin-text) !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  font-size: 14px !important;
  padding: 12px 14px !important;
  line-height: 1.4 !important;
  min-height: 48px !important;
}
#twin-app textarea:focus, #twin-app input[type="text"]:focus {
  border-color: var(--twin-gold) !important;
  outline: none !important;
  box-shadow: 0 0 0 1px var(--twin-gold) !important;
}
#twin-app textarea::placeholder, #twin-app input::placeholder { color: var(--twin-muted) !important; }

/* ---------- Buttons ---------- */
#twin-app button {
  font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace !important;
  letter-spacing: 0.12em !important;
  text-transform: uppercase !important;
  font-size: 11px !important;
  font-weight: 600 !important;
  border: 1px solid var(--twin-border) !important;
  background: transparent !important;
  color: var(--twin-text) !important;
  padding: 0 16px !important;
  min-height: 48px !important;
  align-self: stretch !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  cursor: pointer;
  transition: background 0.12s ease, color 0.12s ease, border-color 0.12s ease;
}
#twin-app button:hover { border-color: var(--twin-gold) !important; color: var(--twin-gold) !important; }

#twin-app button.primary,
#twin-app button[variant="primary"],
#twin-app button.submit,
#twin-app button.submit-button,
#twin-app .submit-button,
#twin-app button.lg.primary {
  background: var(--twin-gold) !important;
  border: 1px solid var(--twin-gold) !important;
  color: #111111 !important;
  min-height: 48px !important;
  align-self: stretch !important;
  padding: 0 14px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
}
#twin-app button.primary:hover,
#twin-app button.submit:hover,
#twin-app .submit-button:hover,
#twin-app button.lg.primary:hover {
  background: #ffc320 !important;
  border-color: #ffc320 !important;
  color: #111111 !important;
}

/* ---------- Submit button as a chat bubble ----------
   Overrides the blanket `border-radius: 0` above for this control only, and drops the
   uppercase/letter-spacing treatment the other buttons get — the label is a sentence
   here, not a chip. The ::after triangle is the bubble's tail; it sits outside the
   button box, so the input row must not clip it. */
#twin-app button.primary,
#twin-app button.submit,
#twin-app button.submit-button,
#twin-app .submit-button,
#twin-app button.lg.primary {
  border-radius: 20px !important;
  text-transform: none !important;
  letter-spacing: 0.01em !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  font-size: 13px !important;
  font-weight: 600 !important;
  position: relative !important;
  overflow: visible !important;
  margin-bottom: 6px !important;
}
#twin-app button.primary::after,
#twin-app button.submit::after,
#twin-app button.submit-button::after,
#twin-app .submit-button::after,
#twin-app button.lg.primary::after {
  content: "";
  position: absolute;
  bottom: -6px;
  left: 16px;
  width: 0;
  height: 0;
  border-left: 7px solid transparent;
  border-right: 0 solid transparent;
  border-top: 7px solid var(--twin-gold);
}
#twin-app button.primary:hover::after,
#twin-app button.submit:hover::after,
#twin-app button.submit-button:hover::after,
#twin-app .submit-button:hover::after,
#twin-app button.lg.primary:hover::after {
  border-top-color: #ffc320;
}

/* The tail is drawn outside the button's box — anything clipping the input row would
   cut it off. */
#twin-app .input-row,
#twin-app .gr-input-row,
#twin-app .chat-input-row,
#twin-app form[class*="input"] { overflow: visible !important; }

#twin-app button.primary:focus-visible,
#twin-app button.submit-button:focus-visible,
#twin-app .submit-button:focus-visible { border-radius: 20px !important; }

/* ---------- Stop button: visually distinct from submit/clear/retry/copy ---------- */
#twin-app button.stop-button,
#twin-app .stop-button {
  background: transparent !important;
  border: 1px solid #d64545 !important;
  color: #d64545 !important;
  min-height: 48px !important;
  align-self: stretch !important;
  padding: 0 14px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
}
#twin-app button.stop-button:hover,
#twin-app .stop-button:hover {
  background: #d64545 !important;
  border-color: #d64545 !important;
  color: #ffffff !important;
}
#twin-app button.stop-button svg,
#twin-app .stop-button svg {
  color: currentColor !important;
  fill: currentColor !important;
  stroke: currentColor !important;
}

/* ---------- Submit-button icon: center vertically and size correctly ---------- */
#twin-app button.submit svg,
#twin-app button.submit-button svg,
#twin-app .submit-button svg,
#twin-app button.primary svg,
#twin-app button[variant="primary"] svg {
  width: 18px !important;
  height: 18px !important;
  margin: 0 auto !important;
  display: block !important;
  align-self: center !important;
  color: #111111 !important;
  fill: currentColor !important;
  stroke: currentColor !important;
}

/* ---------- Examples ---------- */
#twin-app .examples, #twin-app .examples-holder, #twin-app [data-testid="examples"] {
  background: transparent !important;
  padding: 0 !important;
  margin-top: 14px !important;
}
#twin-app .examples table, #twin-app .examples-table { background: transparent !important; border: 0 !important; }
#twin-app .examples button, #twin-app .example, #twin-app .examples td button, #twin-app [data-testid="examples"] button {
  background: var(--twin-surface) !important;
  border: 1px solid var(--twin-border) !important;
  color: var(--twin-text) !important;
  text-transform: none !important;
  letter-spacing: 0 !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
  font-size: 13px !important;
  font-weight: 400 !important;
  padding: 10px 14px !important;
  text-align: left !important;
  min-height: 0 !important;
  align-self: auto !important;
  display: inline-block !important;
}
#twin-app .examples button:hover, #twin-app .example:hover, #twin-app [data-testid="examples"] button:hover {
  border-color: var(--twin-blue) !important;
  color: var(--twin-blue) !important;
  background: var(--twin-surface) !important;
}

/* ---------- Icon buttons (clear, retry, copy) ---------- */
#twin-app .icon-button, #twin-chatbot .icon-button {
  color: var(--twin-muted) !important;
  background: transparent !important;
  border: 0 !important;
  min-height: 0 !important;
  align-self: auto !important;
  padding: 4px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
}
#twin-app .icon-button:hover, #twin-chatbot .icon-button:hover { color: var(--twin-gold) !important; }

/* ---------- Keyboard focus (visible independent of color/hover) ---------- */
#twin-app button:focus-visible,
#twin-app .icon-button:focus-visible,
#twin-app .examples button:focus-visible,
#twin-app .example:focus-visible,
#twin-app textarea:focus-visible,
#twin-app input:focus-visible,
#twin-app a:focus-visible {
  outline: 2px solid var(--twin-gold) !important;
  outline-offset: 2px !important;
}

/* Gold-filled controls (primary submit, stop) need a non-gold ring — a gold
   outline on a gold button reads as one blob, not a distinguishable focus state. */
#twin-app button.primary:focus-visible,
#twin-app button[variant="primary"]:focus-visible,
#twin-app button.submit:focus-visible,
#twin-app button.submit-button:focus-visible,
#twin-app .submit-button:focus-visible,
#twin-app button.lg.primary:focus-visible {
  outline-color: var(--twin-blue) !important;
}

/* ---------- Reduced motion ---------- */
@media (prefers-reduced-motion: reduce) {
  #twin-app *, #twin-app *::before, #twin-app *::after {
    transition: none !important;
    animation: none !important;
    scroll-behavior: auto !important;
  }
}

/* ---------- Scrollbar ---------- */
::-webkit-scrollbar { width: 10px; height: 10px; }
::-webkit-scrollbar-track { background: var(--twin-bg); }
::-webkit-scrollbar-thumb { background: var(--twin-border-strong); }
::-webkit-scrollbar-thumb:hover { background: var(--twin-purple); }

/* ---------- Selection ---------- */
::selection { background: var(--twin-gold); color: #111111; }

/* ---------- Mobile ---------- */
@media (max-width: 640px) {
  .gradio-container { padding: 22px 14px 36px !important; }
  #twin-app h1 { font-size: 22px !important; }
}

/* ---------- Header actions (Download CV / Contact Seyi) ---------- */
#twin-header-actions {
  gap: 10px !important;
  margin: 4px 0 16px !important;
}
#twin-header-actions button {
  min-height: 40px !important;
  flex: 0 0 auto !important;
  align-self: auto !important;
}

/* ---------- Download CV / Contact Seyi panels ----------
   Plain in-flow bordered sections rather than a fixed-position overlay: Gradio has no
   built-in focus trap, and a custom one would risk the fragile CSS/JS already
   documented elsewhere in this file. An in-flow panel stays fully keyboard- and
   screen-reader-navigable with no extra JS. */
#twin-cv-panel, #twin-contact-panel, #twin-reco-panel {
  background: var(--twin-surface) !important;
  border: 1px solid var(--twin-border-strong) !important;
  padding: 20px 108px 20px 20px !important;
  margin: 0 0 16px !important;
  position: relative !important;
}
#twin-cv-close, #twin-contact-close {
  position: absolute !important;
  top: 12px !important;
  right: 12px !important;
  min-height: 32px !important;
  padding: 0 10px !important;
}
#twin-cv-step-initial button,
#twin-cv-step-jd button,
#twin-cv-step-clarify button,
#twin-cv-step-result button {
  display: flex !important;
  width: 100%;
  margin: 6px 0 0 !important;
  text-align: left !important;
  justify-content: flex-start !important;
}
#twin-cv-panel textarea, #twin-contact-panel textarea, #twin-contact-panel input {
  width: 100% !important;
}
/* The recommendation strip is a single horizontal row holding the recommended CV, one
   button per alternative, and Contact. That is four controls with three approved CVs, so
   the row must wrap rather than squeeze — otherwise the labels truncate at mobile widths
   and at 200% zoom. `flex-basis` keeps two per line before dropping to one. */
#twin-reco-panel .form, #twin-reco-panel > div > div {
  flex-wrap: wrap !important;
}
#twin-reco-panel button {
  flex: 1 1 220px !important;
  min-width: 0 !important;
}
.twin-contact-linkedin {
  color: var(--twin-link) !important;
  font-size: 13px !important;
  text-decoration: underline;
}

/* ---------- Download buttons (render as <a>, not <button>) ---------- */
#twin-app a.lg, #twin-app a[href][download] {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace !important;
  letter-spacing: 0.04em !important;
  text-transform: none !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  border: 1px solid var(--twin-border) !important;
  color: var(--twin-text) !important;
  padding: 10px 14px !important;
  min-height: 40px !important;
  text-decoration: none !important;
  cursor: pointer;
}
#twin-app a.primary[href][download] {
  background: var(--twin-gold) !important;
  border-color: var(--twin-gold) !important;
  color: #111111 !important;
}
"""

JS = """
() => {
  document.title = 'Meet Seyi\\'s Career AI';

  // Re-focus the message field whenever Gradio re-enables it
  // (i.e. after the assistant finishes responding). Scoped to our own root
  // and the known textbox id so this never has to observe the whole document.
  const watchTextarea = (area) => {
    if (!area || area.dataset.twinWatched) return;
    area.dataset.twinWatched = '1';
    let wasDisabled = area.disabled || area.readOnly;
    new MutationObserver(() => {
      const isDisabled = area.disabled || area.readOnly;
      if (wasDisabled && !isDisabled) area.focus();
      wasDisabled = isDisabled;
    }).observe(area, { attributes: true, attributeFilter: ['disabled', 'readonly'] });
  };

  const attach = () => {
    const root = document.getElementById('twin-app');
    if (!root) return false;
    const area = root.querySelector('#twin-textbox textarea');
    if (!area) return false;
    area.focus();
    watchTextarea(area);
    return true;
  };

  if (!attach()) {
    // The textbox may not exist yet on first paint; watch only until it
    // appears, then disconnect — no open-ended whole-document observation.
    const appRoot = document.getElementById('twin-app') || document.body;
    const observer = new MutationObserver(() => { if (attach()) observer.disconnect(); });
    observer.observe(appRoot, { childList: true, subtree: true });
  }

  // Analytics bridge: the footer LinkedIn/GitHub icons are plain <a> tags inside a
  // gr.HTML block, so they have no Gradio click event of their own. Forward a real
  // click to the matching hidden gr.Button (twin-linkedin-track / twin-github-track),
  // whose Python handler logs the analytics event server-side. The links still
  // navigate normally (target="_blank"); this only adds a side-channel click.
  const bridgeAnalyticsLink = (hrefSubstring, hiddenBtnId) => {
    const hiddenBtn = document.querySelector('#' + hiddenBtnId + ' button');
    if (!hiddenBtn) return false;
    document.querySelectorAll(`a[href*="${hrefSubstring}"]`).forEach((anchor) => {
      if (anchor.dataset.twinTracked) return;
      anchor.dataset.twinTracked = '1';
      anchor.addEventListener('click', () => hiddenBtn.click());
    });
    return true;
  };

  const attachAnalyticsBridge = () => {
    const linkedinOk = bridgeAnalyticsLink('linkedin.com', 'twin-linkedin-track');
    const githubOk = bridgeAnalyticsLink('github.com', 'twin-github-track');
    return linkedinOk && githubOk;
  };

  if (!attachAnalyticsBridge()) {
    const appRoot = document.getElementById('twin-app') || document.body;
    const observer = new MutationObserver(() => {
      if (attachAnalyticsBridge()) observer.disconnect();
    });
    observer.observe(appRoot, { childList: true, subtree: true });
  }
}
"""
