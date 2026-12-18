// Run with playwright-core and Chrome installed, against a local production build.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const url = 'http://127.0.0.1:' + (process.env.PORT || 8000);

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-unsafe-swiftshader'] });
  try {
    for (const width of [360, 768, 1280]) {
      const page = await browser.newPage({
        viewport: { width, height: 860 },
        reducedMotion: width < 1280 ? 'reduce' : 'no-preference',
      });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      const fit = async () => assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      const click = selector => page.locator(selector).click();
      const post = async (path, action) => {
        const upcoming = page.waitForResponse(r => r.url().endsWith(path));
        await action();
        assert.equal((await upcoming).status(), 200);
      };
      await page.goto(url, { waitUntil: 'networkidle' });
      await fit();
      const sound = page.locator('[data-sound-toggle]');
      for (const state of ['true','false']) {
        await sound.click();
        await page.waitForSelector('[data-sound-toggle][aria-pressed="' + state + '"]');
      }
      if (width < 1280) {
        await click('[data-step-next]');
        await click('[data-step-prev]');
      }
      await click('[data-submit]');
      assert.equal(await page.locator('[data-results]').isVisible(), false);
      for (let i = 0; i < 3; i++) {
        await click('[data-example]');
        const submit = () => post('/api/risk', () => click('[data-submit]'));
        if (i === 2) {
          // Arjun is outside the WHO age range. The site must withhold What-If.
          await submit();
          await page.waitForSelector('[data-results]');
          assert.equal(await page.locator('[data-whatif-section]').isVisible(), false);
        } else {
          await post('/api/scenario', submit);
        }
        await fit();
        for (const input of await page.locator('[data-whatif-controls] input:visible').all()) {
          const key = await input.getAttribute('type') === 'checkbox' ? 'Space' : 'ArrowLeft';
          await post('/api/scenario', () => input.press(key));
        }
        await page.locator('input[name="age"]').fill('33');
        assert.equal(await page.locator('[data-results]').isVisible(), false);
        await click('[data-clear]');
      }
      await page.goto(url + '/model#ecg', { waitUntil: 'networkidle' });
      await fit();
      assert.equal(await page.locator('#ecg').isVisible(), true);
      assert.deepEqual(errors, []);
      console.log('Passed at', width);
      await page.close();
    }
  } finally {
    await browser.close();
  }
})();
