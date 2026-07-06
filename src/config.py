"""
Configuration for the academic PDF processor.
"""

import os

# === Page sizes in points (1 pt = 1/72 inch) ===
# A4 = 595 x 842 pt
# B4 ISO = 709 x 1001 pt
# B4 JIS = 729 x 1032 pt
PAGE_SIZES = {
    'A4': (595, 842),
    'B4_ISO': (709, 1001),
    'B4_JIS': (729, 1032),
    'LETTER': (612, 792),
}

# Default target page size for scaled output
TARGET_SIZE = PAGE_SIZES['B4_ISO']
SOURCE_SIZE = PAGE_SIZES['A4']

# === Margins ===
# Right-side extra margin for handwritten notes (points)
ANNOTATION_MARGIN = 80  # ~2.8 cm

# Standard content margin
CONTENT_MARGIN = 50

# Gutter/binding margin
BINDING_MARGIN = 50

# === Processing options ===
# Additional scale factor applied after fitting the source page into the target
CONTENT_SCALE = 0.88

# Insert a blank page when a document has an odd page count so the next
# document starts on the front (recto / odd-numbered) face of a sheet
ADD_BLANK_FOR_DUPLEX = True

# Generate a table of contents at the beginning of the merged document
GENERATE_TOC = True

# Add global page numbers in the merged document footer
ADD_GLOBAL_PAGE_NUMBERS = True

# Add document-level page numbers in individually processed files
ADD_PAGE_NUMBERS = True

# Date format used for renaming
DATE_FORMAT = "%Y-%m"

# === Task selection ===
# These are overridden by CLI arguments. They define the default behaviour.
TASK_RENAME = True
TASK_MERGE = True
TASK_SCALE = False

# === Directories ===
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR = os.path.join(BASE_DIR, "input")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
TEMP_DIR = os.path.join(BASE_DIR, ".temp")

# Create directories if they do not exist
for d in [INPUT_DIR, OUTPUT_DIR, TEMP_DIR]:
    os.makedirs(d, exist_ok=True)
