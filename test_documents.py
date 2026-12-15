import io
import unittest
import zipfile
from documents import load_document, unwrap


class ImportTests(unittest.TestCase):
    def test_wrapped_ocr(self):
        self.assertEqual(unwrap('Pay within\n30 days.\nRenew annually.'), 'Pay within 30 days.\nRenew annually.')

    def test_invalid(self):
        for content, kind in [(b'bad', 'docx'), (b'', 'pdf'), (b'a', 'exe')]:
            with self.assertRaises(ValueError):
                load_document(content, kind)

    def test_docx(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as z:
            z.writestr('word/document.xml', '<doc><p><t>Pay </t><t>in 45 days.</t></p></doc>')
        page = load_document(stream.getvalue(), 'docx')[0]
        self.assertIsNone(page['page'])
        self.assertEqual(page['text'], 'Pay in 45 days.')

    def test_txt(self):
        self.assertEqual(load_document(b'one\ntwo', 'txt')[0]['text'], 'one\ntwo')
