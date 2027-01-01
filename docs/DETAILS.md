# Brand details

## Logo

| File name | Use |
| --- | --- |
| `logo/logo` | The mark and the name. Use this file first. |
| `logo/mark` | The mark. Use it where the name is already shown. |
| `logo/wordmark` | The name. Use it where there is no space for the mark. |

Each file has four versions:

| End of the file name | Use |
| --- | --- |
| None | Light backgrounds |
| `-dark` | Dark backgrounds |
| `-black` | One-color print on a light surface |
| `-white` | One-color print on a dark surface |

Obey these rules:

- Keep a clear space around the logo. Make it equal to the width of one vertical bar of the H.
- Show the full logo at a width of 160 pixels or more. In a smaller space, use the mark.
- Show the one-color mark at a height of 48 pixels or more. Its lines are not clear below this size.
- At 48 pixels or less, use `icons/favicon.svg`. Its edges align with the pixels.
- Do not change the colors, the angle or the distance between the two letters.
- Do not put the logo on a photograph.

## Colors

[tokens/brand.json](../tokens/brand.json) is the source of all colors.

| Name | Value | Use |
| --- | --- | --- |
| Ribbon | `#102A20` | The second letter in the logo, and buttons |
| First strike | `#3DBB7F` | The first letter in the logo, and accents |
| Link green | `#0B6E45` | Links on light backgrounds |
| Green bar | `#DDF0E0` | The icon background and the link preview |
| Paper | `#FFFFFF` | The link preview, and the logo on dark backgrounds |

Pages use neutral colors for the background, text, borders and code. Green is for the logo, links, accents and buttons only.

| Use | Light theme | Dark theme |
| --- | --- | --- |
| Page background | `#FFFFFF` | `#16181A` |
| Stripes and selected items | `#F2F3F4` | `#222528` |
| Text | `#1A1C1E` | `#E8EAEC` |
| Secondary text | `#565B60` | `#A7ACB1` |
| Border | `#D8DBDE` | `#383C41` |
| Code background | `#1E2023` | `#0D0E10` |
| Code text | `#F1F2F3` | `#E8EAEC` |

Do not use First strike for text on a light background. Its contrast is too low.

## Type

| Font | Weight | Use |
| --- | --- | --- |
| Martian Mono | 800 | The name and the page title |
| Martian Mono | 400, 600 | Code |
| Hanken Grotesk | 700 | Section headings and labels |
| Hanken Grotesk | 400 | Body text |

Use Martian Mono for one heading on each page. In long documents, many headings in this font are difficult to read.

The font files contain Latin characters only. Each font has the SIL Open Font License 1.1. The license files are in [fonts](../fonts).

## Striped paper

`--hh-green-bar-paper` gives the striped background, in the neutral colors of the theme. Use it for a page header or a title area. Do not put it behind body text, code or tables.

## Use the styles in a website

1. Copy the `css` and `fonts` directories to the same parent directory.
2. Link to `css/brand.css`.
3. Use the `--hh-` variables for the colors and the fonts.

The styles follow the light or dark setting of the reader. To select a theme, set `data-theme="light"` or `data-theme="dark"` on the `html` element.

## Build the files

The script builds all files in `css`, `icons`, `logo` and `social`. Do not edit these files.

1. Edit `tokens/brand.json` or `scripts/build_brand.py`.
2. Install the packages: `pip install -r scripts/requirements.txt`
3. Build the files: `python3 scripts/build_brand.py`

The script fails if the contrast between a text color and its background is less than 4.5 to 1.

The CI workflow does the build again and compares the results. On a pull request, it runs only when a source file or a built file changes.
