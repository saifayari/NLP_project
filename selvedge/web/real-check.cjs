const { chromium } = require("@playwright/test");

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  page.on("pageerror", (error) => console.log("PAGEERROR", error.message));
  page.on("request", (request) => {
    if (request.url().includes("/recommendations")) console.log("REQ", request.url());
  });
  await page.goto("http://localhost:3000/product/B08JJJV897");
  await page.waitForTimeout(2000);

  const theme = page.getByRole("button", { name: /Switch to/ });
  console.log("theme before", await theme.innerText());
  await theme.click();
  console.log("theme after", await theme.innerText());
  console.log("html class", await page.evaluate(() => document.documentElement.className));

  const region = page.getByRole("region", { name: "Four nearest pieces" });
  const first = region.locator("article").first();
  console.log("initial:", await first.getByRole("heading").innerText());

  async function press(label, key) {
    const input = page.getByLabel(label);
    await input.focus();
    await page.keyboard.press(key);
    await page.waitForTimeout(700);
  }

  await press("Similar traits weight", "Home");
  await press("Bought together weight", "Home");
  await press("Price closeness weight", "End");
  await page.waitForTimeout(1000);
  console.log("price-only:", await first.getByRole("heading").innerText());
  console.log(
    "bars:",
    await first.getByRole("progressbar").evaluateAll((nodes) =>
      nodes.map((n) => [n.getAttribute("aria-label"), n.getAttribute("aria-valuenow")]),
    ),
  );
  await browser.close();
})();
