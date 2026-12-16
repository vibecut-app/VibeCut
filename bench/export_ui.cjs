// Export a project the way the creator does: the real app in a browser,
// Export, "Export video". The captions and graphics are drawn by the app's
// own canvas code (overlayDraw.renderSchedule), so the file carries them.
// Prints one JSON line: {"job": <export job id>, "warnings": [...]}.
// Usage: node bench/export_ui.cjs <base url> <project id> [screenshot.png]
// (Playwright is preinstalled globally: NODE_PATH=$(npm root -g))
const { chromium } = require('playwright');
(async () => {
  const [base, pid, shot] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  p.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) });
  let job = null;
  p.on('response', async (r) => {
    if (r.request().method() === 'POST' && /\/api\/export$/.test(new URL(r.url()).pathname)) {
      try { job = (await r.json()).id } catch { /* not json */ }
    }
  });
  await p.goto(`${base}/#/p/${pid}/frames`);
  await p.getByRole('button', { name: /^Export/ }).first().click({ timeout: 30000 });
  const dlg = p.getByRole('dialog');
  const warnings = (await dlg.locator('.text-amber-200, [class*="amber"]').allTextContents()).map((s) => s.trim()).filter(Boolean);
  await dlg.getByRole('button', { name: 'Export video' }).click();
  const t0 = Date.now();
  while (!job && Date.now() - t0 < 30000) await p.waitForTimeout(200);
  if (!job) { console.log(JSON.stringify({ error: 'no export started', errors })); await b.close(); process.exit(1) }
  // wait for the render to finish, as the dialog does
  for (;;) {
    const s = await (await p.request.get(`${base}/api/export/${job}`)).json();
    if (['done', 'error', 'cancelled'].includes(s.stage)) break
    if (Date.now() - t0 > 30 * 60 * 1000) break
    await p.waitForTimeout(1000);
  }
  if (shot) await p.screenshot({ path: shot });
  console.log(JSON.stringify({ job, warnings, errors }));
  await b.close();
})();
