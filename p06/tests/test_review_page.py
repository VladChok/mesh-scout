"""Owned RGB/RGBA test images and the real offline review/download entry point."""

import base64
import copy
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from p06.review_page import render_review


ANALYSIS = 'a' * 64
SNAPSHOT = 'b' * 64


def png(width, height, channels, pixels, *, filters=False):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

    scan = bytearray()
    old = bytes(width * channels)
    for y in range(height):
        row = bytes(v for x in range(width) for v in pixels(x, y))
        # Up-filtered RGBA rows exercise actual alpha reconstruction across scanlines.
        if filters and y:
            scan.append(2)
            scan.extend((a - b) & 255 for a, b in zip(row, old))
        else:
            scan.append(0)
            scan.extend(row)
        old = row
    header = struct.pack('>IIBBBBB', width, height, 8, {3: 2, 4: 6}[channels], 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(scan)) + chunk(b'IEND', b'')


def fixture():
    front = png(64, 48, 3, lambda x, y: (30 + x, 40 + y, 90))
    items = []
    specs = [('eye_a', 'Глаз слева на изображении', 'EYE', 16, 17, [0, 4]),
             ('eye_b', 'Глаз справа на изображении', 'EYE', 48, 17, [2, 3]),
             ('mouth', 'Рот', 'MOUTH', 32, 32, [1, 5])]
    for key, title, label, cx, cy, faces in specs:
        mask = png(64, 48, 4, lambda x, y: (140, 255, 194, 148 if abs(x-cx) <= 4 and abs(y-cy) <= 2 else 0),
                   filters=True)
        items.append(dict(id=key, title=title, label=label, mask_png=mask, regions=[dict(region='n0:m0:p0:c0', faces=faces)]))
    return front, items


