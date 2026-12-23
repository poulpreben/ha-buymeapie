// @ts-check
// Runs the card against a stub hass (no Home Assistant needed) so save timing can be controlled.
const { test, expect } = require("@playwright/test");
const path = require("path");

const CARD = path.join(__dirname, "../../custom_components/buymeapie/buymeapie-card.js");

test.beforeEach(async ({ page }) => {
  await page.setContent("<body></body>");
  await page.addScriptTag({ path: CARD });
  await page.evaluate(() => {
    const w = /** @type {any} */ (window);
    const E = "todo.list";
    w.server = [{ uid: "1", summary: "Mælk", status: "needs_action" }];
    w.saves = []; // add_item calls waiting to be settled by the test
    const card = (w.card = document.createElement("buymeapie-card"));
    const hass = {
      callService: async (_d, service, data) => {
        if (service === "get_items") return { response: { [E]: { items: structuredClone(w.server) } } };
        if (service === "add_item") return new Promise((resolve, reject) => w.saves.push({ data, resolve, reject }));
        w.calls = [...(w.calls || []), service];
      },
      callWS: async ({ type, query }) =>
        type.endsWith("categories") ? { x: 1 } : [{ title: query + "-hit", use_count: 1, group_id: 0 }],
    };
    // A changed entity state object is what makes the card reload its items
    w.push = () => { card.hass = { ...hass, states: { [E]: { state: String(w.server.length), attributes: {} } } }; };
    // Server stores the item; publish=false mimics HA's debounced refresh
    w.finish = (i, publish = true) => {
      w.server.unshift({ uid: `srv-${i}`, summary: w.saves[i].data.item, status: "needs_action" });
      w.saves[i].resolve();
      if (publish) w.push();
    };
    card.setConfig({ entity: E });
    document.body.append(card);
    w.push();
  });
  await expect(page.locator(".bmap-item")).toHaveCount(1);
});

const titles = (page) => page.locator(".bmap-item-title").allTextContents();
const saves = (page, n) => expect.poll(() => page.evaluate(() => /** @type {any} */ (window).saves.length)).toBe(n);

test("a finished save does not interrupt typing the next entry", async ({ page }) => {
  const input = page.locator(".bmap-input");
  await input.click();
  await page.keyboard.type("Smør");
  await page.keyboard.press("Enter");
  await expect(input).toBeFocused();
  await page.keyboard.type("Bræd");
  await page.keyboard.press("ArrowLeft"); // caret position must survive as well
  await saves(page, 1);
  await page.evaluate(() => { /** @type {any} */ (window).node = document.querySelector(".bmap-input"); });
  await page.evaluate(() => /** @type {any} */ (window).finish(0));
  await expect(page.locator('.bmap-item[data-uid="srv-0"]')).toHaveCount(1);

  expect(await page.evaluate(() => /** @type {any} */ (window).node === document.querySelector(".bmap-input"))).toBe(true);
  await expect(input).toBeFocused();
  await page.keyboard.type("ø");
  await expect(input).toHaveValue("Bræød");
  expect(await titles(page)).toEqual(["Smør", "Mælk"]);
});

test("an entry still being saved stays listed when an earlier one completes", async ({ page }) => {
  await page.locator(".bmap-input").click();
  await page.keyboard.type("Smør");
  await page.keyboard.press("Enter");
  await saves(page, 1);
  await page.keyboard.type("Brød");
  await page.keyboard.press("Enter");
  await saves(page, 2);

  await page.evaluate(() => /** @type {any} */ (window).finish(0));
  await expect(page.locator('.bmap-item[data-uid="srv-0"]')).toHaveCount(1);
  expect(await titles(page)).toEqual(["Brød", "Smør", "Mælk"]);

  await page.evaluate(() => /** @type {any} */ (window).finish(1, false)); // saved, refresh still pending
  expect(await titles(page)).toEqual(["Brød", "Smør", "Mælk"]);

  await page.evaluate(() => /** @type {any} */ (window).push());
  await expect(page.locator('.bmap-item[data-uid="srv-1"]')).toHaveCount(1);
  expect(await titles(page)).toEqual(["Brød", "Smør", "Mælk"]); // replaced, not duplicated
});

test("re-adding a completed item does not duplicate it", async ({ page }) => {
  await page.evaluate(() => {
    const w = /** @type {any} */ (window);
    w.server = [{ uid: "1", summary: "Mælk", status: "completed" }];
    w.push();
  });
  await expect(page.locator(".bmap-item.completed")).toHaveCount(1);
  await page.locator(".bmap-input").click();
  await page.keyboard.type("mælk");
  await page.keyboard.press("Enter");
  await saves(page, 1);
  // The API revives the old item under its existing id
  await page.evaluate(() => {
    const w = /** @type {any} */ (window);
    w.server[0].status = "needs_action";
    w.saves[0].resolve();
    w.push();
  });
  await expect(page.locator(".bmap-item")).toHaveCount(1);
  await expect(page.locator('.bmap-item[data-uid="1"]')).toHaveCount(1);
});

test("deleting and toggling still work", async ({ page }) => {
  await page.locator(".bmap-item").hover();
  await page.locator(".bmap-checkbox").click();
  await expect(page.locator(".bmap-item.completed")).toHaveCount(1);
  await page.locator(".bmap-item").hover();
  await page.locator(".bmap-delete").click();
  await expect(page.locator(".bmap-item")).toHaveCount(0);
  expect(await page.evaluate(() => /** @type {any} */ (window).calls)).toEqual(["update_item", "remove_item"]);
});

test("a failed save removes the entry", async ({ page }) => {
  await page.locator(".bmap-input").click();
  await page.keyboard.type("Smør");
  await page.keyboard.press("Enter");
  await saves(page, 1);
  await page.evaluate(() => /** @type {any} */ (window).saves[0].reject(new Error("offline")));
  await expect(page.locator(".bmap-item")).toHaveCount(1);
});

test("suggestions do not reappear after submitting", async ({ page }) => {
  await page.locator(".bmap-input").click();
  await page.keyboard.type("Smør");
  await page.keyboard.press("Enter"); // before the 150 ms suggestion debounce fires
  await page.waitForTimeout(400);
  await expect(page.locator(".bmap-suggestions")).toBeHidden();
});
