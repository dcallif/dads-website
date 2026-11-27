import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


def luminance(hex_color):
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) / 255 for index in (0, 2, 4))

    def linear(channel):
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)


def contrast_ratio(foreground, background):
    lighter, darker = sorted(
        (luminance(foreground), luminance(background)),
        reverse=True,
    )
    return (lighter + 0.05) / (darker + 0.05)


class ContrastTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        css_path = Path(settings.BASE_DIR).parent / "assets" / "css" / "site.css"
        css = css_path.read_text(encoding="utf-8")
        cls.colors = dict(
            re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", css)
        )

    def assertContrast(self, foreground, background, minimum):
        ratio = contrast_ratio(self.colors[foreground], self.colors[background])
        self.assertGreaterEqual(
            ratio,
            minimum,
            f"{foreground} on {background} is {ratio:.2f}:1, expected {minimum}:1",
        )

    def test_body_text_contrast(self):
        self.assertContrast("--ink", "--paper", 7)
        self.assertContrast("--ink-2", "--paper", 7)
        self.assertContrast("--muted", "--paper", 4.5)
        self.assertContrast("--muted", "--paper-2", 4.5)
        self.assertContrast("--muted", "--paper-3", 4.5)

    def test_accent_text_contrast(self):
        self.assertContrast("--brass-ink", "--paper", 4.5)
        self.assertContrast("--brass-ink", "--paper-3", 4.5)
        self.assertContrast("--oxide", "--paper", 4.5)

    def test_dark_surface_contrast(self):
        self.assertContrast("--paper-3", "--navy", 7)
        self.assertContrast("--paper-2", "--navy", 7)
        self.assertContrast("--brass-3", "--navy", 4.5)
        self.assertContrast("--brass-2", "--navy", 4.5)
        self.assertContrast("--navy-2", "--brass-2", 4.5)
