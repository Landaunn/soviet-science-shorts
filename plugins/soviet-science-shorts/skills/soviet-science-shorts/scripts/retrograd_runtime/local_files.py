import collections.abc
import errno
import hashlib
import pathlib
import random
import shutil
import tempfile
import time
import typing


FileResult = typing.TypeVar("FileResult")
RETRY_ATTEMPTS: typing.Final = 3
RETRY_DELAY: typing.Final = (0.03, 0.12)
TRANSIENT_ERRORS: typing.Final = frozenset(
    code
    for code, name in errno.errorcode.items()
    if name in {"EAGAIN", "EWOULDBLOCK", "EBUSY", "EINTR", "ESTALE", "ETIMEDOUT"}
)
FILE_CHUNK_BYTES: typing.Final = 1_048_576


def retry_local_operation(operation: collections.abc.Callable[[], FileResult]) -> FileResult:
    retry_jitter = random.SystemRandom()
    for _ in range(RETRY_ATTEMPTS - 1):
        try:
            return operation()
        except OSError as error:  # noqa: PERF203
            if error.errno not in TRANSIENT_ERRORS:
                raise
            time.sleep(retry_jitter.uniform(*RETRY_DELAY))
    return operation()


def read_utf8_file(file_path: pathlib.Path) -> str:
    return retry_local_operation(lambda: file_path.read_text(encoding="utf-8"))


def resolve_project_media(project_folder: pathlib.Path, relative_name: object) -> pathlib.Path:
    if not isinstance(relative_name, str) or not relative_name or pathlib.Path(relative_name).is_absolute():
        raise ValueError("Use a relative media path.")
    resolved_path = (project_folder / relative_name).resolve()
    if not resolved_path.is_relative_to(project_folder) or not resolved_path.is_file():
        raise ValueError(f"Missing project media: {relative_name}")
    return resolved_path


def fingerprint_local_file(source_path: pathlib.Path) -> str:
    def fingerprint_once() -> str:
        digest_builder = hashlib.sha256()
        with source_path.open("rb") as source_stream:
            for file_block in iter(lambda: source_stream.read(FILE_CHUNK_BYTES), b""):
                digest_builder.update(file_block)
        return digest_builder.hexdigest()

    return retry_local_operation(fingerprint_once)


def publish_local_file(source_path: pathlib.Path, destination_path: pathlib.Path) -> None:
    retry_local_operation(lambda: source_path.replace(destination_path))


def copy_local_file_atomically(source_path: pathlib.Path, destination_path: pathlib.Path) -> None:
    def copy_once() -> None:
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".copy-", dir=destination_path.parent) as stage_directory:
            staging_path = pathlib.Path(stage_directory) / destination_path.name
            shutil.copyfile(source_path, staging_path)
            staging_path.replace(destination_path)

    retry_local_operation(copy_once)


def write_utf8_atomically(destination_path: pathlib.Path, contents: str) -> None:
    def write_once() -> None:
        with tempfile.TemporaryDirectory(prefix=".write-", dir=destination_path.parent) as stage_directory:
            staging_path = pathlib.Path(stage_directory) / destination_path.name
            staging_path.write_text(contents, encoding="utf-8")
            staging_path.replace(destination_path)

    retry_local_operation(write_once)
