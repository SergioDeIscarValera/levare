"""Reads the weights of a network that somebody else trained, as numbers and as nothing else.

A PyTorch file is a pickle, and a pickle can run whatever it likes when it is opened. This reader
knows the four things that a table of numbers needs and refuses any other, so what is in the file
cannot do more than be a number. It needs no PyTorch either.
"""

import io
import json
import pickle
import struct
import zipfile
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

type Table = Any
type Fetch = Callable[[Any], Table]

KINDS: dict[str, Any] = {
    "FloatStorage": np.float32,
    "DoubleStorage": np.float64,
    "HalfStorage": np.float16,
    "LongStorage": np.int64,
    "IntStorage": np.int32,
}
PRECISIONS = {"F16": np.float16, "F32": np.float32, "I8": np.int8}


def _table(
    store: Table, offset: int, size: tuple[int, ...], stride: tuple[int, ...], *_: Any
) -> Table:
    if any(s < 0 for s in (offset, *size, *stride)):
        raise pickle.UnpicklingError("a table that begins or goes backwards")
    if offset + sum((n - 1) * s for n, s in zip(size, stride, strict=True)) >= max(1, len(store)):
        raise pickle.UnpicklingError("a table that goes past its numbers")
    steps = [step * store.itemsize for step in stride]
    return np.lib.stride_tricks.as_strided(store[offset:], size, steps)


class Reader(pickle.Unpickler):
    def __init__(self, file: Any, fetch: Fetch) -> None:
        super().__init__(file)
        self.fetch = fetch

    def find_class(self, module: str, name: str) -> Any:
        if (module, name) == ("collections", "OrderedDict"):
            return OrderedDict
        if (module, name) == ("torch._utils", "_rebuild_tensor_v2"):
            return _table
        if module == "torch" and name in KINDS:
            return name
        raise pickle.UnpicklingError(f"{module}.{name} is no weight")

    def persistent_load(self, pid: Any) -> Any:
        return self.fetch(pid)


def weights(path: Path) -> dict[str, Table]:
    """The tables of a PyTorch file, by name, in single precision."""
    with zipfile.ZipFile(path) as bundle:
        names = next(name for name in bundle.namelist() if name.endswith("/data.pkl"))
        root = names.removesuffix(".pkl")

        def fetch(pid: Any) -> Table:
            return np.frombuffer(bundle.read(f"{root}/{pid[2]}"), KINDS[pid[1]])

        found = Reader(io.BytesIO(bundle.read(names)), fetch).load()
    return {name: np.array(table, np.float32) for name, table in found.items()}


def views(path: Path) -> dict[str, Table]:
    """The tables of a `safetensors` file as they lie on the disk: names, sizes and numbers, and
    nothing that can run. They take no memory, and are only read."""
    data = np.asarray(np.memmap(path, np.uint8, "r"))
    (size,) = struct.unpack("<Q", bytes(data[:8]))
    out = {}
    for name, said in json.loads(bytes(data[8 : 8 + size])).items():
        if name != "__metadata__":
            begin, end = (8 + size + at for at in said["data_offsets"])
            numbers = data[begin:end].view(PRECISIONS[said["dtype"]])
            out[name] = numbers.reshape(said["shape"])
    return out


def tables(path: Path) -> dict[str, Table]:
    """The same in single precision."""
    return {name: table.astype(np.float32) for name, table in views(path).items()}
