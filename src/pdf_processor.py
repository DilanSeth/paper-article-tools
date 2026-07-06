"""
PDF processor: size conversion, scaling, and preparation for printing.

The processor now supports two independent modes:

1. process_copy() -- copies the original pages without rescaling. Useful for
   building a merged booklet from A4 source documents.

2. process_scale() -- rescales the source page onto a target page (e.g. A4
   onto B4) keeping the content at the top and on the binding side:
   - recto pages (odd page numbers) are aligned to the left.
   - verso pages (even page numbers) are aligned to the right.
"""

import os
import fitz  # pymupdf
from reportlab.lib.pagesizes import A4, B4
from reportlab.pdfgen import canvas
from io import BytesIO
from typing import Tuple, Optional

from config import (
    TARGET_SIZE, SOURCE_SIZE, CONTENT_SCALE, CONTENT_MARGIN,
    ANNOTATION_MARGIN, BINDING_MARGIN, ADD_PAGE_NUMBERS, TEMP_DIR
)


class PDFProcessor:
    """Processes individual PDFs: size, scale, margins, blank pages."""

    def __init__(self, input_path: str, output_path: str):
        self.input_path = input_path
        self.output_path = output_path
        self.target_width, self.target_height = TARGET_SIZE
        self.source_width, self.source_height = SOURCE_SIZE

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def process_copy(self, doc_index: int = 0, doc_title: str = "",
                     add_page_numbers: bool = ADD_PAGE_NUMBERS,
                     add_blank_for_duplex: bool = False) -> dict:
        """
        Copy the original PDF unchanged and optionally add page numbers
        and/or a trailing blank page so the document length is even.
        """
        info = self._base_info(doc_title)

        try:
            src = fitz.open(self.input_path)
            info['original_pages'] = len(src)

            new_doc = fitz.open()
            new_doc.insert_pdf(src)
            src.close()

            info['processed_pages'] = len(new_doc)

            if add_page_numbers:
                self._add_page_numbers(new_doc, offset=0)

            if add_blank_for_duplex and (len(new_doc) % 2 != 0):
                self._add_blank_page(new_doc)
                info['processed_pages'] = len(new_doc)

            new_doc.save(self.output_path, deflate=True, garbage=4)
            new_doc.close()

            self._print_success(info)

        except Exception as e:
            self._print_error(e, info)

        return info

    def process_scale(self, doc_index: int = 0, doc_title: str = "",
                      add_page_numbers: bool = ADD_PAGE_NUMBERS,
                      add_blank_for_duplex: bool = False,
                      add_annotation_margin: bool = False,
                      booklet_align: bool = True) -> dict:
        """
        Rescale each source page onto the target page size while keeping
        the page top-aligned and on the binding side (left for recto/odd,
        right for verso/even pages).
        """
        info = self._base_info(doc_title)

        try:
            src = fitz.open(self.input_path)
            info['original_pages'] = len(src)

            new_doc = fitz.open()

            for page_num in range(len(src)):
                src_page = src[page_num]
                new_page = new_doc.new_page(width=self.target_width,
                                            height=self.target_height)

                scale, x_offset, y_offset = self._compute_scaled_placement(
                    src_page.rect,
                    page_number=page_num + 1,
                    booklet_align=booklet_align,
                    add_annotation_margin=add_annotation_margin
                )

                dst_rect = fitz.Rect(
                    x_offset,
                    y_offset,
                    x_offset + src_page.rect.width * scale,
                    y_offset + src_page.rect.height * scale
                )

                new_page.show_pdf_page(dst_rect, src, page_num)

            src.close()
            info['processed_pages'] = len(new_doc)

            if add_page_numbers:
                self._add_page_numbers(new_doc, offset=0)

            if add_blank_for_duplex and (len(new_doc) % 2 != 0):
                self._add_blank_page(new_doc)
                info['processed_pages'] = len(new_doc)

            new_doc.save(self.output_path, deflate=True, garbage=4)
            new_doc.close()

            self._print_success(info)

        except Exception as e:
            self._print_error(e, info)

        return info

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _base_info(self, doc_title: str) -> dict:
        return {
            'original_pages': 0,
            'processed_pages': 0,
            'title': doc_title,
            'input': self.input_path,
            'output': self.output_path,
        }

    def _compute_scaled_placement(self, src_rect: fitz.Rect,
                                  page_number: int,
                                  booklet_align: bool,
                                  add_annotation_margin: bool) -> Tuple[float, float, float]:
        """
        Compute scale and top-left coordinates for a source page placed
        onto the target page.
        """
        is_recto = (page_number % 2 == 1)

        annotation_margin = ANNOTATION_MARGIN if add_annotation_margin else 0
        available_width = (self.target_width
                           - BINDING_MARGIN
                           - annotation_margin)
        available_height = self.target_height - (CONTENT_MARGIN * 2)

        scale_w = available_width / src_rect.width
        scale_h = available_height / src_rect.height
        scale = min(scale_w, scale_h) * CONTENT_SCALE

        scaled_width = src_rect.width * scale
        scaled_height = src_rect.height * scale

        if booklet_align:
            if is_recto:
                # Binding is on the left
                x_offset = BINDING_MARGIN
            else:
                # Binding is on the right
                x_offset = self.target_width - BINDING_MARGIN - scaled_width
        else:
            x_offset = (self.target_width - scaled_width) / 2

        y_offset = CONTENT_MARGIN

        return scale, x_offset, y_offset

    def _add_page_numbers(self, doc: fitz.Document, offset: int = 0):
        """Add centered page numbers at the bottom of every page."""
        for i in range(len(doc)):
            page = doc[i]
            text = str(i + 1 + offset)
            text_width = len(text) * 6
            x = (page.rect.width - text_width) / 2
            y = page.rect.height - 25
            page.insert_text(
                fitz.Point(x, y),
                text,
                fontsize=9,
                color=(0.4, 0.4, 0.4),
                fontname="helv"
            )

    def _add_blank_page(self, doc: fitz.Document):
        """Append a blank page with the same size as the previous page."""
        if len(doc) == 0:
            return
        last = doc[-1].rect
        page = doc.new_page(width=last.width, height=last.height)
        text = "[ intentionally left blank for duplex printing ]"
        text_width = len(text) * 4
        x = (page.rect.width - text_width) / 2
        y = page.rect.height / 2
        page.insert_text(
            fitz.Point(x, y),
            text,
            fontsize=8,
            color=(0.8, 0.8, 0.8),
            fontname="helv"
        )

    def _print_success(self, info: dict):
        print(f"  [OK] Processed: {os.path.basename(self.input_path)}")
        print(f"       Pages: {info['original_pages']} -> {info['processed_pages']}")

    def _print_error(self, error: Exception, info: dict):
        print(f"  [ERROR] Failed to process {self.input_path}: {error}")
        info['error'] = str(error)


