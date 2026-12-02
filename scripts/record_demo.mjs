#!/usr/bin/env node
/**
 * Universal Playwright Demo Video Recorder for demo-video-creator (v1.2).
 * Modes:
 *   --mode terminal : Renders scenes JSON in assets/terminal_player.html with ANSI colors & smooth scroll.
 *   --mode browser  : Opens a live URL (optionally started via --start-cmd), highlights elements, runs steps JSON.
 *   --mode both     : Records terminal scenes followed seamlessly by browser steps in one .webm.
 *   --mode spec     : Runs an existing Playwright .spec.ts/.spec.js file with video recording enabled.
 *   --mode electron : Launches an Electron app (--electron-entry main.js) via _electron.launch and records video.
 * Extras: --captions (floating step overlay + chapters.vtt/.txt), --export-mp4, --export-gif.
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { chromium, _electron as electron } from 'playwright';

const SCREEN_PRESETS = {
  'desktop-hd': { width: 1920, height: 1080 },
  'desktop-compact': { width: 1280, height: 800 },
  'square': { width: 1080, height: 1080 },
  'mobile-portrait': { width: 720, height: 1280 },
};

function parseViewport(spec) {
  const m = String(spec || '').match(/^(\d{3,4})x(\d{3,4})$/i);
  if (!m) return null;
  return { width: Number(m[1]), height: Number(m[2]) };
}

const DEFAULT_PERMISSIONS = [
  'geolocation',
  'notifications',
  'clipboard-read',
  'clipboard-write',
  'camera',
  'microphone',
];

function parseArgs(argv) {
  const args = {
    mode: 'terminal',
    scrollPauseMs: 3000,
    readyTimeoutMs: 30000,
    title: 'aimiddleware — Terminal Demo',
    prompt: 'dev@aimiddleware',
    exportMp4: false,
    exportGif: false,
    captions: false,
    strictDom: false,
    watermark: true,
    watermarkText: 'aimiddleware.io/tools',
    permissions: DEFAULT_PERMISSIONS,
    slidePlacement: 'intro',
    viewport: { width: 1280, height: 800 },
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--help' || k === '-h') {
      console.log(
        'Usage: node scripts/record_demo.mjs --mode terminal|browser|both|slides|spec|electron [--screen desktop-hd|desktop-compact|square|mobile-portrait] [--viewport 1280x800] [--slides slides.json] [--slide-placement intro|outro|only] [--scenes scenes.json] [--url http://localhost:5173] [--steps steps.json] [--dom-report dom_report.json] [--strict-dom] [--permissions list|none] [--icon path.png] [--no-watermark] [--spec test.spec.ts] [--electron-entry main.js] [--start-cmd "npm run dev"] [--captions] [--scroll-pause-ms 3000] [--export-mp4] [--export-gif] --out-video demo.webm'
      );
      process.exit(0);
    }
    if (k === '--export-mp4') { args.exportMp4 = true; continue; }
    if (k === '--export-gif') { args.exportGif = true; continue; }
    if (k === '--captions') { args.captions = true; continue; }
    if (k === '--strict-dom') { args.strictDom = true; continue; }
    if (k === '--no-watermark') { args.watermark = false; continue; }
    const v = argv[i + 1];
    if (k === '--mode') { args.mode = v; i++; }
    else if (k === '--scenes') { args.scenes = v; i++; }
    else if (k === '--slides') { args.slides = v; i++; }
    else if (k === '--slide-placement') { args.slidePlacement = v; i++; }
    else if (k === '--screen') { if (SCREEN_PRESETS[v]) args.viewport = SCREEN_PRESETS[v]; i++; }
    else if (k === '--viewport') { const vp = parseViewport(v); if (vp) args.viewport = vp; i++; }
    else if (k === '--url') { args.url = v; i++; }
    else if (k === '--steps') { args.steps = v; i++; }
    else if (k === '--dom-report') { args.domReport = v; i++; }
    else if (k === '--watermark-text') { args.watermarkText = v; i++; }
    else if (k === '--permissions') {
      args.permissions = v === 'none' ? [] : String(v).split(',').map((s) => s.trim()).filter(Boolean);
      i++;
    }
    else if (k === '--spec') { args.spec = v; i++; }
    else if (k === '--electron-entry') { args.electronEntry = v; i++; }
    else if (k === '--start-cmd') { args.startCmd = v; i++; }
    else if (k === '--ready-timeout-ms') { args.readyTimeoutMs = Number(v) || 30000; i++; }
    else if (k === '--out-video') { args.outVideo = v; i++; }
    else if (k === '--screenshots-dir') { args.screenshotsDir = v; i++; }
    else if (k === '--scroll-pause-ms') { args.scrollPauseMs = Number(v) || 3000; i++; }
    else if (k === '--title') { args.title = v; i++; }
    else if (k === '--prompt') { args.prompt = v; i++; }
  }
  if (!args.outVideo) {
    console.error('Error: --out-video is required.');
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
    const dirs = fs.readdirSync(root).sort().reverse();
    for (const d of dirs) {
      if (d.startsWith('chromium_headless_shell-') || d.startsWith('chromium-')) {
        const candidates = [
          path.join(root, d, 'chrome-headless-shell-win64', 'chrome-headless-shell.exe'),
          path.join(root, d, 'chrome-win', 'chrome.exe'),
          path.join(root, d, 'chrome-linux', 'chrome'),
          path.join(root, d, 'chrome-headless-shell-linux', 'chrome-headless-shell'),
          path.join(root, d, 'chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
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
    for (const ch of ['chrome', 'msedge']) {
      try { return await chromium.launch({ headless: true, channel: ch, args: launchArgs }); } catch {}
    }
    throw err;
  }
}

async function applyWatermark(page, text) {
  if (!text) return;
  try {
    await page.evaluate((label) => {
      if (document.getElementById('__demo_watermark_text')) return;
      const el = document.createElement('div');
      el.id = '__demo_watermark_text';
      el.textContent = label;
      el.style.cssText = [
        'position:fixed',
        'right:18px',
        'bottom:18px',
        'padding:6px 12px',
        'border-radius:8px',
        'background:rgba(11,16,27,0.82)',
        'border:1px solid rgba(56,189,248,0.45)',
        'color:#e2e8f0',
        'font:600 13px "Inter","Segoe UI",system-ui,sans-serif',
        'letter-spacing:0.02em',
        'box-shadow:0 4px 14px rgba(0,0,0,0.4)',
        'pointer-events:none',
        'z-index:2147483645',
      ].join(';');
      document.body.appendChild(el);
    }, text);
  } catch {}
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
  throw new Error(`Timed out waiting ${timeoutMs}ms for ${url} to become ready.`);
}

function startServer(cmd) {
  return spawn(cmd, { shell: true, stdio: 'ignore', detached: process.platform !== 'win32' });
}

function stopServer(child) {
  if (!child || child.pid == null) return;
  try {
    if (process.platform === 'win32') {
      spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
    } else {
      process.kill(-child.pid, 'SIGTERM');
    }
  } catch {
    try { child.kill('SIGTERM'); } catch {}
  }
}

function formatTs(ms, vtt = false) {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const hrs = Math.floor(totalSec / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  const remMs = Math.floor(ms % 1000);
  const pad2 = (n) => String(n).padStart(2, '0');
  const pad3 = (n) => String(n).padStart(3, '0');
  return vtt
    ? `${pad2(hrs)}:${pad2(mins)}:${pad2(secs)}.${pad3(remMs)}`
    : `${pad2(mins)}:${pad2(secs)}`;
}

function writeChapters(outVideoAbs, chapters) {
  if (!chapters.length) return;
  const base = outVideoAbs.replace(/\.webm$/i, '');
  const txtLines = chapters.map((c) => `${formatTs(c.startMs)} ${c.label}`);
  fs.writeFileSync(`${base}.chapters.txt`, txtLines.join('\n') + '\n', 'utf-8');

  const vttLines = ['WEBVTT', ''];
  chapters.forEach((c, idx) => {
    vttLines.push(String(idx + 1));
    vttLines.push(`${formatTs(c.startMs, true)} --> ${formatTs(c.endMs, true)}`);
    vttLines.push(c.label);
    vttLines.push('');
  });
  fs.writeFileSync(`${base}.chapters.vtt`, vttLines.join('\n'), 'utf-8');
}

async function showBrowserCaption(page, text) {
  await page.evaluate((msg) => {
    let el = document.getElementById('__demo_caption_toast');
    if (!el) {
      el = document.createElement('div');
      el.id = '__demo_caption_toast';
      el.style.cssText = [
        'position:fixed', 'left:50%', 'bottom:22px', 'transform:translateX(-50%)',
        'padding:8px 16px', 'border-radius:999px', 'background:rgba(15,23,42,0.92)',
        'border:1px solid #38bdf8', 'color:#f8fafc', 'font:600 13px system-ui,sans-serif',
        'box-shadow:0 8px 24px rgba(0,0,0,0.45)', 'z-index:2147483647', 'pointer-events:none',
      ].join(';');
      document.body.appendChild(el);
    }
    el.textContent = msg || '';
    el.style.display = msg ? 'block' : 'none';
  }, text);
}

async function highlightElement(page, locator) {
  try {
    const box = await locator.boundingBox();
    if (!box) return;
    await page.evaluate((b) => {
      let ring = document.getElementById('__demo_focus_ring');
      if (!ring) {
        ring = document.createElement('div');
        ring.id = '__demo_focus_ring';
        ring.style.cssText = [
          'position:fixed', 'pointer-events:none', 'z-index:2147483646',
          'border:3px solid #38bdf8', 'border-radius:8px',
          'box-shadow:0 0 0 4px rgba(56,189,248,0.28)', 'transition:all 180ms ease',
        ].join(';');
        document.body.appendChild(ring);
      }
      ring.style.left = `${Math.max(0, b.x - 4)}px`;
      ring.style.top = `${Math.max(0, b.y - 4)}px`;
      ring.style.width = `${b.width + 8}px`;
      ring.style.height = `${b.height + 8}px`;
      ring.style.opacity = '1';
    }, box);
    await page.waitForTimeout(350);
  } catch {}
}

async function runSlidesMode(page, args, chapters, t0) {
  if (!args.slides) return;
  const scriptDir = path.dirname(fileURLToPath(import.meta.url));
  const slidePlayerPath = path.resolve(scriptDir, '..', 'assets', 'slide_player.html');
  await page.goto(pathToFileURL(slidePlayerPath).href, { waitUntil: 'load' });

  const raw = JSON.parse(fs.readFileSync(args.slides, 'utf-8'));
  const slides = Array.isArray(raw) ? raw : (raw.slides || []);
  for (let i = 0; i < slides.length; i++) {
    const slide = slides[i];
    const startMs = Date.now() - t0;
    const label = slide.title || `Slide ${i + 1}`;
    await page.evaluate(
      ([s, idx, total, cap]) => window.renderSlide(s, idx, total, cap),
      [slide, i, slides.length, Boolean(args.captions)]
    );
    await page.waitForTimeout(slide.durationMs || 3500);
    chapters.push({ startMs, endMs: Date.now() - t0, label: `Slide: ${label}` });
    if (args.screenshotsDir) {
      fs.mkdirSync(args.screenshotsDir, { recursive: true });
      await page.screenshot({ path: path.join(args.screenshotsDir, `slide-${i + 1}.png`) });
    }
  }
}

async function runTerminalMode(page, args, chapters, t0) {
  if (!args.scenes) {
    console.error('Error: --scenes is required in terminal or both mode.');
    process.exit(1);
  }
  const scriptDir = path.dirname(fileURLToPath(import.meta.url));
  const playerPath = path.resolve(scriptDir, '..', 'assets', 'terminal_player.html');
  await page.goto(pathToFileURL(playerPath).href, { waitUntil: 'load' });
  await page.evaluate((t) => window.setAppTitle(t), args.title);

  const raw = JSON.parse(fs.readFileSync(args.scenes, 'utf-8'));
  const scenes = Array.isArray(raw) ? raw : (raw.scenes || []);

  for (let i = 0; i < scenes.length; i++) {
    const scene = scenes[i];
    const startMs = Date.now() - t0;
    const cmd = scene.command || '';
    const lines = (scene.output || '').split('\n');
    const label = scene.title || scene.id || `Scene ${i + 1}`;

    await page.evaluate(
      ([idx, total, title, prompt]) => window.startEntry(idx, total, title, prompt),
      [i, scenes.length, label, args.prompt]
    );
    if (args.captions) {
      await page.evaluate((c) => window.setCaption(c), scene.summary || label);
    }

    const cmdStep = Math.max(4, Math.ceil(cmd.length / 8));
    for (let c = 0; c <= cmd.length; c += cmdStep) {
      await page.evaluate(([txt]) => window.updateCurrentEntry(txt, '', true), [cmd.slice(0, c)]);
      await page.waitForTimeout(40);
    }
    await page.evaluate(([txt]) => window.updateCurrentEntry(txt, '', true), [cmd]);
    await page.waitForTimeout(160);

    const lineStep = Math.max(2, Math.ceil(lines.length / 7));
    for (let l = lineStep; l <= lines.length; l += lineStep) {
      await page.evaluate(
        ([cTxt, oTxt]) => window.updateCurrentEntry(cTxt, oTxt, false),
        [cmd, lines.slice(0, l).join('\n')]
      );
      await page.waitForTimeout(85);
    }
    await page.evaluate(
      ([cTxt, oTxt]) => window.updateCurrentEntry(cTxt, oTxt, false),
      [cmd, lines.join('\n')]
    );

    const metrics = await page.evaluate(() => window.getScrollMetrics());
    if (metrics.scrollHeight > metrics.clientHeight + 80) {
      const startTop = Math.max(0, metrics.scrollHeight - metrics.clientHeight - 450);
      const endTop = metrics.scrollHeight - metrics.clientHeight;
      await page.evaluate((top) => window.scrollStep(top), startTop);
      for (let t = startTop + 180; t <= endTop; t += 180) {
        await page.waitForTimeout(args.scrollPauseMs);
        await page.evaluate((top) => window.scrollStep(top), t);
      }
      await page.waitForTimeout(args.scrollPauseMs);
      await page.evaluate((top) => window.scrollStep(top), endTop);
    }

    await page.waitForTimeout(900);
    chapters.push({ startMs, endMs: Date.now() - t0, label });
    if (args.screenshotsDir && scene.id) {
      fs.mkdirSync(args.screenshotsDir, { recursive: true });
      await page.screenshot({ path: path.join(args.screenshotsDir, `${scene.id}.png`) });
    }
  }
}

function writeDomReport(reportPath, domErrors) {
  if (!reportPath) return;
  const abs = path.resolve(reportPath);
  fs.mkdirSync(path.dirname(abs), { recursive: true });
  const totalErrors =
    domErrors.consoleErrors.length +
    domErrors.pageErrors.length +
    domErrors.networkErrors.length +
    domErrors.stepErrors.length +
    domErrors.layoutIssues.length;

  const payload = {
    generatedAt: new Date().toISOString(),
    totalErrors,
    ...domErrors,
  };
  fs.writeFileSync(abs, JSON.stringify(payload, null, 2), 'utf-8');

  const mdPath = abs.replace(/\.json$/i, '.md');
  const mdLines = [
    '# DOM & Runtime Error Report',
    '',
    `- **Total Issues**: ${totalErrors}`,
    `- **Console Errors**: ${domErrors.consoleErrors.length}`,
    `- **Uncaught Page Errors**: ${domErrors.pageErrors.length}`,
    `- **HTTP >= 400 Network Errors**: ${domErrors.networkErrors.length}`,
    `- **Step / Selector Errors**: ${domErrors.stepErrors.length}`,
    `- **Layout / Overflow Issues**: ${domErrors.layoutIssues.length}`,
    '',
  ];
  if (totalErrors > 0) {
    mdLines.push('## Details');
    for (const c of domErrors.consoleErrors) mdLines.push(`- [console.error] (${c.url}) ${c.text}`);
    for (const p of domErrors.pageErrors) mdLines.push(`- [pageerror] (${p.url}) ${p.error}`);
    for (const n of domErrors.networkErrors) mdLines.push(`- [http ${n.status}] ${n.url}`);
    for (const s of domErrors.stepErrors) mdLines.push(`- [step ${s.stepIndex} ${s.action}] ${s.selector || ''} — ${s.error}`);
    for (const l of domErrors.layoutIssues) mdLines.push(`- [layout] ${l.url}: ${l.issue}`);
  } else {
    mdLines.push('No DOM, console, or network errors detected.');
  }
  fs.writeFileSync(mdPath, mdLines.join('\n') + '\n', 'utf-8');
  console.log(`DOM report written to: ${abs} (totalErrors=${totalErrors})`);
  return totalErrors;
}

async function runBrowserSteps(page, args, chapters, t0, domErrors) {
  const steps = args.steps ? JSON.parse(fs.readFileSync(args.steps, 'utf-8')) : [];
  for (let i = 0; i < steps.length; i++) {
    const step = steps[i];
    const startMs = Date.now() - t0;
    const label = step.caption || `${step.action} ${step.selector || step.url || ''}`.trim();
    if (args.captions) await showBrowserCaption(page, label);

    try {
      if (step.action === 'click' && step.selector) {
        const loc = page.locator(step.selector).first();
        await loc.waitFor({ state: 'visible', timeout: step.timeoutMs || 6000 });
        await loc.scrollIntoViewIfNeeded();
        await highlightElement(page, loc);
        await loc.click();
      } else if (step.action === 'fill' && step.selector) {
        const loc = page.locator(step.selector).first();
        await loc.waitFor({ state: 'visible', timeout: step.timeoutMs || 6000 });
        await loc.scrollIntoViewIfNeeded();
        await highlightElement(page, loc);
        await loc.fill(step.value || '');
      } else if (step.action === 'select' && step.selector) {
        const loc = page.locator(step.selector).first();
        await loc.waitFor({ state: 'visible', timeout: step.timeoutMs || 6000 });
        await highlightElement(page, loc);
        await loc.selectOption(step.value || '');
      } else if (step.action === 'check' && step.selector) {
        const loc = page.locator(step.selector).first();
        await highlightElement(page, loc);
        await loc.check();
      } else if (step.action === 'uncheck' && step.selector) {
        const loc = page.locator(step.selector).first();
        await highlightElement(page, loc);
        await loc.uncheck();
      } else if (step.action === 'press' && step.selector) {
        const loc = page.locator(step.selector).first();
        await highlightElement(page, loc);
        await loc.press(step.value || 'Enter');
      } else if (step.action === 'hover' && step.selector) {
        const loc = page.locator(step.selector).first();
        await highlightElement(page, loc);
        await loc.hover();
      } else if (step.action === 'waitForSelector' && step.selector) {
        await page.locator(step.selector).first().waitFor({ state: 'visible', timeout: step.timeoutMs || 8000 });
      } else if (step.action === 'waitForText' && step.value) {
        await page.getByText(step.value).first().waitFor({ state: 'visible', timeout: step.timeoutMs || 8000 });
      } else if (step.action === 'scroll') {
        await page.waitForTimeout(args.scrollPauseMs);
        await page.evaluate((y) => window.scrollBy({ top: y, behavior: 'smooth' }), step.y || 500);
      } else if (step.action === 'goto' && step.url) {
        await page.goto(step.url, { waitUntil: 'networkidle' });
      }

      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
      if (overflow) {
        domErrors.layoutIssues.push({ url: page.url(), issue: 'Horizontal overflow detected' });
      }
    } catch (err) {
      domErrors.stepErrors.push({
        stepIndex: i,
        action: step.action,
        selector: step.selector || step.url || '',
        error: String(err.message || err),
      });
    }

    await page.waitForTimeout(step.waitMs || 1400);
    chapters.push({ startMs, endMs: Date.now() - t0, label });
    if (args.screenshotsDir && step.screenshotName) {
      fs.mkdirSync(args.screenshotsDir, { recursive: true });
      await page.screenshot({ path: path.join(args.screenshotsDir, step.screenshotName) });
    }
  }
}

async function runBrowserMode(page, args, chapters, t0, domErrors) {
  if (!args.url) {
    console.error('Error: --url is required in browser or both mode.');
    process.exit(1);
  }
  await page.goto(args.url, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1000);
  await runBrowserSteps(page, args, chapters, t0, domErrors);
}

function runSpecMode(args, outAbs) {
  if (!args.spec) {
    console.error('Error: --spec is required in spec mode.');
    process.exit(1);
  }
  const tmpResults = path.join(path.dirname(outAbs), '_pw_spec_results');
  fs.mkdirSync(tmpResults, { recursive: true });
  const env = { ...process.env, PLAYWRIGHT_VIDEO: 'on' };
  const res = spawnSync('npx', ['playwright', 'test', args.spec, '--output', tmpResults], {
    stdio: 'inherit',
    shell: true,
    env,
  });
  // Locate recorded .webm from Playwright test output
  const findWebm = (dir) => {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) {
        const hit = findWebm(full);
        if (hit) return hit;
      } else if (ent.name.endsWith('.webm')) {
        return full;
      }
    }
    return null;
  };
  const found = findWebm(tmpResults);
  if (found) {
    if (fs.existsSync(outAbs)) fs.unlinkSync(outAbs);
    fs.copyFileSync(found, outAbs);
    console.log(`Saved spec demo video to: ${outAbs} (${fs.statSync(outAbs).size} bytes)`);
  } else if (res.status !== 0) {
    process.exit(res.status || 1);
  }
}

function maybeExportFfmpeg(webmPath, args) {
  if (!args.exportMp4 && !args.exportGif) return;
  const probe = spawnSync('ffmpeg', ['-version'], { stdio: 'ignore' });
  if (probe.status !== 0) {
    console.warn('[Notice] ffmpeg not found on PATH; skipping MP4/GIF export.');
    return;
  }
  if (args.exportMp4) {
    const mp4Out = webmPath.replace(/\.webm$/i, '.mp4');
    const r = spawnSync('ffmpeg', ['-y', '-i', webmPath, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', mp4Out], { stdio: 'ignore' });
    if (r.status === 0) console.log(`Exported MP4: ${mp4Out}`);
  }
  if (args.exportGif) {
    const gifOut = webmPath.replace(/\.webm$/i, '.gif');
    const r = spawnSync('ffmpeg', ['-y', '-i', webmPath, '-vf', 'fps=12,scale=960:-1:flags=lanczos', gifOut], { stdio: 'ignore' });
    if (r.status === 0) console.log(`Exported GIF: ${gifOut}`);
  }
}

async function main() {
  const args = parseArgs(process.argv);
  const outAbs = path.resolve(args.outVideo);
  const videoDir = path.dirname(outAbs);
  fs.mkdirSync(videoDir, { recursive: true });

  if (args.mode === 'spec') {
    runSpecMode(args, outAbs);
    maybeExportFfmpeg(outAbs, args);
    return;
  }

  let serverProc = null;
  const chapters = [];
  const t0 = Date.now();
  try {
    if (args.startCmd && args.url) {
      serverProc = startServer(args.startCmd);
      await waitForUrl(args.url, args.readyTimeoutMs);
    }

    if (args.mode === 'electron') {
      if (!args.electronEntry) {
        console.error('Error: --electron-entry is required in electron mode.');
        process.exit(1);
      }
      const electronApp = await electron.launch({
        args: [args.electronEntry],
        recordVideo: { dir: videoDir, size: { width: 1280, height: 800 } },
      });
      const page = await electronApp.firstWindow();
      const eDomErrors = { consoleErrors: [], pageErrors: [], networkErrors: [], stepErrors: [], layoutIssues: [] };
      await runBrowserSteps(page, args, chapters, t0, eDomErrors);
      const video = page.video();
      await electronApp.close();
      if (video) {
        const tmpPath = await video.path();
        if (fs.existsSync(outAbs)) fs.unlinkSync(outAbs);
        fs.renameSync(tmpPath, outAbs);
      }
      writeChapters(outAbs, chapters);
      console.log(`Saved Electron demo video to: ${outAbs} (${fs.statSync(outAbs).size} bytes)`);
      maybeExportFfmpeg(outAbs, args);
      return;
    }

    const browser = await launchBrowser();
    const context = await browser.newContext({
      viewport: args.viewport,
      permissions: args.permissions,
      recordVideo: { dir: videoDir, size: args.viewport },
    });
    if (args.permissions.length > 0) {
      await context.grantPermissions(args.permissions).catch(() => {});
    }
    const page = await context.newPage();
    page.on('dialog', (dialog) => dialog.accept().catch(() => {}));

    if (args.watermark && args.watermarkText) {
      page.on('load', () => { applyWatermark(page, args.watermarkText).catch(() => {}); });
    }

    const domErrors = {
      consoleErrors: [],
      pageErrors: [],
      networkErrors: [],
      stepErrors: [],
      layoutIssues: [],
    };
    page.on('console', (msg) => {
      if (msg.type() === 'error') domErrors.consoleErrors.push({ url: page.url(), text: msg.text() });
    });
    page.on('pageerror', (err) => domErrors.pageErrors.push({ url: page.url(), error: String(err) }));
    page.on('response', (resp) => {
      if (resp.status() >= 400) domErrors.networkErrors.push({ url: resp.url(), status: resp.status() });
    });

    if (args.slides && (args.slidePlacement === 'intro' || args.mode === 'slides' || args.slidePlacement === 'only')) {
      await runSlidesMode(page, args, chapters, t0);
    }

    if (args.mode !== 'slides' && args.slidePlacement !== 'only') {
      if (args.mode === 'browser') {
        await runBrowserMode(page, args, chapters, t0, domErrors);
      } else if (args.mode === 'both') {
        await runTerminalMode(page, args, chapters, t0);
        await runBrowserMode(page, args, chapters, t0, domErrors);
      } else {
        await runTerminalMode(page, args, chapters, t0);
      }
    }

    if (args.slides && args.slidePlacement === 'outro' && args.mode !== 'slides') {
      await runSlidesMode(page, args, chapters, t0);
    }

    const video = page.video();
    await context.close();
    await browser.close();

    const reportPath = args.domReport || (args.mode === 'browser' || args.mode === 'both' ? outAbs.replace(/\.webm$/i, '.dom_report.json') : null);
    const totalDomErrors = writeDomReport(reportPath, domErrors) || 0;

    if (video) {
      const tmpPath = await video.path();
      if (fs.existsSync(outAbs)) fs.unlinkSync(outAbs);
      fs.renameSync(tmpPath, outAbs);
      writeChapters(outAbs, chapters);
      console.log(`Saved demo video to: ${outAbs} (${fs.statSync(outAbs).size} bytes)`);
      maybeExportFfmpeg(outAbs, args);
    }

    if (args.strictDom && totalDomErrors > 0) {
      console.error(`Strict DOM check failed: ${totalDomErrors} DOM/runtime error(s) detected.`);
      process.exit(2);
    }
  } finally {
    stopServer(serverProc);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
