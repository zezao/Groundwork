#!/usr/bin/env node
// Regenerates docs/design/stitch/{light,dark}/<screen>/screen.png from the
// screen's code.html. See docs/design/stitch/README.md for the pinned recipe.
//
// Usage:
//   make stitch-screens
//   PLAYWRIGHT_MODULE=/abs/path/to/playwright node scripts/render_stitch_screens.mjs [filter...]
//
// Optional positional filters limit rendering to screens whose path contains a
// substring, e.g. `... light/problem_catalog`.

import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readdir, stat } from 'node:fs/promises';
import path from 'node:path';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const STITCH_DIR = path.join(REPO_ROOT, 'docs', 'design', 'stitch');

// Pinned render recipe. Re-rendering the committed set with these settings and
// Playwright 1.65.2 reproduces every PNG byte-for-byte.
const VIEWPORT = { width: 1440, height: 900 };
const DEVICE_SCALE_FACTOR = 2;
const NETWORK_IDLE_TIMEOUT_MS = 20_000;
const SETTLE_MS = 800;

const THEMES = ['light', 'dark'];

function fail(message) {
  console.error(`\nrender_stitch_screens: ${message}\n`);
  process.exit(1);
}

function loadPlaywright() {
  const require = createRequire(import.meta.url);
  const candidates = [process.env.PLAYWRIGHT_MODULE, 'playwright'].filter(Boolean);
  let lastError;
  for (const candidate of candidates) {
    try {
      return require(candidate);
    } catch (error) {
      lastError = error;
    }
  }
  fail(
    'could not load Playwright. Run `make stitch-screens`, which installs the ' +
      'pinned toolchain into a local cache, or set PLAYWRIGHT_MODULE to a ' +
      'playwright package path. Underlying error: ' +
      (lastError && lastError.message),
  );
}

async function collectScreens(filters) {
  const screens = [];
  for (const theme of THEMES) {
    const themeDir = path.join(STITCH_DIR, theme);
    let entries;
    try {
      entries = await readdir(themeDir);
    } catch {
      fail(`missing theme directory: ${path.relative(REPO_ROOT, themeDir)}`);
    }
    for (const name of entries) {
      const dir = path.join(themeDir, name);
      const html = path.join(dir, 'code.html');
      try {
        const info = await stat(html);
        if (!info.isFile()) continue;
      } catch {
        continue;
      }
      const rel = path.relative(REPO_ROOT, dir);
      if (filters.length && !filters.some((f) => rel.includes(f))) continue;
      screens.push({ dir, html, rel });
    }
  }
  screens.sort((a, b) => a.rel.localeCompare(b.rel));
  return screens;
}

async function launchChromium(chromium) {
  try {
    return await chromium.launch();
  } catch (error) {
    fail(
      'could not launch Chromium. Install the pinned browser with ' +
        '`make stitch-screens` (it runs `playwright install chromium`) or ' +
        'install it manually and point PLAYWRIGHT_BROWSERS_PATH at it. ' +
        'Underlying error: ' +
        error.message,
    );
  }
}

async function main() {
  const args = process.argv.slice(2);
  if (args.includes('--help') || args.includes('-h')) {
    console.log(
      'Usage: node scripts/render_stitch_screens.mjs [filter...]\n' +
        'Renders every docs/design/stitch/{light,dark}/*/screen.png from code.html.\n' +
        'Optional filters match screen paths (substring).',
    );
    return;
  }

  const screens = await collectScreens(args);
  if (!screens.length) fail('no screens matched');

  const { chromium } = loadPlaywright();
  const browser = await launchChromium(chromium);
  const context = await browser.newContext({
    viewport: VIEWPORT,
    deviceScaleFactor: DEVICE_SCALE_FACTOR,
  });

  let failed = 0;
  try {
    for (const screen of screens) {
      const page = await context.newPage();
      try {
        await page.goto(pathToFileURL(screen.html).href, { waitUntil: 'load' });
        // Tailwind (CDN) and Google Fonts must finish; networkidle is best-effort
        // because a long-lived CDN connection would otherwise hang the run.
        await page
          .waitForLoadState('networkidle', { timeout: NETWORK_IDLE_TIMEOUT_MS })
          .catch(() => {});
        await page.evaluate(() =>
          document.fonts ? document.fonts.ready.then(() => true) : true,
        );
        await page.waitForTimeout(SETTLE_MS);
        const css = await page.evaluate(() => ({
          width: document.documentElement.scrollWidth,
          height: document.documentElement.scrollHeight,
        }));
        const out = path.join(screen.dir, 'screen.png');
        await page.screenshot({ path: out, fullPage: true });
        console.log(
          `rendered ${screen.rel}/screen.png  ` +
            `${css.width}x${css.height} css @${DEVICE_SCALE_FACTOR}x ` +
            `= ${css.width * DEVICE_SCALE_FACTOR}x${css.height * DEVICE_SCALE_FACTOR}px`,
        );
      } catch (error) {
        failed += 1;
        console.error(`FAILED ${screen.rel}: ${error.message}`);
      } finally {
        await page.close();
      }
    }
  } finally {
    await context.close();
    await browser.close();
  }

  if (failed) fail(`${failed} of ${screens.length} screens failed to render`);
  console.log(`\nRendered ${screens.length} screen(s).`);
}

await main();
