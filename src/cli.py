#!/usr/bin/env python3
"""
Command-line interface for the modular PDF academic processor.

Supported tasks:
    rename  -- extract metadata and rename PDFs without changing page count.
    merge   -- merge original/renamed PDFs into a booklet-ready document.
    scale   -- rescale A4 pages onto B4 with binding-side alignment.
    all     -- run rename + merge on the original A4 pages.

Usage:
    python src/main.py [task] [input] [output]
    python src/main.py --task rename [input] [output]
    python src/main.py --task merge  [input] [output]
    python src/main.py --task scale  [input] [output]
"""

import os
import sys
import glob
import shutil
import argparse
from datetime import datetime
from typing import List, Dict

from config import (
    INPUT_DIR, OUTPUT_DIR, TEMP_DIR,
    SOURCE_SIZE, TARGET_SIZE,
    ADD_BLANK_FOR_DUPLEX, ADD_GLOBAL_PAGE_NUMBERS
)
from metadata_extractor import MetadataExtractor
from pdf_processor import PDFProcessor
from pdf_merger import PDFMerger


def find_pdf_files(directory: str) -> List[str]:
    """Find all PDF files in the directory and its first-level subdirectories."""
    patterns = [
        os.path.join(directory, "*.pdf"),
        os.path.join(directory, "*.PDF"),
    ]
    files = []
    for pattern in patterns:
        files.extend(glob.glob(pattern))

    subdirs = [d for d in glob.glob(os.path.join(directory, "*"))
               if os.path.isdir(d)]
    for subdir in subdirs:
        for pattern in [os.path.join(subdir, "*.pdf"),
                        os.path.join(subdir, "*.PDF")]:
            files.extend(glob.glob(pattern))

    return sorted(list(set(files)))


def ensure_output_dir(path: str) -> str:
    """Create the output directory if it does not exist."""
    os.makedirs(path, exist_ok=True)
    return path


def _print_banner(input_dir: str, output_dir: str, task: str):
    print("=" * 60)
    print("  PDF ACADEMIC PROCESSOR")
    print(f"  Task: {task.upper()}")
    print("=" * 60)
    print(f"Input:  {input_dir}")
    print(f"Output: {output_dir}")
    print("-" * 60)


def task_rename(args) -> List[Dict]:
    """Rename PDFs based on extracted metadata."""
    pdf_files = find_pdf_files(args.input)
    if not pdf_files:
        print(f"[WARNING] No PDF files found in: {args.input}")
        return []

    _print_banner(args.input, args.output, "rename")
    print(f"\nFound {len(pdf_files)} PDF file(s)")

    documents_info = []
    for i, pdf_path in enumerate(pdf_files, 1):
        try:
            extractor = MetadataExtractor(pdf_path)
            info = extractor.rename(args.output, index=i)
            documents_info.append(info)
            print(f"  [{i}] {os.path.basename(pdf_path)}")
            print(f"       -> {info['filename']}")
        except Exception as e:
            print(f"[ERROR] Failed to rename {pdf_path}: {e}")

    return documents_info


def _collect_documents(args) -> List[Dict]:
    """Find input PDFs and extract metadata for merging or scaling."""
    pdf_files = find_pdf_files(args.input)
    if not pdf_files:
        print(f"[WARNING] No PDF files found in: {args.input}")
        return []

    documents_info = []
    for i, pdf_path in enumerate(pdf_files, 1):
        try:
            extractor = MetadataExtractor(pdf_path)
            metadata = extractor.extract_all()
            documents_info.append({
                'index': i,
                'original_path': pdf_path,
                'processed_path': pdf_path,
                'filename': os.path.basename(pdf_path),
                **metadata
            })
        except Exception as e:
            print(f"[ERROR] Failed to read metadata from {pdf_path}: {e}")

    return documents_info


def task_merge(args) -> Dict:
    """Merge PDFs into a booklet-ready document."""
    documents_info = _collect_documents(args)
    if not documents_info:
        return {}

    _print_banner(args.input, args.output, "merge")
    print(f"\nFound {len(documents_info)} PDF file(s)")

    # Optionally copy/rename first so the merged file uses clean names
    if args.rename_first:
        renamed = []
        for info in documents_info:
            try:
                extractor = MetadataExtractor(info['original_path'])
                renamed_info = extractor.rename(args.output)
                renamed_info['original_pages'] = info.get('original_pages', 0)
                renamed.append(renamed_info)
            except Exception as e:
                print(f"[WARNING] Could not rename {info['original_path']}: {e}")
                renamed.append(info)
        documents_info = renamed

    pdf_files = [d.get('processed_path') or d.get('renamed_path')
                 for d in documents_info]

    output_pdf = os.path.join(args.output, "00_ALL_COMPILED.pdf")
    merger = PDFMerger(output_pdf)
    merge_result = merger.merge(
        pdf_files,
        documents_info,
        page_size=SOURCE_SIZE,
        add_cover=not args.no_cover,
        add_toc=not args.no_toc,
        add_page_numbers=not args.no_page_numbers,
        booklet_mode=not args.no_booklet
    )

    print("\n[+] Generating print guide...")
    merger.generate_print_guide(merge_result)

    _print_summary(merge_result, args.output, task="merge")
    return merge_result


