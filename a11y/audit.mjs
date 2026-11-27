import { chromium } from "playwright";
import AxeBuilder from "@axe-core/playwright";

const base = process.env.BASE_URL || "http://127.0.0.1:8020";
const email = process.env.A11Y_EMAIL || "test@yourpersonalinformation.test";
const password = process.env.A11Y_PASSWORD || "PreviewOnly-2026!";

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

async function scan(page, path, results) {
  await page.goto(`${base}${path}`, { waitUntil: "networkidle" });

  const report = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();

  for (const violation of report.violations) {
    results.push({
      path,
      id: violation.id,
      impact: violation.impact,
      help: violation.help,
      nodes: violation.nodes.map((node) => node.target.join(" ")),
    });
  }
}

const browser = await chromium.launch();
const context = await browser.newContext();
const page = await context.newPage();
const results = [];

for (const path of publicPaths) {
  await scan(page, path, results);
}

await page.goto(`${base}/login/`);
await page.fill("#id_username", email);
await page.fill("#id_password", password);
await Promise.all([
  page.waitForURL("**/vault/**"),
  page.click('button[type="submit"]'),
]);

for (const path of authenticatedPaths) {
  await scan(page, path, results);
}

await browser.close();

if (results.length === 0) {
  console.log("No axe violations found.");
  process.exit(0);
}

console.log(JSON.stringify(results, null, 2));
const severe = results.filter((result) => ["critical", "serious"].includes(result.impact));
console.log(`\n${results.length} violation(s), ${severe.length} serious/critical.`);
process.exit(severe.length > 0 ? 1 : 0);
