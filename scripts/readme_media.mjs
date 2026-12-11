#!/usr/bin/env node
// Capture the README screenshots and hero GIF from the running application.
//
// This is development tooling, not product code. It uses the pinned Playwright
// toolchain from the Stitch render recipe (docs/design/stitch/README.md), seeds
// nothing itself, and expects ``scripts/readme_media_seed.py`` to have written
// ``<workdir>/seed.json`` first. ``make readme-media`` runs both steps in order.
//
// Usage:
//   make readme-media
//   node scripts/readme_media.mjs [--workdir DIR] [--base-url URL]
//     [--skip-servers] [--gif-only]
//
// Requires ffmpeg on PATH for the GIF assembly.

import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
import { mkdir, readFile, rm, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(SCRIPT_DIR, '..');
const MEDIA_DIR = path.join(REPO_ROOT, 'docs', 'media');

const VIEWPORT = { width: 1440, height: 900 };
const DEVICE_SCALE_FACTOR = 2;
// Record the GIF at 1600 x 1000 so the wider canvas leaves room for the
// selection inspector to stay open while components are added and connected.
// The frames are downscaled to 960 px for the README.
const GIF_VIEWPORT = { width: 1600, height: 1000 };
const GIF_OUTPUT_WIDTH = 960;
const GIF_MAX_SECONDS = 12;
const GIF_MIN_SECONDS = 8;
// Idle hold on the loaded workbench before the first interaction. The clip
// starts just after the workbench renders, so this hold is what the loop shows
// before the first add; it also absorbs any offset between the wall-clock
// timestamp and the first frame Chromium writes.
const GIF_LEAD_IN_SECONDS = 1.2;
// Extra recording after the final beat. The clip is trimmed back to the
// interaction end, but this padding guarantees the last beat is present even
// when the video's real start drifts past the measured origin.
const GIF_TAIL_SECONDS = 1.5;
// Resting hold on the final state so the loop ends on a readable composition.
const GIF_FINAL_HOLD_MS = 1200;
const SETTLE_MS = 500;

const ARCHITECTURES = [
  { key: 'minimal', label: 'Minimal', nodes: 3 },
  { key: 'read-optimized', label: 'Read-optimized', nodes: 8 },
  { key: 'sharded', label: 'Sharded', nodes: 10 },
];

function fail(message) {
  console.error(`\nreadme_media: ${message}\n`);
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
    'could not load Playwright. Run `make readme-media`, which installs the ' +
      'pinned toolchain into a local cache, or set PLAYWRIGHT_MODULE to a ' +
      'playwright package path. Underlying error: ' +
      (lastError && lastError.message),
  );
}

function parseArgs(argv) {
  const options = {
    workdir: path.join(REPO_ROOT, '.readme-media'),
    baseUrl: null,
    skipServers: false,
    gifOnly: false,
  };
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--workdir') {
      options.workdir = path.resolve(argv[++index]);
    } else if (arg === '--base-url') {
      options.baseUrl = argv[++index];
    } else if (arg === '--skip-servers') {
      options.skipServers = true;
    } else if (arg === '--gif-only') {
      options.gifOnly = true;
    } else if (arg === '--help' || arg === '-h') {
      console.log(
        'Usage: node scripts/readme_media.mjs [--workdir DIR] ' +
          '[--base-url URL] [--skip-servers] [--gif-only]',
      );
      process.exit(0);
    } else {
      fail(`unknown argument ${JSON.stringify(arg)}`);
    }
  }
  return options;
}

async function waitForUrl(url, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let lastError;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
      lastError = new Error(`HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  fail(`${label} did not become ready at ${url}: ${lastError?.message ?? 'timeout'}`);
}

function startServer(command, args, env) {
  const child = spawn(command, args, {
    cwd: REPO_ROOT,
    env: { ...process.env, ...env },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const chunks = [];
  child.stdout.on('data', (chunk) => chunks.push(chunk));
  child.stderr.on('data', (chunk) => chunks.push(chunk));
  child.on('exit', (code) => {
    if (code && code !== 0 && !child.killed) {
      console.error(`\n${command} exited with ${code}:\n${Buffer.concat(chunks)}`);
    }
  });
  return child;
}

function stopServer(child) {
  if (child && child.exitCode === null && !child.killed) {
    child.kill('SIGTERM');
  }
}

async function readSeed(workdir) {
  const seedPath = path.join(workdir, 'seed.json');
  try {
    return JSON.parse(await readFile(seedPath, 'utf8'));
  } catch (error) {
    fail(
      `could not read ${seedPath}: ${error.message}. Run ` +
        '`uv run python scripts/readme_media_seed.py --workdir ' +
        `${path.relative(REPO_ROOT, workdir)}` +
        '` first (or use `make readme-media`).',
    );
  }
}

