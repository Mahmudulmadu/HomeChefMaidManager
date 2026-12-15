// Headless browser check of HomeChef AI (the three demo flows through the real UI).
//
// Needs the Playwright library only (no browser download): it drives the Microsoft Edge
// that ships with Windows. Install once in any scratch folder outside the repository:
//   npm i playwright            (set PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 to skip browsers)
// Run from that folder with the app running on BASE (default http://localhost:8000):
//   node <repo>/scripts/e2e/ui-check.mjs [base_url] [screenshot_dir]
// Exits non-zero on console errors, failed API requests or a broken flow.

import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { join } from "node:path";

const require = createRequire(join(process.cwd(), "noop.js"));
const { chromium } = require("playwright");

const BASE = process.argv[2] || "http://localhost:8000";
const SHOTS = process.argv[3] || join(process.cwd(), "shots");
mkdirSync(SHOTS, { recursive: true });

const problems = [];
const browser = await chromium.launch({ channel: process.env.PW_CHANNEL || "msedge" });

async function newPage(viewport) {
  const page = await browser.newPage({ viewport });
  page.on("console", (m) => { if (m.type() === "error") problems.push(`console: ${m.text()} @ ${page.url()}`); });
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message} @ ${page.url()}`));
  page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 400) problems.push(`HTTP ${r.status()} ${r.request().method()} ${r.url()}`); });
  return page;
}

function step(name) { console.log(`..    ${name}`); }

const phone = { width: 390, height: 844 };
const desk = { width: 1280, height: 800 };
const page = await newPage(phone);

// Home
step("home");
await page.goto(`${BASE}/`, { waitUntil: "networkidle" });
await page.waitForTimeout(800);
await page.screenshot({ path: join(SHOTS, "1-home-phone.png"), fullPage: true });

// Flow (a): chat → meal-plan card → approve → grocery list
step("chat: plan dinners");
await page.goto(`${BASE}/chat/`, { waitUntil: "networkidle" });
await page.getByRole("button", { name: /Plan dinners for the next 3 days/ }).first().click();
const approve = page.getByRole("button", { name: /^Approve$/ }).first();
await approve.waitFor({ timeout: 60000 });
await page.screenshot({ path: join(SHOTS, "2-chat-card-phone.png"), fullPage: true });
await approve.click();
await page.getByText(/approved/i).first().waitFor({ timeout: 20000 });
await page.screenshot({ path: join(SHOTS, "3-chat-approved-phone.png"), fullPage: true });

step("kitchen: grocery list");
await page.goto(`${BASE}/kitchen/`, { waitUntil: "networkidle" });
await page.screenshot({ path: join(SHOTS, "4-kitchen-inventory-phone.png"), fullPage: true });
await page.getByRole("tab", { name: /Grocery list/ }).or(page.getByRole("button", { name: /Grocery list/ })).first().click();
await page.waitForTimeout(800);
if (await page.getByText(/No active grocery list/).count()) problems.push("grocery list empty after approving a plan");
await page.screenshot({ path: join(SHOTS, "5-kitchen-grocery-phone.png"), fullPage: true });

// Flow (c): staff → pay → send for approval
step("staff: pay");
const dpage = await newPage(desk);
await dpage.goto(`${BASE}/staff/`, { waitUntil: "networkidle" });
await dpage.waitForTimeout(800);
await dpage.screenshot({ path: join(SHOTS, "6-staff-desktop.png"), fullPage: true });
await dpage.getByRole("button", { name: /Send for approval/ }).first().click();
await dpage.getByRole("button", { name: /^Approve$/ }).first().waitFor({ timeout: 20000 });
await dpage.screenshot({ path: join(SHOTS, "7-staff-pay-card-desktop.png"), fullPage: true });

// Flow (b): Sathi
step("sathi");
const hh = await (await fetch(`${BASE}/api/household`)).json();
const sathiPath = hh.staff[0].sathi_path;
await page.goto(`${BASE}${sathiPath.startsWith("/") ? "" : "/"}${sathiPath}`, { waitUntil: "networkidle" });
await page.waitForTimeout(800);
await page.screenshot({ path: join(SHOTS, "8-sathi-phone.png"), fullPage: true });
const box = page.getByRole("textbox").last();
await box.fill("What should I cook for dinner today?");
await box.press("Enter");
await page.waitForTimeout(3000);
await page.screenshot({ path: join(SHOTS, "9-sathi-answer-phone.png"), fullPage: true });

// Settings + desktop home
step("settings + desktop home");
await dpage.goto(`${BASE}/settings/`, { waitUntil: "networkidle" });
await dpage.screenshot({ path: join(SHOTS, "10-settings-desktop.png"), fullPage: true });
await dpage.goto(`${BASE}/`, { waitUntil: "networkidle" });
await dpage.waitForTimeout(800);
await dpage.screenshot({ path: join(SHOTS, "11-home-desktop.png"), fullPage: true });

await browser.close();
if (problems.length) {
  console.log("PROBLEMS:\n" + problems.join("\n"));
  process.exit(1);
}
console.log(`UI CHECK PASSED. Screenshots in ${SHOTS}`);
