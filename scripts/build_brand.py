#!/usr/bin/env python3
"""Build the brand files from tokens/brand.json and the fonts.

Usage: build_brand.py [--check]
With --check, the script writes no files. It fails if a built file is not current.
"""

import argparse
import io
import json
import sys
from functools import cached_property
from pathlib import Path

import pathops
import resvg_py
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
NAME = "HyperHyperion"
TAGLINE = "A Rust version of the Hyperion mainframe emulator"
TRACKING = -0.07  # Space between the letters of the name, in em.
MIN_CONTRAST = 4.5
ICO_SIZES = (16, 32, 48)


# ---------------------------------------------------------------- Geometry

def rectangles(*boxes, offset=(0, 0)):
    """Return one path that joins rectangles.

    boxes: (left, top, right, bottom) tuples.
    offset: the distance to move the path, as (x, y).
    """
    dx, dy = offset
    path = pathops.Path()
    pen = path.getPen()
    for left, top, right, bottom in boxes:
        x0, y0, x1, y1 = left + dx, top + dy, right + dx, bottom + dy
        pen.moveTo((x0, y0))
        for point in ((x1, y0), (x1, y1), (x0, y1)):
            pen.lineTo(point)
        pen.closePath()
    path.simplify(fix_winding=True)
    return path


def path_data(path):
    """Return the SVG path data of a path.

    path: a pathops.Path.
    """
    pen = SVGPathPen(None, ntos=lambda value: f"{value:.2f}".rstrip("0").rstrip("."))
    path.draw(pen)
    return pen.getCommands()


class Typeface:
    """A font file that gives text as outlines."""

    def __init__(self, filename):
        """Open a font.

        filename: the name of a file in the fonts directory.
        """
        self.font = TTFont(ROOT / "fonts" / filename)
        self.units = self.font["head"].unitsPerEm

    def outline(self, text, size, x, baseline, tracking=0.0):
        """Return the outline of a line of text and the x position of its end.

        text: the characters to draw.
        size: the font size.
        x, baseline: the start position.
        tracking: the space to add after each character, in em.
        """
        glyphs, characters, scale = self.font.getGlyphSet(), self.font.getBestCmap(), size / self.units
        path = pathops.Path()
        for character in text:
            glyph = glyphs[characters[ord(character)]]
            glyph.draw(TransformPen(path.getPen(glyphSet=glyphs), (scale, 0, 0, -scale, x, baseline)))
            x += glyph.width * scale + tracking * size
        path.simplify(fix_winding=True)
        return path, x - tracking * size


# ---------------------------------------------------------------- Drawings

class Drawing:
    """Base class for an SVG drawing. A subclass sets the size and the shapes."""

    title = NAME
    width = height = 64

    def shapes(self):
        """Return the SVG elements of the drawing as a list of strings."""
        raise NotImplementedError

    def svg(self):
        """Return the full SVG document."""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width:g} {self.height:g}" '
                f'role="img" aria-label="{self.title}">{"".join(self.shapes())}</svg>\n')

    def png(self, width):
        """Return the drawing as PNG data.

        width: the image width in pixels.
        """
        return bytes(resvg_py.svg_to_bytes(svg_string=self.svg(), width=width))


def fill(path, color):
    """Return an SVG path element.

    path: a pathops.Path.
    color: the fill color.
    """
    return f'<path fill="{color}" d="{path_data(path)}"/>'


class Ink:
    """Two ink colors: one for each strike of the letter."""

    def __init__(self, top, under):
        """Set the colors.

        top: the color of the second strike, which is on top.
        under: the color of the first strike. None makes a logo with one color.
        """
        self.top, self.under = top, under


class Mark(Drawing):
    """The letter H, printed twice."""

    H = ((0, 0, 14, 46), (26, 0, 40, 46), (14, 16, 26, 28))
    TOP, UNDER, LINE = (14, 0), (0, 8), 2
    width, height = 54, 54

    def __init__(self, ink):
        """Set the colors.

        ink: the Ink to use.
        """
        self.ink = ink

    def shapes(self):
        top, under = rectangles(*self.H, offset=self.TOP), rectangles(*self.H, offset=self.UNDER)
        if self.ink.under is None:
            # With one color, lines keep the first strike apart from the second.
            lines = rectangles(*((0, y, self.width, y + self.LINE) for y in range(self.UNDER[1], self.height, 2 * self.LINE)))
            under = pathops.op(pathops.op(under, lines, pathops.PathOp.INTERSECTION), top, pathops.PathOp.DIFFERENCE)
        return [fill(under, self.ink.under or self.ink.top), fill(top, self.ink.top)]