async function newPage(browser, sessionId, theme, baseUrl, { viewport, deviceScaleFactor }) {
  const context = await browser.newContext({ viewport, deviceScaleFactor });
  await context.addInitScript(
    ({ sid, nextTheme }) => {
      window.localStorage.setItem('groundwork-session-id', sid);
      window.localStorage.setItem('groundwork-theme', nextTheme);
    },
    { sid: sessionId, nextTheme: theme },
  );
  const page = await context.newPage();
  await page.goto(baseUrl, { waitUntil: 'load' });
  await page.evaluate(() =>
    document.fonts ? document.fonts.ready.then(() => true) : true,
  );
  return { context, page };
}

async function waitForNodeCount(page, count, settleMs = SETTLE_MS) {
  await page.waitForFunction(
    (expected) => document.querySelectorAll('.react-flow__node').length === expected,
    count,
    { timeout: 20_000 },
  );
  await page.waitForTimeout(settleMs);
}

async function screenshot(page, filename) {
  const out = path.join(MEDIA_DIR, filename);
  await page.screenshot({ path: out, fullPage: true, animations: 'disabled' });
  const info = await stat(out);
  const size = await page.evaluate(() => ({
    width: document.documentElement.scrollWidth,
    height: document.documentElement.scrollHeight,
  }));
  console.log(
    `wrote docs/media/${filename}  ` +
      `${size.width}x${size.height} css @${DEVICE_SCALE_FACTOR}x ` +
      `= ${size.width * DEVICE_SCALE_FACTOR}x${size.height * DEVICE_SCALE_FACTOR}px ` +
      `(${(info.size / 1024).toFixed(0)} KiB)`,
  );
}

