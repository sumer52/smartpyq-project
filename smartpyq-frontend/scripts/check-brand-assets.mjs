import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const publicAsset = name => readFileSync(new URL('../public/' + name, import.meta.url));
const sizes = {
  'favicon-16.png': 16, 'favicon-32.png': 32, 'favicon-48.png': 48,
  'apple-touch-icon.png': 180, 'icon-192.png': 192,
  'icon-512.png': 512, 'icon-maskable-512.png': 512,
};
for (const [name, size] of Object.entries(sizes)) {
  const png = publicAsset(name);
  assert.equal(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a', name + ': PNG signature');
  assert.equal(png.readUInt32BE(16), size, name + ': width');
  assert.equal(png.readUInt32BE(20), size, name + ': height');
}
const ico = publicAsset('favicon.ico');
assert.deepEqual([ico.readUInt16LE(0), ico.readUInt16LE(2)], [0, 1], 'ICO header');
const icoSizes = Array.from({ length: ico.readUInt16LE(4) }, (_, i) => ico[6 + 16 * i]);
for (const size of [16, 32, 48]) assert.ok(icoSizes.includes(size), 'Missing ICO size ' + size);
const logo = publicAsset('logo.webp');
assert.equal(logo.toString('ascii', 0, 4), 'RIFF');
assert.equal(logo.toString('ascii', 8, 12), 'WEBP');
const og = publicAsset('og-image.jpg');
assert.equal(og.readUInt16BE(0), 0xffd8);
const manifest = JSON.parse(publicAsset('site.webmanifest').toString('utf8'));
for (const key of ['theme_color', 'background_color']) assert.equal(manifest[key].toUpperCase(), '#191E1D', key);
for (const icon of manifest.icons) {
  const size = sizes[icon.src.replace(/^\//, '')];
  assert.ok(size && icon.sizes === size + 'x' + size, 'Manifest icon dimensions: ' + icon.src);
}
assert.ok(manifest.icons.some(icon => icon.purpose === 'maskable'), 'Maskable app icon required');
const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
assert.ok(html.includes('name="theme-color" content="#191E1D"'), 'Theme metadata must match approved charcoal');
console.log('Brand asset integrity: PNG sizes, ICO, WebP, JPEG, manifest and theme validated.');
