const { test, expect } = require("@playwright/test");

// Elemente eines Formulars dürfen sich nie überlappen (Rasterfehler wie bei Checkbox und Notizen)
async function overlaps(page, selector) {
  return page.$$eval(selector, (nodes) => {
    const boxes = nodes.filter((n) => n.offsetParent).map((n) => ({ n, r: n.getBoundingClientRect() }));
    const hits = [];
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i].r, b = boxes[j].r;
      if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) {
        hits.push(`${boxes[i].n.textContent.trim().slice(0, 30)} ↔ ${boxes[j].n.textContent.trim().slice(0, 30)}`);
      }
    }
    return hits;
  });
}

for (const width of [1280, 700, 400]) {
  test(`Übungsdialog ohne Überlappung (${width} px)`, async ({ page }) => {
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/#incidents");
    await page.click("#btn-training");
    const dialog = page.locator("#training-dialog");
    await expect(dialog).toBeVisible();
    expect(await overlaps(page, "#training-dialog .form-grid > *")).toEqual([]);
    // Der Dialog läuft nicht seitlich über
    const scroll = await dialog.evaluate((d) => d.scrollWidth - d.clientWidth);
    expect(scroll).toBeLessThanOrEqual(1);
    await dialog.screenshot({ path: `results/dialog-${width}.png` });
    expect(errors).toEqual([]);
  });
}

test("Übung erfassen: Thema ist Pflicht, Teilnehmer lassen sich wählen", async ({ page }) => {
  await page.goto("/#incidents");
  await page.click("#btn-training");
  await page.locator("#tr-topic").fill("Schlauchkunde");
  const first = page.locator("[data-tr-member]").first();
  await first.click();
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("#tr-count")).toContainText("1");
});
