"""
PDF merger with booklet (recto-verso) pagination support.

The merger guarantees that:
- Cover + table of contents consume an even number of pages, so the first
  merged document starts on an odd (front / recto) page.
- Every document starts on an odd page; blank pages are appended when needed.
"""

import os
import fitz  # pymupdf
from typing import List, Dict

from config import TEMP_DIR, ADD_GLOBAL_PAGE_NUMBERS
from pdf_processor import create_toc_page, create_cover_page


class PDFMerger:
    """Merges multiple processed PDFs into a single booklet-ready document."""

    def __init__(self, output_path: str):
        self.output_path = output_path
        self.documents_info = []

    def merge(self, pdf_files: List[str], documents_info: List[Dict],
              page_size: tuple = (595, 842),
              add_cover: bool = True,
              add_toc: bool = True,
              add_page_numbers: bool = ADD_GLOBAL_PAGE_NUMBERS,
              booklet_mode: bool = True) -> Dict:
        """
        Merge a list of PDFs into one document.

        Args:
            pdf_files: Paths to the already-processed PDFs.
            documents_info: Metadata for each document.
            page_size: Page size of the merged output (width, height).
            add_cover: Include a generated cover page.
            add_toc: Include a table of contents.
            add_page_numbers: Add global page numbers at the bottom.
            booklet_mode: Force every document to start on an odd page.
        """
        result = {
            'output': self.output_path,
            'total_pages': 0,
            'documents': len(pdf_files),
            'sections': []
        }

        # First pass: determine the size of the table of contents so we can
        # compute real start pages for each document.
        if add_toc:
            provisional_toc_path = create_toc_page(documents_info,
                                                   page_size=page_size)
            toc_doc = fitz.open(provisional_toc_path)
            toc_page_count = len(toc_doc)
            toc_doc.close()

            # TOC must have an odd number of pages so that
            # cover (1) + TOC (odd) = even and the first document starts odd.
            if toc_page_count % 2 == 0:
                toc_page_count += 1
        else:
            toc_page_count = 0

        cover_page_count = 1 if add_cover else 0
        prefix_pages = cover_page_count + toc_page_count

        # Compute expected start page of each document
        start_pages = []
        current_page = prefix_pages + 1
        for pdf_path in pdf_files:
            start_pages.append(current_page)
            with fitz.open(pdf_path) as doc:
                doc_len = len(doc)
            current_page += doc_len
            if booklet_mode and doc_len % 2 != 0:
                current_page += 1

        # Build the final document
        final_doc = fitz.open()

        # 1. Cover
        if add_cover:
            print("[+] Generating cover page...")
            cover_path = create_cover_page(
                title="Compiled Academic Papers",
                subtitle=f"{len(pdf_files)} documents",
                page_size=page_size
            )
            with fitz.open(cover_path) as cover_doc:
                final_doc.insert_pdf(cover_doc)
            result['sections'].append(('Cover', 1))

        # 2. Table of contents with actual start pages
        if add_toc:
            print("[+] Generating table of contents...")
            toc_path = create_toc_page(documents_info,
                                       page_size=page_size,
                                       start_pages=start_pages)
            with fitz.open(toc_path) as toc_doc:
                final_doc.insert_pdf(toc_doc)
                actual_toc_pages = len(toc_doc)
            # Pad TOC to odd page count if needed so cover + TOC is even
            if booklet_mode and actual_toc_pages % 2 == 0:
                self._add_blank_page(final_doc)
                actual_toc_pages += 1
            result['sections'].append(('Table of Contents', actual_toc_pages))

        # 3. Individual documents
        print(f"[+] Merging {len(pdf_files)} documents...")
        for i, (pdf_path, info) in enumerate(zip(pdf_files, documents_info), 1):
            try:
                doc = fitz.open(pdf_path)
                start_page = len(final_doc)
                final_doc.insert_pdf(doc)
                doc.close()

                end_page = len(final_doc)
                page_count = end_page - start_page

                title = info.get('title') or 'Untitled'
                result['sections'].append(
                    (f"[{i}] {title[:40]}", page_count)
                )

                print(f"  [{i}] {title[:50]}: "
                      f"{page_count} pages")

                # Append blank page if document length is odd and we need
                # the next document to start on an odd page.
                if booklet_mode and page_count % 2 != 0 and i < len(pdf_files):
                    self._add_blank_page(final_doc)

            except Exception as e:
                print(f"  [!] Error merging {pdf_path}: {e}")

        # 4. Global page numbers (skip cover if present)
        if add_page_numbers:
            start_numbering = 1 if add_cover else 0
            self._add_page_numbers(final_doc, skip_first=add_cover,
                                   start_at=1)

        result['total_pages'] = len(final_doc)
        final_doc.save(self.output_path, deflate=True, garbage=4)
        final_doc.close()

        print(f"\n[OK] Final document: {self.output_path}")
        print(f"     Total pages: {result['total_pages']}")

        return result

    def _add_blank_page(self, doc: fitz.Document):
        """Append a blank page matching the current page size."""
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

    def _add_page_numbers(self, doc: fitz.Document, skip_first: bool = False,
                          start_at: int = 1):
        """Add centered page numbers at the bottom of each page."""
        for i in range(len(doc)):
            if skip_first and i == 0:
                continue
            page = doc[i]
            text = str(start_at + i - (1 if skip_first else 0))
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

    def generate_print_guide(self, result: Dict) -> str:
        """Generate a plain-text printing guide."""
        guide_lines = [
            "=" * 60,
            "PRINTING GUIDE",
            "=" * 60,
            "",
            f"Output file: {result['output']}",
            f"Total pages: {result['total_pages']}",
            f"Documents: {result['documents']}",
            "",
            "RECOMMENDED PRINT SETTINGS:",
            "  - Duplex: Long-edge binding (double-sided)",
            "  - Orientation: Portrait",
            "  - Scale: 100% (actual size)",
            "",
            "DOCUMENT STRUCTURE:",
        ]

        for section_name, pages in result['sections']:
            guide_lines.append(f"  - {section_name}: {pages} pages")

        guide_lines.extend([
            "",
            "BOOKLET NOTES:",
            "  - Every document starts on the front (recto) face of a sheet.",
            "  - Blank pages are inserted automatically when needed.",
            "",
            "TIP: Print a test page first to verify margins!",
            "=" * 60,
        ])

        guide = '\n'.join(guide_lines)

        guide_path = self.output_path.replace('.pdf', '_PRINT_GUIDE.txt')
        with open(guide_path, 'w') as f:
            f.write(guide)

        return guide
