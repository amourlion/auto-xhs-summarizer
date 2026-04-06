import fs from "node:fs/promises";
import fsSync from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

function getArg(name, fallback = "") {
  const flag = `--${name}`;
  const idx = process.argv.indexOf(flag);
  if (idx === -1) return fallback;
  return process.argv[idx + 1] ?? fallback;
}

function slugify(input) {
  return String(input)
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60) || "topic";
}

const topic = getArg("topic", "宠物烘焙");
const headful = process.argv.includes("--headful");
const maxCards = Number(getArg("max-cards", "8"));
const timestamp = new Date().toISOString().replace(/[:.]/g, "-");
const topicSlug = slugify(topic);
const runDir = path.resolve("artifacts", `${topicSlug}-${timestamp}`);

await fs.mkdir(runDir, { recursive: true });

const preferredChromePath =
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const browser = await chromium.launch({
  executablePath: fsSync.existsSync(preferredChromePath)
    ? preferredChromePath
    : undefined,
  headless: !headful,
  args: ["--disable-blink-features=AutomationControlled"],
  slowMo: headful ? 250 : 0
});

const context = await browser.newContext({
  locale: "zh-CN",
  timezoneId: "Asia/Shanghai",
  viewport: { width: 1440, height: 1200 }
});

const page = await context.newPage();
const steps = [];
const consoleMessages = [];
const pageErrors = [];
const failedRequests = [];

page.on("console", (message) => {
  consoleMessages.push({
    type: message.type(),
    text: message.text()
  });
});

page.on("pageerror", (error) => {
  pageErrors.push(String(error));
});

page.on("requestfailed", (request) => {
  failedRequests.push({
    url: request.url(),
    method: request.method(),
    failure: request.failure()?.errorText ?? "unknown"
  });
});

await context.addInitScript(() => {
  Object.defineProperty(navigator, "webdriver", {
    get: () => undefined
  });
  window.chrome = window.chrome || { runtime: {} };
});

async function recordStep(name, fn) {
  const startedAt = new Date().toISOString();
  try {
    const value = await fn();
    steps.push({ name, ok: true, startedAt, finishedAt: new Date().toISOString(), value });
    return value;
  } catch (error) {
    steps.push({
      name,
      ok: false,
      startedAt,
      finishedAt: new Date().toISOString(),
      error: String(error)
    });
    throw error;
  }
}

async function collectCandidateCards() {
  const selectors = [
    "section.note-item",
    ".note-item",
    "[data-v-fe280e72] section",
    "section"
  ];

  for (const selector of selectors) {
    const cards = page.locator(selector);
    const count = await cards.count();
    if (!count) continue;

    const rows = [];
    const limit = Math.min(count, maxCards);
    for (let i = 0; i < limit; i += 1) {
      const card = cards.nth(i);
      const text = (await card.innerText().catch(() => "")).trim();
      const href = await card.locator("a").first().getAttribute("href").catch(() => null);
      if (!text && !href) continue;
      rows.push({
        index: i,
        selector,
        href,
        text: text.slice(0, 1200)
      });
    }
    if (rows.length) return rows;
  }

  return [];
}

try {
  await recordStep("open-home", async () => {
    const response = await page.goto("https://www.xiaohongshu.com/explore", {
      waitUntil: "domcontentloaded",
      timeout: 30000
    });
    return { status: response?.status() ?? null, url: page.url() };
  });

  await page.waitForTimeout(3000);

  const searchUrl = `https://www.xiaohongshu.com/search_result?keyword=${encodeURIComponent(topic)}&source=web_search_result_notes`;
  await recordStep("open-search", async () => {
    const response = await page.goto(searchUrl, {
      waitUntil: "networkidle",
      timeout: 30000
    });
    return { status: response?.status() ?? null, url: page.url() };
  });

  await page.waitForTimeout(8000);

  const pageSignals = await recordStep("inspect-page", async () => {
    return await page.evaluate(() => ({
      url: location.href,
      title: document.title,
      bodyTextLength: document.body?.innerText?.trim().length ?? 0,
      bodyHtmlLength: document.body?.innerHTML?.length ?? 0,
      readyState: document.readyState
    }));
  });

  const cards = await recordStep("collect-cards", async () => {
    return await collectCandidateCards();
  });

  await fs.writeFile(
    path.join(runDir, "probe-result.json"),
    JSON.stringify(
      {
        topic,
        searchUrl,
        finalUrl: page.url(),
        title: await page.title(),
        pageSignals,
        cards,
        steps,
        consoleMessages,
        pageErrors,
        failedRequests
      },
      null,
      2
    ),
    "utf-8"
  );

  await fs.writeFile(
    path.join(runDir, "page.html"),
    await page.content(),
    "utf-8"
  );

  await page.screenshot({
    path: path.join(runDir, "page.png"),
    fullPage: true
  });

  console.log(
    JSON.stringify(
      {
        ok: true,
        topic,
        runDir,
        finalUrl: page.url(),
        cardCount: cards.length
      },
      null,
      2
    )
  );
} catch (error) {
  await fs.writeFile(
    path.join(runDir, "probe-error.json"),
    JSON.stringify({ topic, steps, error: String(error), finalUrl: page.url() }, null, 2),
    "utf-8"
  );
  await page.screenshot({
    path: path.join(runDir, "error.png"),
    fullPage: true
  }).catch(() => {});
  console.error(
    JSON.stringify(
      {
        ok: false,
        topic,
        runDir,
        finalUrl: page.url(),
        error: String(error)
      },
      null,
      2
    )
  );
  process.exitCode = 1;
} finally {
  await context.close();
  await browser.close();
}