async function captureStills(browser, seed, baseUrl) {
  for (const architecture of ARCHITECTURES) {
    const sessionId = seed.sessions[architecture.key];
    if (!sessionId) fail(`seed.json is missing the ${architecture.key} session`);
    for (const theme of ['light', 'dark']) {
      const { context, page } = await newPage(browser, sessionId, theme, baseUrl, {
        viewport: VIEWPORT,
        deviceScaleFactor: DEVICE_SCALE_FACTOR,
      });
      try {
        await waitForNodeCount(page, architecture.nodes);
        const filename = `workbench-url-shortener-${architecture.key}-${theme}.png`;
        await screenshot(page, filename);
      } finally {
        await context.close();
      }
    }
  }

  const readOptimized = seed.sessions['read-optimized'];
  const readOptimizedNodes = ARCHITECTURES.find(
    (entry) => entry.key === 'read-optimized',
  ).nodes;

  // Selected node: the Redirect API in the read-optimized design.
  {
    const { context, page } = await newPage(
      browser,
      readOptimized,
      'light',
      baseUrl,
      { viewport: VIEWPORT, deviceScaleFactor: DEVICE_SCALE_FACTOR },
    );
    try {
      await waitForNodeCount(page, readOptimizedNodes);
      await page.locator('[data-testid="gw-node-redirect_api"]').click();
      await page.waitForSelector('aside[aria-label="Selection inspector"]');
      await page.waitForTimeout(SETTLE_MS);
      await screenshot(page, 'inspector-node.png');
    } finally {
      await context.close();
    }
  }

  // Selected edge: an async Kafka connection, shown in the dark theme.
  {
    const { context, page } = await newPage(
      browser,
      readOptimized,
      'dark',
      baseUrl,
      { viewport: VIEWPORT, deviceScaleFactor: DEVICE_SCALE_FACTOR },
    );
    try {
      await waitForNodeCount(page, readOptimizedNodes);
      await page.locator('[data-testid="gw-node-redirect_api"]').click();
      await page.waitForSelector('aside[aria-label="Selection inspector"]');
      await page
        .getByRole('button', {
          name: /^Open outgoing connection to Click Events Queue/,
        })
        .click();
      await page.waitForTimeout(SETTLE_MS);
      await screenshot(page, 'inspector-edge.png');
    } finally {
      await context.close();
    }
  }

  // Deep Dive panel with the active hypothetical probe and saved answer.
  {
    const { context, page } = await newPage(
      browser,
      readOptimized,
      'light',
      baseUrl,
      { viewport: VIEWPORT, deviceScaleFactor: DEVICE_SCALE_FACTOR },
    );
    try {
      await waitForNodeCount(page, readOptimizedNodes);
      await page.getByRole('button', { name: 'Deep Dives', exact: true }).click();
      await page.waitForSelector('aside[aria-label="Deep Dive interviewer"]');
      await page.waitForSelector('#deep-dive-response');
      await page.waitForTimeout(SETTLE_MS);
      await screenshot(page, 'deep-dive.png');
    } finally {
      await context.close();
    }
  }

  // Evidence-linked scorecard. The header button is disabled until the client
  // has loaded a scorecard, so use the command palette's explicit "view latest"
  // action, which fetches it from the API.
  {
    const { context, page } = await newPage(
      browser,
      seed.sessions.scorecard,
      'light',
      baseUrl,
      { viewport: VIEWPORT, deviceScaleFactor: DEVICE_SCALE_FACTOR },
    );
    try {
      await waitForNodeCount(page, readOptimizedNodes);
      await page
        .getByRole('button', { name: /Add role, component, or connection/ })
        .click();
      await page.getByText('View latest scorecard', { exact: true }).click();
      await page.waitForFunction(
        () => document.querySelectorAll('article[aria-label^="Criterion"]').length > 0,
        undefined,
        { timeout: 20_000 },
      );
      await page.waitForTimeout(SETTLE_MS);
      await screenshot(page, 'scorecard.png');

      // The README uses an 8:5 scorecard slot. A literal top crop of the full
      // 7444 px-tall image cuts the second criterion's evidence, so capture the
      // same real state at a small scroll offset: the sticky header stays put,
      // the PASS/PARTIAL counts remain visible, and two evidence blocks fit.
      await page.evaluate(() => window.scrollTo(0, 100));
      await page.waitForTimeout(250);
      const cropPath = path.join(MEDIA_DIR, 'scorecard-crop.png');
      await page.screenshot({
        path: cropPath,
        clip: { x: 0, y: 0, width: VIEWPORT.width, height: VIEWPORT.height },
        animations: 'disabled',
      });
      const cropInfo = await stat(cropPath);
      console.log(
        `wrote docs/media/scorecard-crop.png  ` +
          `${VIEWPORT.width}x${VIEWPORT.height} css @${DEVICE_SCALE_FACTOR}x ` +
          `= ${VIEWPORT.width * DEVICE_SCALE_FACTOR}x` +
          `${VIEWPORT.height * DEVICE_SCALE_FACTOR}px ` +
          `(${(cropInfo.size / 1024).toFixed(0)} KiB)`,
      );
    } finally {
      await context.close();
    }
  }
}

async function addCursor(page) {
  await page.evaluate(() => {
    if (document.getElementById('readme-cursor')) return;
    const cursor = document.createElement('div');
    cursor.id = 'readme-cursor';
    cursor.style.cssText =
      'position:fixed;left:0;top:0;width:18px;height:22px;z-index:2147483647;' +
      'pointer-events:none;transition:transform 40ms linear;';
    cursor.innerHTML =
      '<svg width="18" height="22" viewBox="0 0 18 22" fill="none">' +
      '<path d="M1 1l6.5 17 2.6-6.6L17 9 1 1Z" fill="white" stroke="#111827" ' +
      'stroke-width="1.4" stroke-linejoin="round"/></svg>';
    document.body.appendChild(cursor);
    window.addEventListener('mousemove', (event) => {
      cursor.style.transform = `translate(${event.clientX}px, ${event.clientY}px)`;
    });
  });
}

