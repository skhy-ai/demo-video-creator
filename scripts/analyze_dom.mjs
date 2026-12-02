#!/usr/bin/env node
/**
 * Live DOM Analyzer for demo-video-creator (v1.4).
 * Opens --url (optionally running --start-cmd and pre-actions --pre-steps),
 * inspects interactive DOM elements (inputs, selects, textareas, buttons, links),
 * flags ambiguous flows, captures initial console/page/network/layout errors,
 * and outputs dom_analysis.json + suggested browser_steps_draft.
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { chromium } from 'playwright';

const DEFAULT_PERMISSIONS = [
  'geolocation',
  'notifications',
  'clipboard-read',
  'clipboard-write',
  'camera',
  'microphone',
];

function parseArgs(argv) {
  const args = { readyTimeoutMs: 30000, permissions: DEFAULT_PERMISSIONS };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k === '--url') { args.url = v; i++; }
    else if (k === '--start-cmd') { args.startCmd = v; i++; }
    else if (k === '--pre-steps') { args.preSteps = v; i++; }
    else if (k === '--ready-timeout-ms') { args.readyTimeoutMs = Number(v) || 30000; i++; }
    else if (k === '--permissions') {
      args.permissions = v === 'none' ? [] : String(v).split(',').map((s) => s.trim()).filter(Boolean);
      i++;
    }
    else if (k === '--output') { args.output = v; i++; }
  }
  if (!args.url || !args.output) {
    console.error('Usage: node scripts/analyze_dom.mjs --url <url> --output <dom_analysis.json> [--start-cmd <cmd>] [--pre-steps <steps.json>] [--permissions list|none]');
    process.exit(1);
  }
  return args;
}

function findCachedChromiumExecutable() {
  const roots = [
    process.env.PLAYWRIGHT_BROWSERS_PATH,
    process.platform === 'win32'
      ? path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local'), 'ms-playwright')
      : process.platform === 'darwin'
        ? path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright')
        : path.join(os.homedir(), '.cache', 'ms-playwright'),
  ].filter(Boolean);
  for (const root of roots) {
    if (!fs.existsSync(root)) continue;
    for (const d of fs.readdirSync(root).sort().reverse()) {
      if (d.startsWith('chromium_headless_shell-') || d.startsWith('chromium-')) {
        const candidates = [
          path.join(root, d, 'chrome-headless-shell-win64', 'chrome-headless-shell.exe'),
          path.join(root, d, 'chrome-win', 'chrome.exe'),
          path.join(root, d, 'chrome-linux', 'chrome'),
          path.join(root, d, 'chrome-headless-shell-linux', 'chrome-headless-shell'),
        ];
        for (const c of candidates) {
          if (fs.existsSync(c)) return c;
        }
      }
    }
  }
  return null;
}

async function launchBrowser() {
  const launchArgs = ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'];
  try {
    return await chromium.launch({ headless: true, args: launchArgs });
  } catch (err) {
    const cached = findCachedChromiumExecutable();
    if (cached) return await chromium.launch({ headless: true, executablePath: cached, args: launchArgs });
    throw err;
  }
}

async function waitForUrl(url, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const resp = await fetch(url);
      if (resp.status < 500) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new Error(`Timed out waiting ${timeoutMs}ms for ${url}`);
}

function stopServer(child) {
  if (!child || child.pid == null) return;
  try {
    if (process.platform === 'win32') {
      spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
    } else {
      process.kill(-child.pid, 'SIGTERM');
    }
  } catch {}
}

async function main() {
  const args = parseArgs(process.argv);
  let serverProc = null;
  try {
    if (args.startCmd) {
      serverProc = spawn(args.startCmd, { shell: true, stdio: 'ignore', detached: process.platform !== 'win32' });
      await waitForUrl(args.url, args.readyTimeoutMs);
    }

    const browser = await launchBrowser();
    const context = await browser.newContext({
      viewport: { width: 1280, height: 800 },
      permissions: args.permissions,
    });
    if (args.permissions.length > 0) {
      await context.grantPermissions(args.permissions).catch(() => {});
    }
    const page = await context.newPage();
    page.on('dialog', (dialog) => dialog.accept().catch(() => {}));

    const consoleErrors = [];
    const pageErrors = [];
    const networkErrors = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => pageErrors.push(String(err)));
    page.on('response', (resp) => {
      if (resp.status() >= 400) networkErrors.push({ url: resp.url(), status: resp.status() });
    });

    await page.goto(args.url, { waitUntil: 'networkidle' });
    await page.waitForTimeout(600);

    if (args.preSteps && fs.existsSync(args.preSteps)) {
      const pre = JSON.parse(fs.readFileSync(args.preSteps, 'utf-8'));
      for (const st of pre) {
        if (st.action === 'click' && st.selector) await page.locator(st.selector).first().click();
        else if (st.action === 'fill' && st.selector) await page.locator(st.selector).first().fill(st.value || '');
        else if (st.action === 'goto' && st.url) await page.goto(st.url, { waitUntil: 'networkidle' });
        await page.waitForTimeout(st.waitMs || 800);
      }
    }

    const domSnapshot = await page.evaluate(() => {
      const selectorFor = (el) => {
        if (el.getAttribute('data-testid')) return `[data-testid="${el.getAttribute('data-testid')}"]`;
        if (el.id) return `#${el.id}`;
        if (el.getAttribute('name')) return `${el.tagName.toLowerCase()}[name="${el.getAttribute('name')}"]`;
        if (el.getAttribute('placeholder')) return `${el.tagName.toLowerCase()}[placeholder="${el.getAttribute('placeholder')}"]`;
        return el.tagName.toLowerCase();
      };

      const inputs = Array.from(document.querySelectorAll('input, textarea, select')).map((el) => ({
        tag: el.tagName.toLowerCase(),
        type: el.getAttribute('type') || (el.tagName.toLowerCase() === 'select' ? 'select' : 'text'),
        name: el.getAttribute('name') || '',
        placeholder: el.getAttribute('placeholder') || '',
        ariaLabel: el.getAttribute('aria-label') || '',
        selector: selectorFor(el),
        options: el.tagName.toLowerCase() === 'select'
          ? Array.from(el.querySelectorAll('option')).map((o) => o.value || o.textContent?.trim() || '').filter(Boolean)
          : [],
      }));

      const buttons = Array.from(document.querySelectorAll('button, [role="button"], input[type="submit"]'))
        .map((el) => ({
          text: (el.textContent || el.getAttribute('value') || '').trim(),
          selector: selectorFor(el),
          disabled: Boolean(el.disabled),
        }))
        .filter((b) => b.text || b.selector !== 'button');

      const links = Array.from(document.querySelectorAll('a[href]'))
        .map((el) => ({ text: (el.textContent || '').trim(), href: el.getAttribute('href') || '' }))
        .slice(0, 25);

      const horizontalOverflow = document.documentElement.scrollWidth > window.innerWidth + 2;
      const bodyEmpty = (document.body?.innerText || '').trim().length === 0;
      return { title: document.title, url: location.href, inputs, buttons, links, horizontalOverflow, bodyEmpty };
    });

    await browser.close();

    // Flag ambiguities for user clarification
    const ambiguities = [];
    const unlabeled = domSnapshot.inputs.filter((i) => !i.name && !i.placeholder && !i.ariaLabel);
    if (unlabeled.length > 0) {
      ambiguities.push({ kind: 'unlabeled_inputs', count: unlabeled.length, message: `${unlabeled.length} input(s) lack name/placeholder/aria-label; ask user what sample values to fill.` });
    }
    if (domSnapshot.inputs.some((i) => i.type === 'password') || domSnapshot.buttons.some((b) => /login|sign in|guest/i.test(b.text))) {
      ambiguities.push({ kind: 'auth_gate_detected', message: 'Authentication / login controls detected; confirm guest login or test credentials with user.' });
    }
    if (domSnapshot.buttons.length > 5) {
      ambiguities.push({ kind: 'multiple_actions', message: `${domSnapshot.buttons.length} interactive buttons found; confirm which primary user flow to demo.` });
    }

    // Build suggested fillable browser_steps_draft
    const suggestedSteps = [];
    for (const inp of domSnapshot.inputs.slice(0, 5)) {
      if (inp.tag === 'select' && inp.options.length > 0) {
        suggestedSteps.push({ action: 'select', selector: inp.selector, value: inp.options[0], caption: `Select ${inp.options[0]}`, waitMs: 900 });
      } else if (inp.type === 'checkbox') {
        suggestedSteps.push({ action: 'check', selector: inp.selector, caption: `Toggle ${inp.name || 'option'}`, waitMs: 700 });
      } else if (inp.type !== 'hidden' && inp.type !== 'submit') {
        const sampleVal = inp.type === 'email' ? 'demo@example.com' : (inp.placeholder || `Sample ${inp.name || 'input'}`);
        suggestedSteps.push({ action: 'fill', selector: inp.selector, value: sampleVal, caption: `Fill ${inp.name || inp.placeholder || 'field'}`, waitMs: 900 });
      }
    }
    if (domSnapshot.buttons.length > 0) {
      const primary = domSnapshot.buttons.find((b) => !b.disabled) || domSnapshot.buttons[0];
      const sel = primary.text ? `button:has-text('${primary.text.replace(/'/g, "\\'")}')` : primary.selector;
      suggestedSteps.push({ action: 'click', selector: sel, caption: `Click ${primary.text || 'Submit'}`, waitMs: 1400, screenshotName: 'after-interaction.png' });
    }

    const report = {
      analyzedAt: new Date().toISOString(),
      url: domSnapshot.url,
      title: domSnapshot.title,
      interactive: {
        inputs: domSnapshot.inputs,
        buttons: domSnapshot.buttons.slice(0, 20),
        links: domSnapshot.links,
      },
      ambiguities,
      initialErrors: {
        consoleErrors,
        pageErrors,
        networkErrors,
        horizontalOverflow: domSnapshot.horizontalOverflow,
        bodyEmpty: domSnapshot.bodyEmpty,
      },
      suggestedSteps,
    };

    const outPath = path.resolve(args.output);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, JSON.stringify(report, null, 2), 'utf-8');
    console.log(`DOM analysis complete (${domSnapshot.inputs.length} inputs, ${domSnapshot.buttons.length} buttons, ${ambiguities.length} ambiguity flag(s)). Written to: ${outPath}`);
  } finally {
    stopServer(serverProc);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
