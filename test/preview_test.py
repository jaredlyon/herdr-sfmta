import argparse
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sfmta_build", ROOT / "tools" / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class PreviewHeightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man = json.loads((ROOT / "assets" / "sprites.json").read_text())
        cls.scene = json.loads((ROOT / "assets" / "scene.json").read_text())
        cls.meta, cls.variants = build.load(cls.man)

    def render(self, height, **options):
        args = argparse.Namespace(width=480, height=height, phase="night", cloud=0, fog=0,
                                  low=0, rain=0, season=None, party=False, coconut="nap")
        vars(args).update(options)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.png"
            build.preview(path, args, self.man, self.scene, self.meta, self.variants)
            with Image.open(path) as image:
                return image.convert("RGB")

    def test_default_height_matches_explicit_nominal_height(self):
        self.assertEqual(self.render(None).tobytes(), self.render(125).tobytes())

    def test_positive_heights_include_tiny_cropped_and_expanded_views(self):
        for height in (1, 60, 125, 150, 250):
            with self.subTest(height=height):
                self.assertEqual(self.render(height).size, (960, height * 2))

    def test_expanded_upper_sky_has_actual_star_pixels(self):
        star_colors = {(207, 214, 255), (143, 155, 208)}
        for height in (150, 250):
            with self.subTest(height=height):
                image = self.render(height)
                upper = image.crop((0, 0, image.width, (height - 125) * 2))
                self.assertGreater(sum(pixel in star_colors for pixel in upper.getdata()), 20)

    def test_low_overcast_fills_the_extra_sky_without_gaps(self):
        clear_ceiling = self.render(250, phase="day", cloud=1)
        low_ceiling = self.render(250, phase="day", cloud=1, low=1)
        for y in (0, 20, 100, 124):
            before = clear_ceiling.crop((0, y * 2, clear_ceiling.width, y * 2 + 1))
            after = low_ceiling.crop((0, y * 2, low_ceiling.width, y * 2 + 1))
            changed = sum(pixel != (0, 0, 0) for pixel in ImageChops.difference(before, after).getdata())
            self.assertGreater(changed, before.width * 0.95)

    def test_rain_reaches_the_extra_sky_but_subway_stays_dry(self):
        clear = self.render(250)
        rainy = self.render(250, rain=0.8)
        self.assertIsNotNone(ImageChops.difference(clear.crop((0, 0, 960, 20)),
                                                  rainy.crop((0, 0, 960, 20))).getbbox())
        bottom = (self.scene["sky"]["rainBottom"] + 250 - self.scene["h"]) * 2
        self.assertEqual(clear.crop((0, bottom, 960, 500)).tobytes(),
                         rainy.crop((0, bottom, 960, 500)).tobytes())

    def test_nonpositive_cli_height_is_rejected_before_loading_art(self):
        for height in (0, -1):
            with self.subTest(height=height), patch.object(sys, "argv", ["build.py", "--height", str(height)]), \
                    patch.object(build, "load", side_effect=AssertionError("art should not load")), \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                with self.assertRaises(SystemExit) as caught:
                    build.main()
                self.assertEqual(caught.exception.code, 2)
                self.assertIn("--height must be positive", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
