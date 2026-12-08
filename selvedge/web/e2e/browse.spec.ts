import { expect, test } from "@playwright/test";

test("catalog, product page, and explainable recommendation cards work", async ({
  page,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { level: 1, name: /Cloth with a memory/i }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Selvedge Denim Jacket/i })).toBeVisible();

  await page.goto("/product/A000000001");
  await expect(
    page.getByRole("heading", { level: 1, name: "Selvedge Denim Jacket" }),
  ).toBeVisible();

  const recommendations = page.getByRole("region", { name: "Four nearest pieces" });
  const cards = recommendations.locator("article");
  await expect(cards).toHaveCount(4);
  await expect(cards.first().getByRole("heading")).toHaveText("Indigo Straight Jeans");
  await expect(
    cards.first().getByRole("progressbar", { name: "Similar traits score" }),
  ).toHaveAttribute("aria-valuenow", "80");
  await expect(cards.first()).toContainText("Shared terms: denim, indigo.");
  await expect(cards.first()).toContainText("12 shoppers reviewed both");
});

test("slider weights change the ranking immediately after the debounce", async ({
  page,
}) => {
  await page.goto("/product/A000000001");
  const recommendations = page.getByRole("region", { name: "Four nearest pieces" });

  async function setWeight(label: string, value: number) {
    const input = page.getByLabel(label);
    await input.evaluate((element, nextValue) => {
      const range = element as HTMLInputElement;
      const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype,
        "value",
      )?.set;
      setter?.call(range, String(nextValue));
      range.dispatchEvent(new Event("input", { bubbles: true }));
      range.dispatchEvent(new Event("change", { bubbles: true }));
    }, value);
  }

  await setWeight("Similar traits weight", 0);
  await setWeight("Bought together weight", 0);
  const responsePromise = page.waitForResponse(
    (response) =>
      response.url().includes("/recommendations") &&
      response.url().includes("w_price=10"),
  );
  await setWeight("Price closeness weight", 10);
  await responsePromise;

  const cards = recommendations.locator("article");
  await expect(cards.first().getByRole("heading")).toHaveText("Leather Belt");
  await expect(
    cards.first().getByRole("progressbar", { name: "Price closeness score" }),
  ).toHaveAttribute("aria-valuenow", "100");
});

test("how it works explains all three signals", async ({ page }) => {
  await page.goto("/how-it-works");
  await expect(
    page.getByRole("heading", { level: 1, name: "The explanation is the calculation." }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Similar traits" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Bought together" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Price closeness" })).toBeVisible();
});