def task_scale(args) -> List[Dict]:
    """Scale A4 PDFs onto B4 with binding-side alignment."""
    documents_info = _collect_documents(args)
    if not documents_info:
        return []

    _print_banner(args.input, args.output, "scale")
    print(f"\nFound {len(documents_info)} PDF file(s)")

    scaled_files = []
    for info in documents_info:
        pdf_path = info['original_path']
        output_path = os.path.join(
            args.output,
            f"scaled_{os.path.basename(pdf_path)}"
        )
        try:
            processor = PDFProcessor(pdf_path, output_path)
            process_info = processor.process_scale(
                doc_index=info['index'],
                doc_title=info.get('title', ''),
                add_page_numbers=not args.no_page_numbers,
                add_blank_for_duplex=not args.no_booklet,
                add_annotation_margin=args.annotation_margin,
                booklet_align=True
            )
            info.update(process_info)
            info['processed_path'] = output_path
            scaled_files.append(info)
        except Exception as e:
            print(f"[ERROR] Failed to scale {pdf_path}: {e}")

    # Optionally merge the scaled files
    if args.merge_scaled:
        print("\n" + "=" * 60)
        print("MERGING SCALED DOCUMENTS")
        print("=" * 60)
        output_pdf = os.path.join(args.output, "00_ALL_COMPILED_SCALED.pdf")
        merger = PDFMerger(output_pdf)
        merge_result = merger.merge(
            [d['processed_path'] for d in scaled_files],
            scaled_files,
            page_size=TARGET_SIZE,
            add_cover=not args.no_cover,
            add_toc=not args.no_toc,
            add_page_numbers=not args.no_page_numbers,
            booklet_mode=not args.no_booklet
        )
        merger.generate_print_guide(merge_result)
        _print_summary(merge_result, args.output, task="scale")

    return scaled_files


def task_all(args) -> Dict:
    """Default full workflow: rename + merge original A4 pages."""
    args.rename_first = True
    return task_merge(args)


def _print_summary(merge_result: Dict, output_dir: str, task: str):
    print("\n" + "=" * 60)
    print("PROCESSING COMPLETE")
    print("=" * 60)
    print(f"\nOutput directory: {output_dir}")
    print("\nFiles generated:")
    if task in ("merge", "all"):
        print(f"  - Merged PDF: {merge_result.get('output', '')}")
        print(f"  - Print Guide: "
              f"{merge_result.get('output', '').replace('.pdf', '_PRINT_GUIDE.txt')}")
    print(f"\nSummary:")
    print(f"  Total documents: {merge_result.get('documents', 0)}")
    print(f"  Total pages: {merge_result.get('total_pages', 0)}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Modular PDF academic processor."
    )
    parser.add_argument(
        "task",
        nargs="?",
        choices=["rename", "merge", "scale", "all"],
        default="all",
        help="Task to run (default: all)."
    )
    parser.add_argument(
        "input",
        nargs="?",
        default=INPUT_DIR,
        help="Input directory containing PDF files."
    )
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Output directory. Defaults to output/compiled_YYYYMMDD_HHMM."
    )
    parser.add_argument(
        "--no-cover",
        action="store_true",
        help="Omit the cover page in the merged document."
    )
    parser.add_argument(
        "--no-toc",
        action="store_true",
        help="Omit the table of contents."
    )
    parser.add_argument(
        "--no-page-numbers",
        action="store_true",
        help="Omit global page numbers in the merged document."
    )
    parser.add_argument(
        "--no-booklet",
        action="store_true",
        help="Do not force every document to start on an odd page."
    )
    parser.add_argument(
        "--rename-first",
        action="store_true",
        help="Rename files before merging."
    )
    parser.add_argument(
        "--merge-scaled",
        action="store_true",
        help="After scaling, merge the scaled files into one PDF."
    )
    parser.add_argument(
        "--annotation-margin",
        action="store_true",
        help="Reserve an annotation margin on the outer side when scaling."
    )

    args = parser.parse_args(argv)

    args.input = os.path.abspath(args.input)
    if args.output is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        args.output = os.path.join(OUTPUT_DIR, f"compiled_{timestamp}")
    args.output = os.path.abspath(args.output)

    ensure_output_dir(args.output)
    os.makedirs(TEMP_DIR, exist_ok=True)

    return args


def run(argv=None):
    args = parse_args(argv)

    if not os.path.exists(args.input):
        print(f"[ERROR] Input directory not found: {args.input}")
        print("\nUsage:")
        print("  python src/main.py [task] [input_directory] [output_directory]")
        print("\nExamples:")
        print("  python src/main.py rename ~/papers ~/renamed")
        print("  python src/main.py merge  ~/papers ~/merged")
        print("  python src/main.py scale  ~/papers ~/scaled")
        sys.exit(1)

    try:
        if args.task == "rename":
            task_rename(args)
        elif args.task == "merge":
            task_merge(args)
        elif args.task == "scale":
            task_scale(args)
        else:
            task_all(args)
    finally:
        shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    run()
