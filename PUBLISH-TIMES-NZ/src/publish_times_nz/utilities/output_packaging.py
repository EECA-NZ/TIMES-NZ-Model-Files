"""Package the configured release bundle for download."""

import tempfile
import zipfile
from pathlib import Path

CHUNK_BYTES = 1024 * 1024


def iter_release_zip(release_path: Path):
    """Yield a zip of every file in the release folder, exactly as stored.

    The zip is built in a temporary file (not memory) and the folder name is kept
    as the top level. Parquet is stored uncompressed: it is already compressed,
    so deflating it costs time and saves almost nothing.
    """
    release_path = Path(release_path)
    with tempfile.TemporaryFile() as buffer:
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for file in sorted(release_path.rglob("*")):
                if file.is_file() and "__pycache__" not in file.parts:
                    method = (
                        zipfile.ZIP_STORED
                        if file.suffix == ".parquet"
                        else zipfile.ZIP_DEFLATED
                    )
                    z.write(
                        file,
                        file.relative_to(release_path.parent).as_posix(),
                        compress_type=method,
                    )
        buffer.seek(0)
        while chunk := buffer.read(CHUNK_BYTES):
            yield chunk