async function setNodeDetails(page, { label, technology, subtitle }) {
  if (label !== undefined) {
    await page.getByLabel('Label', { exact: true }).fill(label);
  }
  if (technology !== undefined) {
    await page.getByLabel(/^Technology/).fill(technology);
  }
  if (subtitle !== undefined) {
    await page.getByLabel(/^Subtitle \/ capacity/).fill(subtitle);
  }
  await page.waitForTimeout(100);
}

async function setEdgeDetails(page, label, pattern) {
  await page.getByLabel(/^Edge label/).fill(label);
  await page
    .getByRole('group', { name: 'Interaction pattern' })
    .getByRole('button', { name: new RegExp(`^${pattern}`) })
    .click();
  await page.waitForTimeout(100);
}

async function moveAndClick(page, locator, settleMs = 280) {
  const box = await locator.boundingBox();
  if (!box) throw new Error('element has no bounding box');
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, {
    steps: 6,
  });
  await page.waitForTimeout(80);
  await page.mouse.down();
  await page.waitForTimeout(50);
  await page.mouse.up();
  await page.waitForTimeout(settleMs);
}

// Connect two nodes by dragging from one React Flow handle to the other. This
// is deterministic and does not depend on a dropdown that can be clipped by the
// inspector's scroll container.
async function dragBetween(page, fromLocator, toLocator) {
  const from = await fromLocator.boundingBox();
  const to = await toLocator.boundingBox();
  if (!from || !to) {
    throw new Error('connection handle is not visible');
  }
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2, {
    steps: 6,
  });
  await page.waitForTimeout(80);
  await page.mouse.down();
  await page.waitForTimeout(60);
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, {
    steps: 12,
  });
  await page.waitForTimeout(100);
  await page.mouse.up();
  await page.waitForTimeout(300);
}

// Click React Flow's Fit View control so every added component stays on screen;
// adding nodes does not re-fit the viewport on its own.
async function fitCanvas(page) {
  const fitView = page.locator('.react-flow__controls-fitview');
  if ((await fitView.count()) === 0) {
    throw new Error('React Flow Fit View control is missing');
  }
  await moveAndClick(page, fitView, 300);
}

async function requireGifTools() {
  for (const tool of ['ffmpeg', 'ffprobe']) {
    try {
      await runCapture(tool, ['-version']);
    } catch (error) {
      fail(
        `\`${tool}\` is required to assemble and measure hero.gif. ` +
          'Install ffmpeg (which provides ffprobe) and retry. Underlying error: ' +
          (error && error.message),
      );
    }
  }
}

