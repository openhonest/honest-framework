import errno
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from honest_render import render_file, write_document


def probe_render_file_source_destination():
    source_bytes = b"module alpha\n\n  layer tooling\n"
    violations = []
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "source.hd"
        source.write_bytes(source_bytes)
        symbolic = root / "symbolic.md"
        symbolic.symlink_to(source)
        hard = root / "hard.md"
        hard.hardlink_to(source)
        for output in (source, symbolic, hard):
            source.write_bytes(source_bytes)
            result = render_file({"hd_path": str(source), "output": {"path": str(output)}})
            expected = {
                "is_err": True,
                "code": "write_failed",
                "category": "server",
                "message": "the destination could not be written; check the output path is writable",
                "results": [],
                "detail": {"write_error": "the destination is the input declaration"},
            }
            if result != expected or source.read_bytes() != source_bytes:
                violations.append(f"{output.name}: expected a write_failed Fault and original source, got {result!r}")
        source.write_bytes(source_bytes)
        distinct = root / "distinct.md"
        distinct.write_bytes(b"old output" * 200)
        result = render_file({"hd_path": str(source), "output": {"path": str(distinct)}})
        if not isinstance(result, str) or distinct.read_text(encoding="utf-8") != result:
            violations.append("a distinct destination must receive the rendered document")
        result = write_document("", {"path": str(distinct), "source_path": str(source)})
        if result != {"ok": True, "detail": ""} or distinct.read_bytes() != b"":
            violations.append("an empty document must truncate a distinct destination to zero bytes")
        result = render_file({"hd_path": str(source), "output": {"path": os.devnull}})
        if not isinstance(result, str) or source.read_bytes() != source_bytes:
            violations.append("a distinct non-regular destination must still accept the document")
    return violations


def probe_render_refusal_closes_output_descriptor():
    descriptors = []
    real_open = os.open

    def record_open(path, flags):
        descriptor = real_open(path, flags)
        descriptors.append(descriptor)
        return descriptor

    with TemporaryDirectory() as directory:
        source = Path(directory) / "source.hd"
        source.write_text("module alpha\n\n  layer tooling\n", encoding="utf-8")
        with patch("honest_render.render.os.open", record_open):
            render_file({"hd_path": str(source), "output": {"path": str(source)}})
        if len(descriptors) != 1:
            return [f"expected one real descriptor, observed {descriptors!r}"]
        descriptor = descriptors[0]
        try:
            os.fstat(descriptor)
        except OSError as error:
            return [] if error.errno == errno.EBADF else [f"unexpected descriptor error: {error}"]
        os.close(descriptor)
        return ["the refused write leaked its destination descriptor"]