class _Document(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.tags = []
        self.chunks = {}
        self.active = None
        self.feed(raw.decode())

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.tags.append((tag, values))
        if tag in ('script', 'style', 'template'):
            self.active = tag
            self.chunks[tag] = ''

    def handle_endtag(self, tag):
        if tag == self.active:
            self.active = None

    def handle_data(self, value):
        if self.active:
            self.chunks[self.active] += value


class ReviewPageTests(unittest.TestCase):
    def test_exact_embedded_images_pins_and_empty_initial_authority(self):
        front, items = fixture()
        page = render_review(front, items, ANALYSIS, SNAPSHOT)
        doc = _Document(page)
        images = [attrs for tag, attrs in doc.tags if tag == 'img']
        self.assertEqual([base64.b64decode(img['src'].split(',', 1)[1]) for img in images],
                         [front] + [item['mask_png'] for item in items])
        data = json.loads(base64.b64decode(doc.chunks['template']))
        self.assertEqual((data['analysis_sha256'], data['snapshot_sha256']), (ANALYSIS, SNAPSHOT))
        self.assertTrue(all(set(item) == {'id', 'label', 'regions'} for item in data['candidates']))
        buttons = [attrs for tag, attrs in doc.tags if tag == 'button']
        self.assertTrue(all(b.get('aria-pressed') != 'true' for b in buttons if 'data-choice' in b))
        self.assertIn('disabled', next(b for b in buttons if b.get('id') == 'save'))
        csp = next(attrs['content'] for tag, attrs in doc.tags if attrs.get('http-equiv') == 'Content-Security-Policy')
        for kind in ('script', 'style'):
            integrity = base64.b64encode(hashlib.sha256(doc.chunks[kind].encode()).digest()).decode()
            self.assertIn(f"{kind}-src 'sha256-{integrity}'", csp)
        self.assertIn("connect-src 'none'", csp)
        self.assertIn("default-src 'none'", csp)
        self.assertNotIn("'unsafe-inline'", csp)

    def test_untrusted_title_cannot_add_html_or_script(self):
        front, items = fixture()
        items[0]['title'] = '\"><img src=x onerror=alert(1)></script>'
        doc = _Document(render_review(front, items, ANALYSIS, SNAPSHOT))
        self.assertEqual(sum(tag == 'img' for tag, _ in doc.tags), 4)
        self.assertEqual(sum(tag == 'script' for tag, _ in doc.tags), 1)
        self.assertFalse(any(any(key.startswith('on') for key in attrs) for _, attrs in doc.tags))
        self.assertNotIn('onerror', doc.chunks['script'])
        self.assertFalse(any('src' in attrs and not attrs['src'].startswith('data:image/png;base64,') for _, attrs in doc.tags))

    def test_hold_unknown_ids_labels_overlapping_or_invalid_scopes(self):
        front, items = fixture()
        for field, value in [('id', 'mouth'), ('id', 'evil\" onclick=alert(1)'), ('label', 'MOUTH'),
                             ('label', '<script>'), ('title', 'Рот\x00'), ('regions', []),
                             ('regions', [{'region': 'n0:m0:p0:c99', 'faces': [3]}]),
                             ('regions', [{'region': 'n0:m0:p0:c0', 'faces': [0, 0]}]),
                             ('regions', [{'region': 'n0:m0:p0:c0', 'faces': [True]}]),
                             ('regions', [{'region': '../elsewhere', 'faces': [0]}])]:
            with self.subTest(field=field, value=value):
                changed = copy.deepcopy(items)
                changed[0][field] = value
                with self.assertRaisesRegex(ValueError, 'HOLD_REVIEW_'):
                    render_review(front, changed, ANALYSIS, SNAPSHOT)
        with self.assertRaisesRegex(ValueError, 'BINDING'):
            render_review(front, items, '</template>', SNAPSHOT)

    def test_png_profile_range_integrity_and_actual_mask_alpha(self):
        front, items = fixture()
        for mask in [front, b'<svg onload=alert(1)>', items[0]['mask_png'] + b'trailing',
                     png(63, 48, 4, lambda x, y: (0, 0, 0, 100 if x == y else 0)),
                     png(64, 48, 4, lambda x, y: (255, 255, 255, 0), filters=True),
                     png(64, 48, 4, lambda x, y: (1, 2, 3, 255), filters=True)]:
            with self.subTest(length=len(mask)):
                changed = copy.deepcopy(items)
                changed[0]['mask_png'] = mask
                with self.assertRaisesRegex(ValueError, 'HOLD_REVIEW_'):
                    render_review(front, changed, ANALYSIS, SNAPSHOT)
        self.assertIn('нет предложенных зон', render_review(front, [], ANALYSIS, SNAPSHOT).decode())


@unittest.skipUnless(os.environ.get('P06_TEST_CHROMIUM'), 'Optional isolated browser replay requires P06_TEST_CHROMIUM')
class ReviewBrowserTests(unittest.TestCase):
    def test_offline_masks_neutral_reject_and_single_download(self):
        from playwright.sync_api import sync_playwright

        front, items = fixture()
        with tempfile.TemporaryDirectory() as temp, sync_playwright() as runtime:
            folder = Path(temp)
            sheet = folder / 'review.html'
            sheet.write_bytes(render_review(front, items, ANALYSIS, SNAPSHOT))
            browser = runtime.chromium.launch(executable_path=os.environ['P06_TEST_CHROMIUM'], headless=True,
                                               args=['--disable-extensions', '--disable-background-networking'])
            for width, height, flow in [(1160, 820, 'partial'), (390, 844, 'reject'), (820, 900, 'confirm')]:
                with self.subTest(width=width):
                    ctx = browser.new_context(offline=True, accept_downloads=True, viewport=dict(width=width, height=height))
                    page = ctx.new_page()
                    requests, errors, downloads = [], [], []
                    page.on('request', lambda item: requests.append(item.url))
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('download', lambda item: downloads.append(item.suggested_filename))
                    page.goto(sheet.as_uri())
                    page.wait_for_selector('html[data-ready=yes]', state='attached')
                    save = page.locator('#save')
                    self.assertTrue(save.is_disabled())
                    self.assertEqual(page.locator('[data-choice][aria-pressed=true]').count(), 0)
                    page.locator('[data-view=front]').click()
                    self.assertEqual(page.locator('img[data-mask]:visible').count(), 0)
                    page.locator('[data-view=mouth]').click()
                    self.assertEqual(page.locator('img[data-mask]:visible').count(), 1)
                    self.assertTrue(save.is_disabled())
                    self.assertEqual(page.locator('#front').bounding_box(), page.locator('img[data-mask=mouth]').bounding_box())
                    self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'))
                    page.locator('[data-area=mouth] [data-choice=confirm]').click()
                    page.locator('[data-area=mouth] [data-choice=clear]').click()
                    self.assertTrue(save.is_disabled())
                    if flow == 'reject':
                        page.locator('#reject-all').click()
                    else:
                        page.locator('#confirm-all').click()
                    if flow == 'partial':
                        page.locator('[data-area=eye_b] [data-choice=clear]').click()
                        page.locator('[data-area=mouth] [data-choice=reject]').click()
                    with page.expect_download() as pending:
                        save.click()
                    out = folder / ('decision-' + str(width) + '.json')
                    pending.value.save_as(out)
                    result = json.loads(out.read_bytes())
                    self.assertEqual((result['schema'], result['analysis_sha256'], result['snapshot_sha256']),
                                     ('semantic-decisions/v1', ANALYSIS, SNAPSHOT))
                    self.assertEqual(result['symmetry'], [])
                    selected = [0, 2] if flow == 'partial' else list(range(3))
                    self.assertEqual(len(result['regions']), len(selected))
                    for record, index in zip(result['regions'], selected):
                        decision = 'reject' if flow == 'reject' or (flow == 'partial' and index == 2) else 'confirm'
                        loop = 'mouth_loop' if index == 2 else 'eye_loop'
                        self.assertEqual(record, dict(**items[index]['regions'][0], label=items[index]['label'],
                                         decision=decision, protect=False, intentional_asymmetry=False,
                                         loops=[loop] if decision == 'confirm' else []))
                    self.assertEqual(downloads, ['semantic-decisions.json'])
                    self.assertTrue(save.is_disabled())
                    self.assertFalse(errors)
                    self.assertTrue(all(url == sheet.as_uri() or url.startswith('data:image/png;base64,') for url in requests))
                    ctx.close()
            browser.close()


if __name__ == '__main__':
    unittest.main()
