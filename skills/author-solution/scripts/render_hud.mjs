#!/usr/bin/env node
/**
 * render_hud.mjs — Render a transparent overlay (labels, measured numbers) or a
 * cropped still of a real UI page.
 *
 * It renders one still image. Do not use it to build video frames of a UI: a demo
 * shows the running product, recorded in real time.
 *
 * Usage:
 *   node render_hud.mjs --input hud.html --output hud.png [--width 1920 --height 1080]
 *   node render_hud.mjs --input http://127.0.0.1:8080 --output ui.png \
 *     --selector "#transcript-panel" --hide ".sidebar,.filter-bar" --opaque
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';

// Playwright is not a dependency of this repository. Use, in order: the module
// PLAYWRIGHT_MODULE points at, the current project's copy, the npm global install,
// the package behind a playwright command on PATH.
function loadChromium() {
  const roots = [path.join(process.cwd(), 'noop.js')];
  try {
    roots.push(path.join(execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim(), 'noop.js'));
  } catch {
    // npm is not on PATH.
  }
  for (const dir of (process.env.PATH ?? '').split(path.delimiter)) {
    for (const command of ['playwright', 'playwright-cli']) {
      const bin = path.join(dir, command);
      if (dir && fs.existsSync(bin)) roots.push(fs.realpathSync(bin));
    }
  }
  const names = process.env.PLAYWRIGHT_MODULE
    ? [path.resolve(process.env.PLAYWRIGHT_MODULE)]
    : ['playwright', 'playwright-core'];
  for (const root of roots) {
    const require = createRequire(root);
    for (const name of names) {
      try {
        return require(name).chromium;
      } catch (err) {
        if (err.code !== 'MODULE_NOT_FOUND') throw err;
      }
    }
  }
  throw new Error('Playwright not found. Run "npm install -g playwright && playwright install chromium", or set PLAYWRIGHT_MODULE.');
}

function parseArgs(argv) {
  const opts = {
    width: 1920,
    height: 1080,
    dpr: 1,
    padding: 0,
    waitMs: 200,
    omitBackground: true,
    hide: [],
  };

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const next = argv[i + 1];
    switch (arg) {
      case '--input':
      case '-i':
        opts.input = next;
        i += 1;
        break;
      case '--output':
      case '-o':
        opts.output = next;
        i += 1;
        break;
      case '--width':
        opts.width = Number(next);
        i += 1;
        break;
      case '--height':
        opts.height = Number(next);
        i += 1;
        break;
      case '--dpr':
        opts.dpr = Number(next);
        i += 1;
        break;
      case '--selector':
      case '-s':
        opts.selector = next;
        i += 1;
        break;
      case '--padding':
        opts.padding = Number(next);
        i += 1;
        break;
      case '--hide':
        opts.hide = next
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean);
        i += 1;
        break;
      case '--css':
        opts.css = next;
        i += 1;
        break;
      case '--wait-ms':
        opts.waitMs = Number(next);
        i += 1;
        break;
      case '--opaque':
        opts.omitBackground = false;
        break;
      case '--omit-background':
        opts.omitBackground = true;
        break;
      case '--help':
      case '-h':
        printHelp();
        process.exit(0);
      default:
        if (!arg.startsWith('-') && !opts.input) {
          opts.input = arg;
        } else {
          throw new Error(`Unknown argument: ${arg}`);
        }
    }
  }

  if (!opts.input || !opts.output) {
    printHelp();
    throw new Error('Both --input and --output are required.');
  }
  return opts;
}

function printHelp() {
  console.log(`Usage: node render_hud.mjs --input <file|url> --output <out.png> [options]

Options:
  --width <px>        Viewport width (default: 1920)
  --height <px>       Viewport height (default: 1080)
  --dpr <n>           Device scale factor (default: 1)
  --selector <css>    Wait for, scroll to, and crop to target selector bounding box
  --padding <px>      Extra padding around --selector crop (default: 0)
  --hide <s1,s2,...>  Comma-separated CSS selectors to hide (display: none !important)
  --css <string>      Extra focus CSS injected before screenshot
  --wait-ms <ms>      Settle delay before screenshot (default: 200)
  --omit-background   Transparent RGBA PNG output (default: true)
  --opaque            Disable transparent background (for full UI capture)
`);
}

function resolveTarget(input) {
  if (/^https?:\/\//i.test(input) || /^file:\/\//i.test(input)) {
    return input;
  }
  const abs = path.resolve(input);
  if (!fs.existsSync(abs)) {
    throw new Error(`Input file not found: ${abs}`);
  }
  return pathToFileURL(abs).href;
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const targetUrl = resolveTarget(opts.input);
  fs.mkdirSync(path.dirname(path.resolve(opts.output)), { recursive: true });

  const browser = await loadChromium().launch({ headless: true });
  try {
    const context = await browser.newContext({
      viewport: { width: opts.width, height: opts.height },
      deviceScaleFactor: opts.dpr,
    });
    const page = await context.newPage();
    await page.goto(targetUrl, { waitUntil: 'networkidle' });

    const cssParts = [];
    if (opts.omitBackground) {
      cssParts.push('html, body { background: transparent !important; }');
    }
    if (opts.hide.length > 0) {
      cssParts.push(`${opts.hide.join(', ')} { display: none !important; }`);
    }
    if (opts.css) {
      cssParts.push(opts.css);
    }
    if (cssParts.length > 0) {
      await page.addStyleTag({ content: cssParts.join('\n') });
    }

    let clip;
    if (opts.selector) {
      const locator = page.locator(opts.selector).first();
      await locator.waitFor({ state: 'visible', timeout: 10000 });
      await locator.scrollIntoViewIfNeeded();
      if (opts.waitMs > 0) {
        await page.waitForTimeout(opts.waitMs);
      }
      const box = await locator.boundingBox();
      if (!box || box.width <= 0 || box.height <= 0) {
        throw new Error(`Selector "${opts.selector}" has no visible bounding box.`);
      }
      const pad = Math.max(0, opts.padding);
      const x = Math.max(0, Math.floor(box.x - pad));
      const y = Math.max(0, Math.floor(box.y - pad));
      const maxW = opts.width - x;
      const maxH = opts.height - y;
      clip = {
        x,
        y,
        width: Math.min(maxW, Math.ceil(box.width + pad * 2)),
        height: Math.min(maxH, Math.ceil(box.height + pad * 2)),
      };
    } else if (opts.waitMs > 0) {
      await page.waitForTimeout(opts.waitMs);
    }

    await page.screenshot({
      path: opts.output,
      omitBackground: opts.omitBackground,
      clip,
    });

    console.log(
      JSON.stringify({
        ok: true,
        output: path.resolve(opts.output),
        omitBackground: opts.omitBackground,
        clip: clip || { x: 0, y: 0, width: opts.width, height: opts.height },
      }),
    );
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(`[render_hud] ERROR: ${err.message}`);
  process.exit(1);
});
