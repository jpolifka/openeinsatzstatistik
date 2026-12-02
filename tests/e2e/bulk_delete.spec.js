const { test, expect } = require("@playwright/test");

// Mehrere Einsätze auswählen und löschen; „Alle Einsätze löschen“ verlangt den Namen. Die Demo (Superadmin ohne
// Anmeldung) hat keine Einsätze: Liste und Löschen kommen deshalb aus Attrappen, gezeichnet wird mit der echten Oberfläche.
const incident = (n) => ({
  id: `demo:${n}`, number: n, year: 2026, revision: 0, started_at: `2026-03-0${n}T10:00:00`, ended_at: null,
  keyword: "B", subcode: "01", description: `Kleinbrand ${n}`, place: "Musterstadt", unit_leader: null,
  vehicles: [], people: [], people_count: 0, crew_total: 0, arrival_min: null, on_time: null, warnings: [],
  current_warnings: [], tenant: "demo", can_edit: true, can_delete: true, can_bulk_delete: true,
});

async function mockIncidents(page) {
  let incidents = [1, 2, 3].map(incident);
  const posted = [];
  await page.route(/\/api\/incidents\?year=/, (route) =>
    route.fulfill({ json: { year: 2026, incidents } }));
  await page.route(/\/api\/incidents\/delete$/, async (route) => {
    const body = route.request().postDataJSON();
    posted.push(body);
    const ids = new Set(body.incidents.map((i) => i.id));
    incidents = incidents.filter((i) => !ids.has(i.id));
    await route.fulfill({ json: { deleted: ids.size } });
  });
  return posted;
}

for (const width of [1280, 400]) {
  test(`Auswahl und Rückfrage „Alle Einsätze löschen“ (${width} px)`, async ({ page }) => {
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await mockIncidents(page);
    await page.setViewportSize({ width, height: 1000 });
    await page.goto("/#incidents");
    await page.click("#btn-select");
    await expect(page.locator("#bulk-actions")).toBeVisible();
    await page.locator("[data-select]").nth(0).check();
    await page.locator("[data-select]").nth(1).check();
    await expect(page.locator("#bulk-actions")).toContainText("2 Einsätze ausgewählt");
    await expect(page.locator("#incident-table tr.detail")).toHaveCount(0);   // Kästchen klappt nichts auf
    await page.screenshot({ path: `results/bulk-select-${width}.png` });

    await page.click('[data-bulk="delete-all"]');
    const dialog = page.locator("dialog[open]");
    const confirm = dialog.locator('[data-answer="yes"]');
    await expect(confirm).toBeDisabled();
    await dialog.locator("#delete-all-name").fill("falsch");
    await expect(confirm).toBeDisabled();
    await dialog.screenshot({ path: `results/bulk-delete-all-${width}.png` });
    await dialog.locator('[data-answer="no"]').click();
    expect(errors).toEqual([]);
  });
}

test("Ausgewählte Einsätze löschen", async ({ page }) => {
  const posted = await mockIncidents(page);
  await page.goto("/#incidents");
  await page.click("#btn-select");
  await page.locator("[data-select]").nth(0).check();
  await page.locator("[data-select]").nth(1).check();
  await page.click('[data-bulk="delete-selected"]');
  await page.locator('dialog[open] [data-answer="yes"]').click();
  await expect(page.locator("#incident-table tr.row")).toHaveCount(1);
  await expect(page.locator("#bulk-actions")).toBeHidden();
  expect(posted).toHaveLength(1);
  expect(posted[0].incidents.map((i) => i.revision)).toEqual([0, 0]);
});

test("Alle Einsätze löschen nach Eingabe des Namens", async ({ page }) => {
  let body = null;
  await page.route(/\/api\/incidents\/delete-all$/, async (route) => {
    body = route.request().postDataJSON();
    await route.fulfill({ json: { deleted: 0, tenants: {} } });
  });
  await page.goto("/#incidents");
  await page.click("#btn-select");                      // auch bei leerer Liste sichtbar (Recht)
  await page.click('[data-bulk="delete-all"]');
  const dialog = page.locator("dialog[open]");
  const name = (await dialog.locator("label.field span").innerText()).match(/„(.+)“/)[1];
  await dialog.locator('[name="delete-all-year"][value=""]').check();
  await dialog.locator("#delete-all-name").fill(name);
  await dialog.locator('[data-answer="yes"]').click();
  await expect.poll(() => body).toEqual({ year: null, confirm: name });
});
