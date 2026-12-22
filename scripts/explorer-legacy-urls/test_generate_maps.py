#!/usr/bin/env python3
"""Checks for generate_maps.py against the local Product Opener translations."""

import tempfile
import unittest
from pathlib import Path

from generate_maps import facet_maps, nginx_key, text_map

SERVER = Path(__file__).resolve().parents[3] / "openfoodfacts-server"
TAGS = SERVER / "po" / "tags"
COMMON = SERVER / "po" / "common"


@unittest.skipUnless(TAGS.is_dir() and COMMON.is_dir(), "openfoodfacts-server checkout missing")
class GenerateMapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facets, cls.english = facet_maps(TAGS)
        cls.texts = text_map(COMMON)

    def test_french_brand_words_map_to_english_explorer_key(self):
        self.assertIn(f"{nginx_key('marques')} brands;", self.facets)
        self.assertIn(f"{nginx_key('marque')} brands;", self.facets)
        self.assertIn("brands brands;", self.facets)
        self.assertIn("brand brands;", self.facets)

    def test_user_and_hyphenated_keys(self):
        self.assertEqual(self.english["users"], "contributors")
        self.assertIn("contributor contributors;", self.facets)
        self.assertIn("nutrition-grade nutrition-grades;", self.facets)
        self.assertIn("nutrition_grades nutrition-grades;", self.facets)
        self.assertIn("emb_codes packager-codes;", self.facets)

    def test_ambiguous_indonesian_word_is_omitted(self):
        self.assertIn("# negara:", self.facets)
        self.assertNotRegex(self.facets, r"(?m)^negara ")

    def test_native_and_product_opener_texts(self):
        self.assertIn("/conditions-d-utilisation /static/terms-of-use;", self.texts)
        self.assertIn("/contribuer /static/contribute;", self.texts)
        self.assertIn("/presse /press;", self.texts)
        self.assertIn("/terms-of-use /static/terms-of-use;", self.texts)
        self.assertNotIn("/faq /static/faq;", self.texts)
        self.assertNotIn("/faq /faq;", self.texts)

    def test_writes_both_maps(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "off_legacy_facets.map").write_text(self.facets, encoding="utf-8")
            (out / "off_legacy_texts.map").write_text(self.texts, encoding="utf-8")
            self.assertGreater((out / "off_legacy_facets.map").stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
