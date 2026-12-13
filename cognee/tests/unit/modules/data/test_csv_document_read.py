"""CsvDocument.read must not drop or invent CSV cells.

The reader used ``csv.DictReader``, which keys each row by header name:
a repeated header overwrote the earlier column, a short row rendered its
missing cells as the literal text ``None``, and a long row rendered its
extra cells as ``None: ['...']``. A UTF-8 BOM (what Excel writes) also
stuck to the first header name.
"""

import asyncio
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace


async def _rows(content: bytes) -> list[str]:
    from cognee.modules.data.processing.document_types.CsvDocument import CsvDocument

    path = Path(tempfile.mkdtemp(prefix="cognee_csv_probe_")) / "doc.csv"
    path.write_bytes(content)

    document = CsvDocument(
        id=uuid.uuid4(),
        title="doc.csv",
        raw_data_location=str(path),
        name="doc",
        mime_type="text/csv",
        external_metadata="{}",
    )

    class _CaptureChunker:
        def __init__(self, document, max_chunk_size, get_text):
            self.get_text = get_text

        async def read(self):
            async for piece in self.get_text():
                yield SimpleNamespace(text=piece)

    return [chunk.text async for chunk in document.read(_CaptureChunker, max_chunk_size=512)]


def test_repeated_header_keeps_every_column():
    assert asyncio.run(_rows(b"id,id\n1,2\n")) == ["id: 1, id: 2"]


def test_ragged_rows_keep_their_cells():
    assert asyncio.run(_rows(b"a,b\n1\n2,3,4\n")) == ["a: 1, b: ", "a: 2, b: 3, column_3: 4"]


def test_utf8_bom_does_not_pollute_first_header():
    assert asyncio.run(_rows(b"\xef\xbb\xbfid,name\n1,Ada\n")) == ["id: 1, name: Ada"]


def test_blank_rows_do_not_stop_the_file():
    assert asyncio.run(_rows(b"a\n1\n\n2\n")) == ["a: 1", "a: 2"]