async function captureGif(browser, seed, baseUrl, workdir) {
  const videoDir = path.join(workdir, 'video');
  await rm(videoDir, { recursive: true, force: true });
  await mkdir(videoDir, { recursive: true });
  const context = await browser.newContext({
    viewport: GIF_VIEWPORT,
    deviceScaleFactor: 1,
    recordVideo: { dir: videoDir, size: GIF_VIEWPORT },
  });
  await context.addInitScript(
    ({ sid, nextTheme }) => {
      window.localStorage.setItem('groundwork-session-id', sid);
      window.localStorage.setItem('groundwork-theme', nextTheme);
    },
    { sid: seed.sessions.gif, nextTheme: 'light' },
  );
  const page = await context.newPage();
  // Wall-clock reference for the recorded video. Timestamps measured from here
  // are used to trim to the interaction instead of the tail of the recording.
  const recordingStartedAt = Date.now();
  let videoPath = null;
  let interactionStartMs = null;
  let interactionEndMs = null;
  let trimStartSeconds = 0;
  try {
    await page.goto(baseUrl, { waitUntil: 'load' });
    await page.evaluate(() =>
      document.fonts ? document.fonts.ready.then(() => true) : true,
    );
    await waitForNodeCount(page, 5);
    await addCursor(page);
    await fitCanvas(page);
    await page.mouse.move(800, 500, { steps: 4 });
    await page.waitForTimeout(200);

    const palette = page.locator('section[aria-label="Component palette"]');

    // The workbench is loaded from here on: hold on the real complex canvas so
    // the loop never starts on the "Loading the workbench..." placeholder.
    const loadedAtMs = Date.now();
    await page.waitForTimeout(GIF_LEAD_IN_SECONDS * 1000);

    // First interactive beat.
    interactionStartMs = Date.now();
    trimStartSeconds = Math.max(
      0,
      (loadedAtMs - recordingStartedAt) / 1000 + 0.15,
    );

    // Extend the cached synchronous core with an asynchronous analytics branch.
    // The inspector stays open throughout; the role palette is wide enough at
    // this capture size, so there is no close-add-close rhythm. Fit after each
    // add so the growing architecture stays in frame.
    await moveAndClick(
      page,
      palette.getByRole('button', { name: 'Database', exact: true }),
    );
    await waitForNodeCount(page, 6, 150);
    await setNodeDetails(page, {
      label: 'Click Aggregates',
      technology: 'ClickHouse',
      subtitle: 'Columnar · append-only',
    });
    await fitCanvas(page);

    await moveAndClick(
      page,
      palette.getByRole('button', { name: 'Event broker', exact: true }),
    );
    await waitForNodeCount(page, 7, 150);
    await setNodeDetails(page, {
      label: 'Click Events Queue',
      technology: 'Kafka',
      subtitle: '6 partitions · RF=3',
    });
    await fitCanvas(page);

    // The compact palette does not include Worker, so add it through the
    // role-first component picker with the analytics-specific metadata.
    await moveAndClick(
      page,
      palette.getByRole('button', { name: 'All roles / custom' }),
    );
    const picker = page.getByRole('dialog', {
      name: 'Role-first component picker',
    });
    await picker.waitFor();
    await moveAndClick(page, picker.getByText('Worker', { exact: true }));
    await picker.getByLabel('Display name').fill('Analytics Worker');
    await picker.getByLabel(/^Technology/).fill('Go consumers');
    await picker.getByLabel(/^Subtitle \/ capacity/).fill('Autoscaled · lag SLO 5m');
    await moveAndClick(page, picker.getByRole('button', { name: 'Add to canvas' }));
    await waitForNodeCount(page, 8, 150);
    await fitCanvas(page);

    // Connect the async analytics path. The inspector only changes content,
    // not width, so the canvas does not resize between steps.
    await dragBetween(
      page,
      page.locator('[aria-label="Redirect API output"]'),
      page.locator('[aria-label="Click Events Queue input"]'),
    );
    await setEdgeDetails(page, 'publish click event', 'Async');

    await dragBetween(
      page,
      page.locator('[aria-label="Click Events Queue output"]'),
      page.locator('[aria-label="Analytics Worker input"]'),
    );
    await setEdgeDetails(page, 'consume events', 'Async');

    await dragBetween(
      page,
      page.locator('[aria-label="Analytics Worker output"]'),
      page.locator('[aria-label="Click Aggregates input"]'),
    );
    await setEdgeDetails(page, 'upsert daily counts', 'Sync');

    // Reselect the Redirect API, fit the canvas with the inspector open, and
    // hold on the final eight-node state.
    await moveAndClick(page, page.locator('[data-testid="gw-node-redirect_api"]'));
    await fitCanvas(page);
    await page.waitForTimeout(GIF_FINAL_HOLD_MS);

    const gatePassed = await page
      .getByRole('status', { name: 'Architecture gate: satisfied' })
      .count();
    const edgeCount = await page.locator('.react-flow__edge').count();
    const nodeCount = await page.locator('.react-flow__node').count();
    const canvasBox = await page.locator('.react-flow').boundingBox();
    const nodeBoxes = [];
    for (const node of await page.locator('.react-flow__node').all()) {
      nodeBoxes.push(await node.boundingBox());
    }
    const allNodesVisible =
      canvasBox !== null &&
      nodeBoxes.every(
        (box) =>
          box !== null &&
          box.x >= canvasBox.x - 1 &&
          box.y >= canvasBox.y - 1 &&
          box.x + box.width <= canvasBox.x + canvasBox.width + 1 &&
          box.y + box.height <= canvasBox.y + canvasBox.height + 1,
      );
    const inspectorText = await page
      .locator('aside[aria-label="Selection inspector"]')
      .innerText();
    const apiSeesCache = inspectorText.includes('Hot Code Cache');
    const apiSeesStore = inspectorText.includes('Link Store');
    const apiSeesQueue = inspectorText.includes('Click Events Queue');
    if (
      gatePassed !== 1 ||
      edgeCount !== 7 ||
      nodeCount !== 8 ||
      !allNodesVisible ||
      !apiSeesCache ||
      !apiSeesStore ||
      !apiSeesQueue
    ) {
      fail(
        `GIF interaction did not reach the expected state ` +
          `(gate=${gatePassed}, edges=${edgeCount}, nodes=${nodeCount}, ` +
          `all_nodes_visible=${allNodesVisible}, ` +
          `api->cache=${apiSeesCache}, api->store=${apiSeesStore}, ` +
          `api->queue=${apiSeesQueue})`,
      );
    }

    // Hold the satisfied state until the clip can satisfy its minimum length,
    // then keep recording a short tail so the trim never runs past the last
    // frame if the video's real origin is later than the measured one.
    const minimumEndSeconds = trimStartSeconds + GIF_MIN_SECONDS;
    const elapsedSeconds = (Date.now() - recordingStartedAt) / 1000;
    if (elapsedSeconds < minimumEndSeconds) {
      await page.waitForTimeout((minimumEndSeconds - elapsedSeconds) * 1000);
    }
    interactionEndMs = Date.now();
    await page.waitForTimeout(GIF_TAIL_SECONDS * 1000);
  } finally {
    await context.close();
    const video = page.video();
    if (video) videoPath = await video.path();
  }
  if (!videoPath) fail('Playwright did not produce a video for the GIF');
  if (interactionStartMs === null || interactionEndMs === null) {
    fail('could not measure the GIF interaction window');
  }

  const out = path.join(MEDIA_DIR, 'hero.gif');
  const ffmpeg = process.env.FFMPEG ?? 'ffmpeg';
  const videoDuration = await probeDuration(videoPath);
  const interactionStartSeconds =
    (interactionStartMs - recordingStartedAt) / 1000;
  const interactionEndSeconds = (interactionEndMs - recordingStartedAt) / 1000;
  const interactionSpanSeconds = interactionEndSeconds - interactionStartSeconds;
  const clipDuration = interactionEndSeconds - trimStartSeconds;

  console.log(
    `GIF interaction: first beat at ${interactionStartSeconds.toFixed(2)}s, ` +
      `last beat at ${interactionEndSeconds.toFixed(2)}s, ` +
      `span ${interactionSpanSeconds.toFixed(2)}s ` +
      `(video ${videoDuration.toFixed(2)}s)`,
  );
  console.log(
    `GIF trim: start ${trimStartSeconds.toFixed(2)}s, ` +
      `end ${(trimStartSeconds + clipDuration).toFixed(2)}s, ` +
      `duration ${clipDuration.toFixed(2)}s`,
  );

  if (clipDuration > GIF_MAX_SECONDS) {
    fail(
      `the add/connect interaction spans ${clipDuration.toFixed(2)}s ` +
        `including the ${GIF_LEAD_IN_SECONDS}s lead-in, over the ` +
        `${GIF_MAX_SECONDS}s cap; shorten the beats`,
    );
  }
  if (clipDuration < GIF_MIN_SECONDS) {
    fail(
      `the trimmed interaction is ${clipDuration.toFixed(2)}s, under the ` +
        `${GIF_MIN_SECONDS}s minimum`,
    );
  }
  if (videoDuration + 0.05 < trimStartSeconds + clipDuration) {
    fail(
      `the recorded video is ${videoDuration.toFixed(2)}s but the interaction ` +
        `window needs ${(trimStartSeconds + clipDuration).toFixed(2)}s; ` +
        'the video started too late to capture every beat',
    );
  }

  const args = [
    '-y',
    '-loglevel',
    'error',
    '-ss',
    trimStartSeconds.toFixed(2),
    '-i',
    videoPath,
    '-t',
    clipDuration.toFixed(2),
    '-vf',
    `fps=10,scale=${GIF_OUTPUT_WIDTH}:-1:flags=lanczos,split[s0][s1];` +
      '[s0]palettegen=max_colors=128:stats_mode=diff[p];' +
      '[s1][p]paletteuse=dither=bayer:bayer_scale=3',
    '-loop',
    '0',
    out,
  ];
  await run(ffmpeg, args);
  const size = await stat(out);
  const finalDuration = await probeDuration(out);
  if (finalDuration + 0.05 < interactionSpanSeconds) {
    fail(
      `rendered hero.gif is ${finalDuration.toFixed(2)}s, shorter than the ` +
        `${interactionSpanSeconds.toFixed(2)}s interaction span; the adds and ` +
        'connects do not all fit in the loop',
    );
  }
  if (finalDuration < GIF_MIN_SECONDS || finalDuration > GIF_MAX_SECONDS) {
    fail(`hero.gif duration ${finalDuration.toFixed(2)}s is outside 8-12s`);
  }
  if (size.size > 8 * 1024 * 1024) {
    fail(`hero.gif is ${(size.size / 1024 / 1024).toFixed(1)} MB, over the 8 MB cap`);
  }
  console.log(
    `wrote docs/media/hero.gif  ${finalDuration.toFixed(1)}s  ` +
      `(${(size.size / 1024 / 1024).toFixed(1)} MB)`,
  );
}

