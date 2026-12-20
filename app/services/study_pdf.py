"""Create a downloadable, selectable-text study PDF from an AI conversation."""
import html
import io
import re
import uuid

import fitz
import ziamath

# MuPDF supports SVG paths but not the SVG2 symbol references used by default.
ziamath.config.svg2 = False

_MATH_OR_CODE = re.compile(
    r"(?P<fence>^[ \t]*```[^\n]*(?:\n|$).*?(?:^[ \t]*```[^\n]*(?:\n|$)|\Z))"
    r"|(?P<code>`[^`\n]+`)"
    r"|(?P<display>\$\$(?P<dollar_block>.+?)\$\$|\\\[(?P<bracket_block>.+?)\\\])"
    r"|(?P<inline>\\\((?P<paren>[^\n]+?)\\\)|(?<![\\$])\$(?![\s$])(?P<dollar>[^$\n]+?)(?<![\s\\])\$(?!\$))",
    re.MULTILINE | re.DOTALL,
)


class _MathImages:
    """Per-document math assets; preserve source if a formula cannot be rendered."""

    def __init__(self):
        self.archive = fitz.Archive()
        self.cache = {}
        self.prefix = "MATH" + uuid.uuid4().hex + "TOKEN"
        self.replacements = {}

    def _image(self, formula: str, display: bool) -> str | None:
        key = (formula, display)
        if key in self.cache:
            return self.cache[key]
        if len(formula) > 1200 or len(self.cache) >= 120:
            return None
        # Avoid deeply nested or excessively large formulas on the PDF worker.
        if formula.count("{") > 180 or formula.count(r"\\") > 40:
            return None
        self.cache[key] = None
        try:
            equation = ziamath.Math.fromlatex(
                formula, size=14 if display else 11, color="#1e2540",
                inline=not display,
            )
            if any(node.tag == "mi" and re.match(r"^\\[A-Za-z]+", node.text or "")
                   for node in equation.mathml.iter()):
                return None
            svg = equation.svg()
            with fitz.open(stream=svg.encode(), filetype="svg") as doc:
                page = doc[0]
                width, height = page.rect.width, page.rect.height
                if width <= 0 or height <= 0 or width > 4000 or height > 1500:
                    return None
                scale = min(1, 450 / width, 380 / height)
                if scale < 0.45:
                    return None
                png = page.get_pixmap(matrix=fitz.Matrix(3 * scale, 3 * scale), alpha=True)
                name = f"math-{len(self.cache)}.png"
                self.archive.add(png.tobytes("png"), name)
            result = (
                f'<img src="{name}" width="{width * scale:.2f}" '
                f'height="{height * scale:.2f}" alt="{html.escape(formula, quote=True)}"/>'
            )
            self.cache[key] = result
            return result
        except Exception:
            # Never lose the original answer because of unsupported model LaTeX.
            return None

    def protect(self, value: str) -> str:
        def replace(match):
            if match["fence"] or match["code"]:
                return match[0]
            display = match["display"] is not None
            formula = next(match[k] for k in ("dollar_block", "bracket_block", "paren", "dollar")
                           if match[k] is not None).strip()
            image = self._image(formula, display)
            if image is None:
                return match[0]
            token = f"{self.prefix}{len(self.replacements)}END"
            self.replacements[token] = image
            return f"\n\n{token}\n\n" if display else token

        return _MATH_OR_CODE.sub(replace, value)

    def restore(self, markup: str) -> str:
        return re.sub(self.prefix + r"\d+END", lambda m: self.replacements[m[0]], markup)


def _inline(value: str) -> str:
    value = html.escape(value)
    value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
    return value


