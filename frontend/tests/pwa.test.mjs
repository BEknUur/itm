import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const publicUrl = (file) => new URL(`../public/${file}`, import.meta.url)

test('PWA manifest declares SafeStep and Android/maskable icons', async () => {
  const manifest = JSON.parse(await readFile(publicUrl('manifest.json'), 'utf8'))
  assert.equal(manifest.name, 'SafeStep — Adaptive Fraud Protection')
  assert.equal(manifest.short_name, 'SafeStep')
  assert.equal(manifest.display, 'standalone')
  assert.deepEqual(
    manifest.icons.map(({ sizes, purpose }) => [sizes, purpose]),
    [
      ['any', 'any'],
      ['192x192', 'any'],
      ['512x512', 'any'],
      ['192x192', 'maskable'],
      ['512x512', 'maskable'],
    ],
  )
})

test('PWA icon files have the required platform dimensions', async () => {
  const expected = {
    'icon-192.png': [192, 192],
    'icon-512.png': [512, 512],
    'maskable-192.png': [192, 192],
    'maskable-512.png': [512, 512],
    'apple-touch-icon.png': [180, 180],
    'mstile-150x150.png': [150, 150],
    'favicon-16x16.png': [16, 16],
    'favicon-32x32.png': [32, 32],
  }
  const dimensions = async (name) => {
    const bytes = await readFile(publicUrl(`icons/${name}`))
    assert.equal(bytes.subarray(1, 4).toString('ascii'), 'PNG')
    return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)]
  }
  for (const [name, size] of Object.entries(expected)) {
    assert.deepEqual(await dimensions(name), size)
  }
})

test('index links manifest, Apple icon and Windows tile metadata', async () => {
  const html = await readFile(new URL('../index.html', import.meta.url), 'utf8')
  assert.ok(html.includes('<link rel="manifest" href="/manifest.json" />'))
  assert.ok(html.includes('<link rel="apple-touch-icon" sizes="180x180" href="/icons/apple-touch-icon.png" />'))
  assert.ok(html.includes('<meta name="msapplication-TileImage" content="/icons/mstile-150x150.png" />'))
})

test('service worker bypasses API requests', async () => {
  const worker = await readFile(publicUrl('sw.js'), 'utf8')
  assert.match(worker, /url\.pathname\.startsWith\('\/api\/'\)/)
  assert.match(worker, /request\.method !== 'GET'/)
  assert.match(worker, /safestep-shell-v2/)
  assert.match(worker, /Navigation request failed/)
})
