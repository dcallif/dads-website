import { chromium } from "playwright";

const base = process.env.BASE_URL || "http://127.0.0.1:8020";
const email = process.env.A11Y_EMAIL || "test@yourpersonalinformation.test";
const password = process.env.A11Y_PASSWORD || "PreviewOnly-2026!";

const viewports = [
  { name: "phone-320", width: 320, height: 568 },
  { name: "phone-375", width: 375, height: 812 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "laptop-1024", width: 1024, height: 768 },
  { name: "desktop-1440", width: 1440, height: 900 },
  { name: "wide-1920", width: 1920, height: 1080 },
];

const publicPaths = [
  "/",
  "/about/",
  "/contact/",
  "/privacy/",
  "/terms/",
  "/login/",
  "/register/",
  "/password-reset/",
  "/release/request/",
];

const authenticatedPaths = [
  "/vault/",
  "/vault/banks/",
  "/vault/people/",
  "/vault/security/",
  "/vault/security/password/",
  "/vault/account/",
  "/vault/release/",
  "/vault/activity/",
];

const browser = await chromium.launch();
const context = await browser.newContext();
const page = await context.newPage();
const problems = [];

async function check(path, viewport) {
  await page.setViewportSize({ width: viewport.width, height: viewport.height });
  await page.goto(`${base}${path}`, { waitUntil: "networkidle" });

  const result = await page.evaluate(() => {
    const root = document.documentElement;
    const bodySize = parseFloat(getComputedStyle(document.body).fontSize);
    const small = [];

    for (const element of document.querySelectorAll("body *")) {
      if (element.children.length > 0) continue;
      const text = (element.textContent || "").trim();
      if (!text) continue;
      if (element.offsetParent === null) continue;
      if (element.closest("svg")) continue;

      const size = parseFloat(getComputedStyle(element).fontSize);
      if (size < 12) {
        small.push({
          tag: element.tagName.toLowerCase(),
          className: element.className || "",
          text: text.slice(0, 60),
          size,
        });
      }
    }

    return {
      bodySize,
      overflow: root.scrollWidth - window.innerWidth,
      small,
    };
  });

  if (result.overflow > 1) {
    problems.push({ path, viewport: viewport.name, type: "horizontal-overflow", amount: result.overflow });
  }
  if (result.bodySize < 18) {
    problems.push({ path, viewport: viewport.name, type: "body-font-too-small", size: result.bodySize });
  }
  for (const item of result.small) {
    problems.push({ path, viewport: viewport.name, type: "text-below-12px", ...item });
  }
}

for (const viewport of viewports) {
  for (const path of publicPaths) {
    await check(path, viewport);
  }
}

await page.setViewportSize({ width: 1440, height: 900 });
await page.goto(`${base}/login/`);
await page.fill("#id_username", email);
await page.fill("#id_password", password);
await page.click('button[type="submit"]');
await page.waitForURL("**/vault/**");

for (const viewport of viewports) {
  for (const path of authenticatedPaths) {
    await check(path, viewport);
  }
}

await browser.close();

if (problems.length > 0) {
  console.log(JSON.stringify(problems, null, 2));
  console.log(`\n${problems.length} responsive/readability problem(s).`);
  process.exit(1);
}

console.log(`Responsive checks passed across ${viewports.length} viewports.`);
