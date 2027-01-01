// Browser checks against the installed demo and its unavailable-candidate variant.
const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");
const fs = require("node:fs");
(async () => {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || undefined,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 990 },
    });
    page.setDefaultTimeout(4500);
    const errors = [],
      network = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error(msg.text());
    });
    await page.route(/^https?:/, (route) => {
      network.push(route.request().url());
      return route.abort();
    });
    await page.goto(pathToFileURL(process.argv[2]).href);
    const shot = async (label) => {
      if (process.env.VIEWER_CAPTURE)
        await page.screenshot({
          path: process.env.VIEWER_CAPTURE + "/" + label + ".png",
        });
    };
    const expectText = async (selector, what) =>
      assert.ok(
        (await page.locator(selector).first().innerText()).includes(what),
        selector + " missing " + what,
      );
    const click = (selector) => page.locator(selector).first().click();
    await expectText(".decision", "HOLD");
    await shot("overview");
    assert.equal(await page.locator("tbody tr").count(), 6);
    await click(".case");
    await expectText("dialog", "650");
    await expectText("dialog", "500");
    await shot("pair");
    await click("dialog [data-evidence=E3]");
    await expectText("dialog", "runs__get_observation");
    await click("dialog [data-pair=P1]");
    await page.keyboard.press("Escape");
    await click(".metric[data-action=new_failure]");
    assert.equal(await page.locator("tbody tr").count(), 5);
    await page.fill("input", "edge-below");
    assert.equal(await page.locator("tbody tr").count(), 1);
    await page.fill("input", "none-here");
    await click(".empty button");
    await page.selectOption("#filter", "stable");
    assert.equal(await page.locator("tbody tr").count(), 1);
    await click("nav [data-page=trace]");
    await shot("trace");
    await click(".fact .cite");
    await expectText("dialog", "Verified tool response");
    await page.keyboard.press("Escape");
    await click("nav [data-page=overview]");
    await click(".decision");
    await expectText("dialog", "Critical budget");
    await click("[data-action=close]");
    const download = page.waitForEvent("download");
    await click("[data-action=download]");
    assert.ok(
      fs.readFileSync(await (await download).path(), "utf8").includes("HOLD"),
    );
    for (const width of [1280, 1024, 800, 390, 360]) {
      await page.setViewportSize({ width, height: 844 });
      if (width === 390) await shot("mobile");
      for (const name of ["overview", "trace", "tests"]) {
        await click("nav [data-page=" + name + "]");
        assert.ok(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
          name + " overflow " + width,
        );
      }
      await click("nav [data-page=overview]");
    }
    await page.selectOption("#runs", "1");
    await expectText(".decision", "INSUFFICIENT EVIDENCE");
    await expectText(".metrics", "0 scored");
    await click(".decision");
    await expectText("dialog", "0/6");
    await page.keyboard.press("Escape");
    await click(".case");
    await expectText("dialog", "http_503");
    assert.deepEqual(network, []);
    assert.deepEqual(errors, []);
    console.log(
      "Dashboard interactions, export, five viewport sizes, evidence gaps and no external requests passed.",
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
