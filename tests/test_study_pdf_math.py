"""Regression tests for the download renderer, not only browser KaTeX."""
import fitz

from app.services.study_pdf import make_study_pdf


def _pdf(answer):
    return fitz.open(stream=make_study_pdf([
        {"role": "user", "content": "Explain mathematics"},
        {"role": "assistant", "content": answer},
    ]), filetype="pdf")


def test_pdf_math_delimiters_and_multiline_matrices():
    answer = r"""The fraction \(\frac{1}{2}\) equals 0.5.
$$\int_0^3 2x\,dx=9$$
\[
\begin{pmatrix}1&2\\
3&4\end{pmatrix}
\]
Probability $P(A)=\frac{1}{6}$.
"""
    with _pdf(answer) as doc:
        page = doc[0]
        assert len(doc) == 1
        images = page.get_image_info(xrefs=True)
        assert len(images) == 4
        assert all(page.rect.contains(fitz.Rect(img["bbox"])) for img in images)
        for img in images:
            pix = page.get_pixmap(clip=fitz.Rect(img["bbox"]), matrix=fitz.Matrix(3, 3))
            # Check that the rendered equation actually contains dark glyphs.
            assert min(pix.samples) < 100
        text = page.get_text()
        assert "equals 0.5" in text and "Probability" in text
        assert r"\frac" not in text and r"\begin" not in text


def test_pdf_keeps_code_and_unrenderable_math():
    answer = 'Literal `$x^2$`\n```python\nprint("$y^2$")\n```\n' + r"\(\frac{1\)"
    with _pdf(answer) as doc:
        text = doc[0].get_text()
        assert "$x^2$" in text and '$y^2$' in text
        assert r"\frac{1" in text
        assert not doc[0].get_images()


def test_pdf_repeated_math_and_pagination_preserves_text():
    with _pdf(("An equation: $x^2=4$.\n" * 140) + "Final answer: x = 2 or -2.") as doc:
        assert len(doc) > 1
        assert sum(len(p.get_image_info()) for p in doc) == 140
        assert "Final answer" in doc[-1].get_text()