def _markdown(value: str) -> str:
    """Small, safe Markdown subset. Never interpret raw AI HTML or fetch assets."""
    lines = value.splitlines()
    out = []
    i = 0
    code = False
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.strip().startswith("```"):
            out.append("</pre>" if code else "<pre>")
            code = not code
            continue
        if code:
            out.append(html.escape(line) + "\n")
            continue
        if not line.strip():
            continue
        if re.fullmatch(r"\s*[-*_]{3,}\s*", line):
            out.append("<hr/>")
            continue
        heading = re.match(r"^\s*(#{1,6})\s+(.+)$", line)
        if heading:
            tag = "h3" if len(heading[1]) <= 2 else "h4"
            out.append(f"<{tag}>{_inline(heading[2])}</{tag}>")
            continue
        if line.strip().startswith("|") and i < len(lines) and re.fullmatch(r"[|:\-\s]+", lines[i]):
            rows = [line]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append("<table>")
            for n, row in enumerate(rows):
                tag = "th" if n == 0 else "td"
                cells = row.strip().strip("|").split("|")
                out.append("<tr>" + "".join(f"<{tag}>{_inline(cell.strip())}</{tag}>" for cell in cells) + "</tr>")
            out.append("</table>")
            continue
        bullet = re.match(r"^\s*(?:[-*+]\s+|(\d+[.)])\s+)(.+)$", line)
        if bullet:
            marker = bullet[1] or "•"
            out.append(f'<p class="bullet">{marker} {_inline(bullet[2])}</p>')
        else:
            out.append(f"<p>{_inline(line)}</p>")
    if code:
        out.append("</pre>")
    return "\n".join(out)


def make_study_pdf(messages: list[dict]) -> bytes:
    """Render an A4 study document, with bounded pagination and no remote assets."""
    sections = ["<h1>SmartPYQ Study Notes</h1>",
                "<p class='notice'>AI-generated study material · Not teacher-verified</p>"]
    math = _MathImages()
    for item in messages:
        label = "Question" if item["role"] == "user" else "AI-generated answer"
        sections.append(f"<h2>{label}</h2>")
        sections.append(math.restore(_markdown(math.protect(item["content"]))))
    css = """
    body { font-family: sans-serif; font-size: 10.5pt; color: #1e2540; line-height: 1.35; }
    h1 { font-size: 26pt; color: #5731b5; margin: 0 0 8pt; }
    h2 { font-size: 16pt; color: #5731b5; margin: 16pt 0 6pt; border-bottom: 1px solid #ded5f6; }
    h3 { font-size: 13pt; color: #241946; margin: 12pt 0 5pt; }
    h4 { font-size: 11pt; color: #3c2873; margin: 8pt 0 4pt; }
    p { margin: 0 0 6pt; } .notice { color: #555b73; font-size: 9pt; }
    .bullet { margin-left: 12pt; } pre { font-family: monospace; font-size: 9pt; background: #f3f0fa; padding: 6pt; white-space: pre-wrap; }
    code { font-family: monospace; font-size: 9pt; }
    table { width: 100%; border-collapse: collapse; margin: 8pt 0; font-size: 9pt; }
    th { background-color: #e8e0fb; color: #302062; } th, td { border: 1px solid #d6d1e4; padding: 4pt; }
    hr { border-bottom: 1px solid #ded5f6; }
    """
    story = fitz.Story(html="<html><body>" + "\n".join(sections) + "</body></html>", user_css=css, archive=math.archive)
    output = io.BytesIO()
    writer = fitz.DocumentWriter(output)
    page_rect = fitz.paper_rect("a4")
    content_rect = fitz.Rect(44, 42, page_rect.width - 44, page_rect.height - 46)
    more = True
    for _ in range(45):
        device = writer.begin_page(page_rect)
        more, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
        if not more:
            break
    writer.close()
    if more:
        raise ValueError("Study notes exceed 45 pages; download fewer answers at a time.")
    with fitz.open(stream=output.getvalue(), filetype="pdf") as doc:
        for i, page in enumerate(doc, start=1):
            page.insert_text((44, page.rect.height - 22), "SmartPYQ | AI-generated study notes", fontsize=8, color=(0.32, 0.24, 0.53))
            page.insert_text((page.rect.width - 64, page.rect.height - 22), f"{i}/{len(doc)}", fontsize=8, color=(0.32, 0.24, 0.53))
        doc.set_metadata({"title": "SmartPYQ Study Notes", "author": "SmartPYQ"})
        return doc.tobytes(garbage=4, deflate=True)
