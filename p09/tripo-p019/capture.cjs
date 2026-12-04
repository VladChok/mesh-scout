'use strict';
/* Run the isolated Ripper Review hook on a fixture or an authorized WebGL page. */
const { chromium } = require('playwright');
const { createHash, randomUUID } = require('node:crypto');
const { mkdir, writeFile } = require('node:fs/promises');
const path = require('node:path');

async function run(engine, output, url, mode, asset) {
  const fixture = mode === 'fixture';
  await mkdir(output);
  const browser = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 920 } });
    await page.addInitScript(() => {
      window.__WEBGLRIPPER_TEST__ = { onPreview: data => ({
        selected: data.meshes.map((_, i) => i), action: 'maya', format: 'glb', compact: false
      }) };
    });
    await page.addInitScript({ path: engine });
    if (mode === 'local-asset') {
      await page.route('https://meshscout.test/**', route => route.request().url().endsWith('/model.glb')
        ? route.fulfill({ path: asset, contentType: 'model/gltf-binary' })
        : route.fulfill({ path: path.join(__dirname, 'reference.html'), contentType: 'text/html' }));
    }
    const response = await page.goto(url, { timeout: 45000, waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => [...document.querySelectorAll('canvas')].some(c => c.width > 150), null, { timeout: 20000 })
      .catch(async error => {
        const state = await page.evaluate(() => ({ title: document.title, canvases: document.querySelectorAll('canvas').length,
          text: document.body?.innerText.slice(0, 360) }));
        await writeFile(path.join(output, 'page.json'), JSON.stringify({ ...state, status: response?.status(), url: page.url() }, null, 2));
        throw error;
      });
    if (!fixture) await page.waitForTimeout(3500);
    const capture = await page.evaluate(({ id, fixture, uvFromTop }) => new Promise((resolve, reject) => {
      const chunks = [];
      let selected;
      const timer = setTimeout(() => reject(new Error('Review capture timed out')), 35000);
      window.addEventListener('meshscout:review-error', event => {
        clearTimeout(timer);
        reject(new Error(event.detail.code));
      }, { once: true });
      window.addEventListener('meshscout:review-data', event => {
        if (event.detail.rid !== id) return;
        if (event.detail.index !== chunks.length) {
          clearTimeout(timer);
          reject(new Error('Unexpected Review chunk order'));
          return;
        }
        chunks.push(event.detail.data);
        selected = event.detail.selection || selected;
        if (event.detail.last) {
          clearTimeout(timer);
          resolve({ chunks, selected });
        } else setTimeout(() => window.dispatchEvent(new CustomEvent('meshscout:review-read', {
          detail: { rid: id }
        })), 0);
      });
      document.dispatchEvent(new CustomEvent('webglripper:page', { detail: JSON.stringify({
        type: 'review', reviewRid: id, settings: {
          skip_overlays: !fixture, skip_duplicates: !fixture, weld_vertices: false,
          compute_normals: false, bake_poses: false, should_download_zip: false, unflip_textures: !uvFromTop
        }
      }) }));
    }), { id: randomUUID(), fixture, uvFromTop: mode === 'local-asset' });
    const glb = Buffer.concat(capture.chunks.map(chunk => Buffer.from(chunk, 'base64')));
    if (!glb.subarray(0, 4).equals(Buffer.from('glTF'))) throw new Error('Review payload is not GLB');
    await writeFile(path.join(output, 'webgl.glb'), glb, { flag: 'wx' });
    const receipt = { sha256: createHash('sha256').update(glb).digest('hex'), selected: capture.selected, fixture: !!fixture };
    await writeFile(path.join(output, 'capture.json'), JSON.stringify(receipt, null, 2), { flag: 'wx' });
    console.log(JSON.stringify(receipt));
  } finally {
    await browser.close();
  }
}

const [engine, output, url, mode, asset] = process.argv.slice(2);
run(path.resolve(engine), path.resolve(output), url, mode, asset && path.resolve(asset)).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