class SmallMark(Mark):
    """The mark on a 14-unit grid. Its edges stay sharp at 16, 32 and 48 pixels."""

    H = ((0, 0, 3, 11), (7, 0, 10, 11), (3, 4, 7, 7))
    TOP, UNDER = (4, 0), (0, 3)
    width = height = 14


class Wordmark(Drawing):
    """The project name, printed twice."""

    SIZE, OFFSET, MARGIN = 40, 2, 2

    def __init__(self, ink, typeface):
        """Set the colors and the font.

        ink: the Ink to use. With one color, the name has one strike.
        typeface: the Typeface of the name.
        """
        self.ink = ink
        ascent, descent = self.SIZE * 0.9, self.SIZE * 0.22
        baseline = self.MARGIN + ascent
        self.top, end = typeface.outline(NAME, self.SIZE, self.MARGIN + self.OFFSET, baseline, TRACKING)
        self.under, _ = typeface.outline(NAME, self.SIZE, self.MARGIN, baseline + self.OFFSET, TRACKING)
        self.width = round(end + self.MARGIN)
        self.height = round(baseline + descent + self.OFFSET + self.MARGIN)

    def shapes(self):
        under = [fill(self.under, self.ink.under)] if self.ink.under else []
        return under + [fill(self.top, self.ink.top)]


class Group(Drawing):
    """A drawing that contains other drawings."""

    def __init__(self, width, height, parts, background=()):
        """Set the contents.

        width, height: the size of the drawing.
        parts: (drawing, x, y, scale) tuples.
        background: SVG elements to draw first.
        """
        self.width, self.height = width, height
        self.parts, self.background = parts, background

    def shapes(self):
        groups = [f'<g transform="translate({x:g} {y:g}) scale({scale:g})">{"".join(part.shapes())}</g>'
                  for part, x, y, scale in self.parts]
        return [*self.background, *groups]


class Line(Drawing):
    """One line of text with one color."""

    def __init__(self, text, typeface, size, color):
        """Set the text.

        text: the characters to draw.
        typeface: the Typeface to use.
        size: the font size.
        color: the fill color.
        """
        self.path, self.width = typeface.outline(text, size, 0, size)
        self.height, self.color = size * 1.3, color

    def shapes(self):
        return [fill(self.path, self.color)]


# ---------------------------------------------------------------- Files

