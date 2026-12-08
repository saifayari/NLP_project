import { expect, test } from "@playwright/test";

const pages = ["/", "/product/A000000001", "/how-it-works"];

for (const path of pages) {
  test(`${path} has basic accessibility structure`, async ({ page }) => {
    await page.goto(path);

    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.locator("html")).toHaveAttribute("lang", "en");

    const imageProblems = await page.locator("img").evaluateAll((images) =>
      images
        .filter((image) => !(image.getAttribute("alt") ?? "").trim())
        .map((image) => image.getAttribute("src")),
    );
    expect(imageProblems).toEqual([]);

    const unnamedControls = await page
      .locator("input, select, textarea, button")
      .evaluateAll((controls) =>
        controls
          .filter((control) => {
            const element = control as HTMLElement;
            return !(
              element.getAttribute("aria-label") ||
              element.getAttribute("aria-labelledby") ||
              element.closest("label") ||
              element.textContent?.trim() ||
              element.getAttribute("title")
            );
          })
          .map((control) => control.outerHTML.slice(0, 120)),
      );
    expect(unnamedControls).toEqual([]);

    const namelessLinks = await page.locator("a").evaluateAll((links) =>
      links
        .filter(
          (link) =>
            !(link.textContent ?? "").trim() &&
            !link.getAttribute("aria-label") &&
            !link.getAttribute("aria-labelledby"),
        )
        .map((link) => link.outerHTML.slice(0, 120)),
    );
    expect(namelessLinks).toEqual([]);

    await page.keyboard.press("Tab");
    const focus = await page.evaluate(() => {
      const element = document.activeElement as HTMLElement | null;
      const style = element ? getComputedStyle(element) : null;
      return {
        tag: element?.tagName ?? "NONE",
        outlineStyle: style?.outlineStyle ?? "none",
        outlineWidth: style?.outlineWidth ?? "0px",
      };
    });
    expect(focus.tag).not.toBe("BODY");
    expect(focus.outlineStyle).not.toBe("none");
    expect(focus.outlineWidth).not.toBe("0px");
  });
}
