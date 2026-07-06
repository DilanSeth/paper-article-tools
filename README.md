# PDF Academic Processor

A Python tool for processing academic papers and preparing them for printed review. It can rename files from metadata, merge documents into a booklet-ready PDF, and rescale A4 pages onto B4 with binding-side alignment.

---

## Main Features

| Feature | Description |
|---|---|
| **Metadata extraction** | Detects title, author(s), and year from PDF metadata or content |
| **Smart renaming** | Renames files to `Author - (Year) - Title.pdf` without changing page count |
| **Booklet merge** | Merges original A4 PDFs so every document starts on the front (recto) face of a sheet |
| **B4 rescaling** | Scales A4 pages proportionally onto B4, top-aligned and on the binding side |
| **Cover page** | Generates a professional cover page |
| **Table of contents** | Lists all documents with their real start pages |
| **Page numbers** | Adds global page numbers in the merged document footer |
| **Blank-page padding** | Inserts blank pages automatically when needed for double-sided printing |
| **Print guide** | Generates a plain-text file with printing instructions |

---

## Requirements

```bash
pip install -r requirements.txt
```

**Dependencies:**
- `pymupdf` (fitz) — advanced PDF manipulation
- `pdfplumber` — text extraction for metadata
- `reportlab` — cover and table-of-contents generation
- `PyPDF2` — listed in requirements but currently unused

---

## Quick Start

### 1. Place PDFs
Copy your papers into `input/` or use your own directory.

### 2. Run the default workflow
```bash
cd pdf-processor
python src/main.py
```

The default task (`all`) extracts metadata, renames the PDFs, and merges them into a booklet-ready A4 document.

### 3. Run individual tasks

```bash
# Rename only (no page count change)
python src/main.py rename [input_dir] [output_dir]

# Merge original A4 pages into a booklet-ready document
python src/main.py merge [input_dir] [output_dir]

# Rescale A4 pages onto B4 (individual files)
python src/main.py scale [input_dir] [output_dir]

# Rescale and also merge the scaled files
python src/main.py scale [input_dir] [output_dir] --merge-scaled
```

### 4. Results
The output directory contains:
- `00_ALL_COMPILED.pdf` — final merged document
- `00_ALL_COMPILED_PRINT_GUIDE.txt` — printing instructions
- Renamed individual PDFs (when using `rename` or `all`)
- `scaled_*.pdf` files (when using `scale`)

---

## Project Structure

```
pdf-processor/
├── README.md
├── requirements.txt
├── input/                    # Default input directory
├── output/                   # Default output directory
├── src/
│   ├── config.py             # Configuration constants
│   ├── cli.py                # Command-line parser and task dispatcher
│   ├── main.py               # Entry point
│   ├── metadata_extractor.py # Metadata extraction and renaming
│   ├── pdf_processor.py      # Copy / scale / cover / TOC helpers
│   └── pdf_merger.py         # Booklet merge with recto-verso control
```

---

## Configuration

Edit `src/config.py` to customize defaults:

```python
# Target page size for scaled output
TARGET_SIZE = PAGE_SIZES['B4_ISO']  # or B4_JIS

# Source page size assumed for merge/booklet calculations
SOURCE_SIZE = PAGE_SIZES['A4']

# Margins (points)
ANNOTATION_MARGIN = 80   # outer-side margin for notes
CONTENT_MARGIN = 50
BINDING_MARGIN = 50      # gutter / binding-side margin

# Additional content scale factor
CONTENT_SCALE = 0.88

# Default task flags
TASK_RENAME = True
TASK_MERGE = True
TASK_SCALE = False
```

---

## Booklet Pagination Rules

When merging with booklet mode enabled (default):

1. The cover is page 1.
2. The table of contents is padded to an **odd** number of pages so the first document starts on an odd (front/recto) page.
3. Each document is padded with a blank page if it has an odd number of pages, ensuring the next document also starts on a front face.
4. Cover and TOC are excluded from binding-side alignment when scaling; content documents follow recto/verso placement.

---

## Printing Tips

1. **Double-sided**: Use "Long-edge binding" so pages align correctly.
2. **Scale**: Print at 100% (actual size).
3. **Test first**: Print the first few pages to verify margins and alignment.
4. **Recommended paper weight**: 80–90 gsm for double-sided printing.

---

## License

Free for academic use.
