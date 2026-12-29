"""User-facing message constants shared across modules.

Lives outside the processor packages on purpose: these strings are needed by
call sites that may not be able to import the processor at all (a guarded
optional dependency), so the single source of truth must never be behind a
`try: import`.
"""

#: Every "docling was asked for but is not installed" failure. Names the
#: install command *and* the escape hatch, per the missing-dependency
#: rule in decisions/D-008-formats-native-and-light.md.
DOCLING_MISSING_MESSAGE = (
    "Docling not installed. Install with: pip install content-core[docling] "
    "or use CCORE_DOCUMENT_ENGINE=simple to skip docling."
)

#: Docling found no text and had no OCR engine to look for it with.
OCR_ENGINE_MISSING_MESSAGE = (
    "Docling found no text in {source}, and no OCR engine to check whether it is "
    'a scan. Install one with: pip install "docling[rapidocr]" or run OCR on the '
    "file first. To accept a document without text, turn docling_ocr off "
    "(CCORE_DOCLING_OCR=false)."
)