class Kit:
    """All the built brand files."""

    def __init__(self, tokens):
        """Set the source data.

        tokens: the contents of tokens/brand.json.
        """
        self.tokens = tokens
        color = tokens["palette"]
        self.color = color
        self.inks = {
            "": Ink(color["ribbon"], color["first-strike"]),
            "-dark": Ink(color["paper"], color["first-strike"]),
            "-black": Ink("#000000", None),
            "-white": Ink("#FFFFFF", None),
        }

    @cached_property
    def name_face(self):
        """Return the Typeface of the name."""
        return Typeface("martian-mono-800.woff2")

    def lockup(self, ink):
        """Return the mark and the name in one row.

        ink: the Ink to use.
        """
        mark, word = Mark(ink), Wordmark(ink, self.name_face)
        scale = word.height / mark.height
        gap = 12
        return Group(round(word.height + gap + word.width), word.height,
                     [(mark, 0, 0, scale), (word, word.height + gap, 0, 1)])

    def tile(self, mark, size, margin):
        """Return the mark on a square tile.

        mark: a Mark.
        size: the side of the square.
        margin: the space around the mark.
        """
        ground = f'<path fill="{self.color["green-bar"]}" d="M0 0H{size}V{size}H0Z"/>'
        return Group(size, size, [(mark, margin, margin, (size - 2 * margin) / mark.width)], [ground])

    def social(self):
        """Return the picture that other sites show with a link."""
        width, height, bar = 1280, 640, 64
        background = [f'<path fill="{self.color["paper"]}" d="M0 0H{width}V{height}H0Z"/>']
        background += [f'<path fill="{self.color["green-bar"]}" d="M0 {y}H{width}V{y + bar}H0Z"/>'
                       for y in range(0, height, 2 * bar)]
        # Paper feed holes, one for each bar.
        background += [f'<circle fill="#B9CFC0" cx="{x}" cy="{y}" r="11"/>'
                       for x in (36, width - 36) for y in range(bar // 2, height, bar)]
        logo = self.lockup(self.inks[""])
        line = Line(TAGLINE, Typeface("hanken-grotesk-400.woff2"), 38, self.color["ribbon"])
        scale = 960 / logo.width
        left = (width - 960) / 2
        return Group(width, height, [(logo, left, 210, scale), (line, left + 4, 384, 1)], background)

    def css(self):
        """Return the style sheet with the fonts and the color variables."""
        def variables(theme, indent):
            """Return the color variables of a theme as CSS lines."""
            return "\n".join(f"{indent}--hh-{name}: {value};" for name, value in self.tokens["themes"][theme].items())

        faces = "\n".join(
            f'@font-face {{\n  font-family: "{f["family"]}";\n  font-style: {f["style"]};\n  font-weight: {f["weight"]};\n'
            f'  font-display: swap;\n  src: url("../fonts/{f["file"]}") format("woff2");\n}}' for f in self.tokens["fonts"])
        return f"""/* Built by scripts/build_brand.py from tokens/brand.json. Do not edit this file. */
{faces}

:root {{
  color-scheme: light;
{variables("light", "  ")}
  --hh-font-heading: "Martian Mono", ui-monospace, monospace;
  --hh-font-body: "Hanken Grotesk", system-ui, sans-serif;
  --hh-font-code: "Martian Mono", ui-monospace, monospace;
  --hh-heading-tracking: {TRACKING}em;
  --hh-radius: 4px;
  --hh-bar: 48px;
  --hh-green-bar-paper: repeating-linear-gradient(180deg, var(--hh-surface) 0 var(--hh-bar), var(--hh-background) var(--hh-bar) calc(2 * var(--hh-bar)));
}}

@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    color-scheme: dark;
{variables("dark", "    ")}
  }}
}}

:root[data-theme="dark"] {{
  color-scheme: dark;
{variables("dark", "  ")}
}}
"""

    def files(self):
        """Return all the built files as a map from path to bytes."""
        text = {"css/brand.css": self.css()}
        for suffix, ink in self.inks.items():
            text[f"logo/mark{suffix}.svg"] = Mark(ink).svg()
            text[f"logo/wordmark{suffix}.svg"] = Wordmark(ink, self.name_face).svg()
            text[f"logo/logo{suffix}.svg"] = self.lockup(ink).svg()
        small = self.tile(SmallMark(self.inks[""]), 16, 1)
        large = self.tile(Mark(self.inks[""]), 512, 96)
        social = self.social()
        text["icons/favicon.svg"] = small.svg()
        text["icons/avatar.svg"] = large.svg()
        files = {path: content.encode() for path, content in text.items()}
        files["icons/favicon.ico"] = icon([small.png(size) for size in ICO_SIZES])
        files["icons/apple-touch-icon.png"] = large.png(180)
        files["icons/icon-192.png"] = large.png(192)
        files["icons/avatar.png"] = large.png(512)
        files["social/preview.png"] = social.png(1280)
        files["logo/logo.png"] = self.lockup(self.inks[""]).png(1600)
        files["logo/logo-dark.png"] = self.lockup(self.inks["-dark"]).png(1600)
        return files


def icon(pictures):
    """Return an ICO file.

    pictures: PNG data for each size, smallest first.
    """
    images = [Image.open(io.BytesIO(data)).convert("RGBA") for data in pictures]
    output = io.BytesIO()
    images[-1].save(output, "ICO", sizes=[image.size for image in images], append_images=images[:-1])
    return output.getvalue()


# ---------------------------------------------------------------- Checks

def luminance(color):
    """Return the relative luminance of a color, as WCAG 2 defines it.

    color: a #RRGGBB string.
    """
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return sum(weight * c for weight, c in zip((0.2126, 0.7152, 0.0722), linear))


def contrast(first, second):
    """Return the contrast ratio of two colors.

    first, second: #RRGGBB strings.
    """
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


def contrast_errors(tokens):
    """Return a message for each text color that is not easy to read.

    tokens: the contents of tokens/brand.json.
    """
    errors = []
    for theme, colors in tokens["themes"].items():
        for front, back in tokens["contrast"]:
            ratio = contrast(colors[front], colors[back])
            if ratio < MIN_CONTRAST:
                errors.append(f"{theme}: {front} on {back} has a contrast of {ratio:.2f}. The minimum is {MIN_CONTRAST}.")
    return errors


def main():
    """Build or check the files. Return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if a built file is not current")
    check = parser.parse_args().check
    tokens = json.loads((ROOT / "tokens/brand.json").read_text())
    errors = contrast_errors(tokens)
    for name, data in Kit(tokens).files().items():
        path = ROOT / name
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        elif not path.exists() or path.read_bytes() != data:
            errors.append(f"{name} is not current. Run scripts/build_brand.py.")
    print("\n".join(errors) or "All brand files are correct.", file=sys.stderr if errors else sys.stdout)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