# ----------------------------------------------------------------------
# Cover and table of contents helpers
# ----------------------------------------------------------------------
def _page_size_to_reportlab(size: Tuple[float, float]):
    """Return the closest reportlab page size constant."""
    if abs(size[0] - 595) < 10 and abs(size[1] - 842) < 10:
        return A4
    if abs(size[0] - 709) < 10 and abs(size[1] - 1001) < 10:
        return B4
    if abs(size[0] - 729) < 10 and abs(size[1] - 1032) < 10:
        return B4
    return size


def create_toc_page(documents_info: list,
                    page_size: Tuple[float, float] = A4,
                    start_pages: Optional[list] = None) -> str:
    """
    Create a table-of-contents PDF.

    If ``start_pages`` is provided, each entry shows the real page number
    where the document begins in the merged output; otherwise the original
    page count is shown.
    """
    toc_path = os.path.join(TEMP_DIR, "_toc.pdf")
    rl_size = _page_size_to_reportlab(page_size)

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=rl_size)
    width, height = rl_size

    margin_x = 72
    margin_y = 72
    y = height - margin_y

    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin_x, y, "Table of Contents")
    y -= 30

    c.setStrokeColorRGB(0.3, 0.3, 0.3)
    c.line(margin_x, y, width - margin_x, y)
    y -= 25

    c.setFont("Helvetica", 10)

    for i, info in enumerate(documents_info, 1):
        if y < margin_y + 50:
            c.showPage()
            y = height - margin_y

        c.setFont("Helvetica-Bold", 10)
        c.drawString(margin_x, y, f"[{i}]")

        c.setFont("Helvetica", 10)
        title = info.get('title') or 'Untitled'
        if len(title) > 60:
            title = title[:57] + "..."
        c.drawString(margin_x + 30, y, title)

        c.setFont("Helvetica-Oblique", 9)
        if start_pages is not None:
            pages_text = f"p. {start_pages[i - 1]}"
        else:
            pages_text = f"{info.get('original_pages', '?')} pp."
        c.drawRightString(width - margin_x, y, pages_text)

        y -= 14
        author = info.get('authors') or 'Unknown author'
        if len(author) > 55:
            author = author[:52] + "..."
        c.setFont("Helvetica-Oblique", 8)
        c.setFillColorRGB(0.4, 0.4, 0.4)
        c.drawString(margin_x + 30, y, author)
        c.setFillColorRGB(0, 0, 0)

        y -= 18

    c.setFont("Helvetica-Oblique", 8)
    c.setFillColorRGB(0.5, 0.5, 0.5)
    c.drawCentredString(width / 2, 40,
                        f"Total: {len(documents_info)} documents")

    c.save()

    with open(toc_path, 'wb') as f:
        f.write(buffer.getvalue())

    return toc_path


def create_cover_page(title: str = "Compiled Documents",
                      subtitle: str = "",
                      page_size: Tuple[float, float] = A4) -> str:
    """Create a cover page PDF."""
    cover_path = os.path.join(TEMP_DIR, "_cover.pdf")
    rl_size = _page_size_to_reportlab(page_size)

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=rl_size)
    width, height = rl_size

    y_center = height / 2

    c.setFont("Helvetica-Bold", 24)
    c.drawCentredString(width / 2, y_center + 40, title)

    if subtitle:
        c.setFont("Helvetica", 14)
        c.setFillColorRGB(0.4, 0.4, 0.4)
        c.drawCentredString(width / 2, y_center, subtitle)

    from datetime import datetime
    c.setFont("Helvetica-Oblique", 10)
    c.setFillColorRGB(0.5, 0.5, 0.5)
    date_str = datetime.now().strftime("%B %d, %Y")
    c.drawCentredString(width / 2, y_center - 40, date_str)

    c.setFont("Helvetica", 9)
    c.setFillColorRGB(0.6, 0.6, 0.6)
    c.drawCentredString(width / 2, 100,
                        "Print double-sided (duplex) for booklet binding")

    c.save()

    with open(cover_path, 'wb') as f:
        f.write(buffer.getvalue())

    return cover_path