async function probeDuration(file) {
  const output = await runCapture('ffprobe', [
    '-v',
    'error',
    '-show_entries',
    'format=duration',
    '-of',
    'default=nw=1:nk=1',
    file,
  ]);
  const value = Number.parseFloat(output.trim());
  if (!Number.isFinite(value)) fail(`could not read duration of ${file}`);
  return value;
}

function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: REPO_ROOT, stdio: 'inherit' });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} exited with ${code}`));
    });
  });
}

function runCapture(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: REPO_ROOT, stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => {
      stdout += chunk;
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk;
    });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve(stdout);
      else reject(new Error(`${command} exited with ${code}: ${stderr}`));
    });
  });
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  await requireGifTools();
  const seed = await readSeed(options.workdir);
  const backendPort = Number(process.env.README_MEDIA_BACKEND_PORT ?? 8000);
  const vitePort = Number(process.env.README_MEDIA_VITE_PORT ?? 5173);
  const baseUrl =
    options.baseUrl ?? `http://127.0.0.1:${vitePort}`;
  await mkdir(MEDIA_DIR, { recursive: true });

  const children = [];
  try {
    if (!options.skipServers) {
      const dataDir = path.join(options.workdir, 'data');
      const secretsDir = path.join(options.workdir, 'secrets');
      console.log('starting backend...');
      children.push(
        startServer(
          'uv',
          [
            'run',
            'uvicorn',
            'groundwork.main:app',
            '--host',
            '127.0.0.1',
            '--port',
            String(backendPort),
          ],
          {
            GROUNDWORK_DATA_DIR: dataDir,
            GROUNDWORK_SECRETS_DIR: secretsDir,
            PYTHONPATH: path.join(REPO_ROOT, 'backend', 'src'),
          },
        ),
      );
      await waitForUrl(
        `http://127.0.0.1:${backendPort}/api/health`,
        30_000,
        'backend',
      );

      console.log('starting Vite...');
      children.push(
        startServer(
          'pnpm',
          [
            '--dir',
            'frontend',
            'exec',
            'vite',
            '--host',
            '127.0.0.1',
            '--port',
            String(vitePort),
            '--strictPort',
          ],
          {
            GROUNDWORK_DEV_BACKEND: `http://127.0.0.1:${backendPort}`,
          },
        ),
      );
      await waitForUrl(baseUrl, 30_000, 'Vite');
    }

    const { chromium } = loadPlaywright();
    const browser = await chromium.launch();
    try {
      if (!options.gifOnly) {
        await captureStills(browser, seed, baseUrl);
      }
      await captureGif(browser, seed, baseUrl, options.workdir);
    } finally {
      await browser.close();
    }
  } finally {
    for (const child of children) stopServer(child);
  }

  console.log('\nREADME media regenerated in docs/media/.');
}

await main();
