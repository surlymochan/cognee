import builtins
import csv
import io

from cognee.infrastructure.files.utils.open_data_file import open_data_file
from cognee.modules.chunking.Chunker import Chunker

from .Document import Document


class CsvDocument(Document):
    type: str = "csv"
    mime_type: str = "text/csv"

    async def read(self, chunker_cls: builtins.type[Chunker], max_chunk_size: int):
        async def get_text():
            # utf-8-sig: Excel writes a BOM, which plain utf-8 would leave
            # stuck to the first header name.
            async with open_data_file(
                self.raw_data_location, mode="r", encoding="utf-8-sig", newline=""
            ) as file:
                content = file.read()
                # Rows are paired with headers by position, not by name:
                # DictReader keys a row by header, so a repeated header
                # overwrote the earlier column, a short row rendered its
                # missing cells as "None", and a long row rendered its
                # extra cells as "None: ['...']".
                reader = csv.reader(io.StringIO(content))
                headers = next(reader, [])
                if headers:
                    # Remote backends open without the encoding above, so a
                    # BOM can still arrive attached to the first header.
                    headers[0] = headers[0].removeprefix("\ufeff")

                for row in reader:
                    if not row or not any(cell.strip() for cell in row):
                        continue
                    pairs = [
                        f"{headers[index] if index < len(headers) else f'column_{index + 1}'}: {cell}"
                        for index, cell in enumerate(row)
                    ]
                    # A short row still names its missing trailing columns,
                    # as empty rather than the literal text "None".
                    pairs.extend(f"{header}: " for header in headers[len(row) :])
                    yield ", ".join(pairs)

        chunker = chunker_cls(self, max_chunk_size=max_chunk_size, get_text=get_text)

        async for chunk in chunker.read():
            yield chunk
