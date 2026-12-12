"""Git-free, checksum-verified YourMT3 checkpoint bootstrap for Windows.

The upstream mt3-infer registry currently describes the YourMT3 weights as a
Git-LFS clone. The Studio does not require Git or Git LFS: it uses the Hugging
Face Hub HTTP downloader to fetch the same single checkpoint file, verifies
the recorded SHA-256, and places it at the exact path the upstream loader expects.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse


class YourMT3CheckpointError(RuntimeError):
    """The YourMT3 checkpoint could not be safely prepared for inference."""


def _default_checkpoint_dir() -> Path:
    """Use a writable per-user cache instead of the app install directory."""
    configured = os.getenv("MT3_CHECKPOINT_DIR")
    if configured:
        return Path(configured).expanduser()
    if os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "GIA CAT LINH" / "mt3_checkpoints"
    return Path.home() / ".cache" / "gia-cat-linh" / "mt3_checkpoints"


def _resolve_registry_checkpoint_path(checkpoint_path: str | Path) -> Path:
    path = Path(checkpoint_path).expanduser()
    # Persist the selected cache path so the subsequent upstream load_model()
    # resolves exactly the same location. This also keeps weights out of the
    # portable installation folder and works with shortcuts launched elsewhere.
    cache_dir = _default_checkpoint_dir()
    os.environ.setdefault("MT3_CHECKPOINT_DIR", str(cache_dir))
    if not path.is_absolute():
        base_dir = Path(os.environ["MT3_CHECKPOINT_DIR"]).expanduser()
        try:
            path = base_dir / path.relative_to(".mt3_checkpoints")
        except ValueError:
            path = base_dir / path
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _huggingface_repo(source_url: str) -> tuple[str, str]:
    """Return (repo_id, repo_type) from a Hub model/dataset/space URL."""
    parsed = urlparse(source_url)
    if parsed.netloc.lower() not in {"huggingface.co", "www.huggingface.co"}:
        raise YourMT3CheckpointError(
            f"Nguồn checkpoint YourMT3 không phải Hugging Face Hub: {source_url}"
        )
    parts = [part for part in parsed.path.strip("/").split("/") if part]
    if len(parts) >= 3 and parts[0] in {"spaces", "datasets"}:
        return "/".join(parts[1:3]), "space" if parts[0] == "spaces" else "dataset"
    if len(parts) >= 2:
        return "/".join(parts[:2]), "model"
    raise YourMT3CheckpointError(
        f"Không xác định được repository ID từ URL checkpoint: {source_url}"
    )


def ensure_yourmt3_checkpoint() -> Path:
    """Download YourMT3's checkpoint over HTTPS when missing and verify its hash.

    The cache path mirrors mt3-infer's own registry resolution, including
    MT3_CHECKPOINT_DIR. No git executable, Git LFS client, browser, or shell
    command is used.
    """
    try:
        from mt3_infer import get_model_info
    except ImportError as exc:
        raise YourMT3CheckpointError(
            "Không nạp được mt3-infer. Bản ứng dụng thiếu thành phần YourMT3."
        ) from exc

    try:
        model_info = get_model_info("yourmt3")
        checkpoint_info = model_info["checkpoint"]
        download_info = checkpoint_info["download"]
        checkpoint_path = _resolve_registry_checkpoint_path(checkpoint_info["path"])
        target_path = str(download_info["target_path"]).replace("\\", "/")
        expected_sha256 = str(download_info.get("sha256", "")).strip().lower()
        source_url = str(download_info["source_url"])
        revision = str(download_info.get("branch") or "main")
        source_type = str(download_info.get("source_type", ""))
    except (KeyError, TypeError, ValueError) as exc:
        raise YourMT3CheckpointError(
            f"Registry YourMT3 không đầy đủ hoặc không hợp lệ: {exc}"
        ) from exc

    if source_type != "git_lfs":
        # Preserve the package's standard downloader for any future registry
        # revision that no longer depends on Git LFS.
        return checkpoint_path

    if checkpoint_path.is_file() and checkpoint_path.stat().st_size > 0:
        if not expected_sha256 or _sha256(checkpoint_path) == expected_sha256:
            return checkpoint_path
        # Never pass a stale, truncated, or mismatched checkpoint to torch.load.
        checkpoint_path.unlink()

    try:
        from huggingface_hub import hf_hub_download
    except ImportError as exc:
        raise YourMT3CheckpointError(
            "Thiếu huggingface_hub để tải checkpoint YourMT3 an toàn. "
            "Hãy cập nhật bản GIA CAT LINH AI Music Studio mới nhất."
        ) from exc

    repo_id, repo_type = _huggingface_repo(source_url)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    download_cache = checkpoint_path.parent / ".hf_download_cache"
    download_cache.mkdir(parents=True, exist_ok=True)
    try:
        free_bytes = shutil.disk_usage(checkpoint_path.parent).free
    except OSError as exc:
        raise YourMT3CheckpointError(
            f"Không kiểm tra được dung lượng ổ đĩa chứa checkpoint: {exc}"
        ) from exc
    minimum_free_bytes = 1_250_000_000
    if free_bytes < minimum_free_bytes:
        raise YourMT3CheckpointError(
            "Không đủ dung lượng trống để tải checkpoint YourMT3 (~562 MB) "
            "và cài đặt an toàn. Cần tối thiểu 1,25 GB trống tại ổ chứa model; "
            f"hiện còn {free_bytes / (1024 ** 3):.2f} GB."
        )

    try:
        # The portable Studio is built with PyInstaller --windowed, where
        # stderr is unavailable. Disable Hub's tqdm output explicitly so
        # first-run downloads do not fail while writing a progress bar.
        try:
            from huggingface_hub.utils import disable_progress_bars
            disable_progress_bars()
        except (ImportError, AttributeError):
            # Older Hub releases may not expose this helper; run_studio.py
            # still supplies a null stderr stream for the frozen GUI.
            pass
        downloaded = Path(
            hf_hub_download(
                repo_id=repo_id,
                repo_type=repo_type,
                filename=target_path,
                revision=revision,
                cache_dir=str(download_cache),
            )
        )
    except Exception as exc:
        raise YourMT3CheckpointError(
            "Không tải được checkpoint YourMT3 qua HTTPS từ Hugging Face Hub. "
            "Kiểm tra kết nối mạng rồi thử lại. "
            f"Chi tiết: {type(exc).__name__}: {exc}"
        ) from exc

    if not downloaded.is_file() or downloaded.stat().st_size <= 0:
        raise YourMT3CheckpointError(
            f"Hugging Face Hub không trả về tệp checkpoint hợp lệ: {downloaded}"
        )

    actual_sha256 = _sha256(downloaded)
    if expected_sha256 and actual_sha256 != expected_sha256:
        raise YourMT3CheckpointError(
            "Checkpoint YourMT3 tải về không khớp SHA-256 đã ghi nhận. "
            "Đã từ chối nạp tệp để tránh dùng checkpoint lỗi. "
            f"Expected={expected_sha256}; actual={actual_sha256}"
        )

    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="yourmt3_checkpoint_",
            suffix=".part",
            dir=checkpoint_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
        shutil.copyfile(downloaded, temporary_path)
        if expected_sha256 and _sha256(temporary_path) != expected_sha256:
            raise YourMT3CheckpointError(
                "Checkpoint YourMT3 bị thay đổi hoặc thiếu dữ liệu khi sao chép vào cache."
            )
        os.replace(temporary_path, checkpoint_path)
        temporary_path = None
        shutil.rmtree(download_cache, ignore_errors=True)
    except OSError as exc:
        raise YourMT3CheckpointError(
            f"Không lưu được checkpoint YourMT3 vào {checkpoint_path}: {exc}"
        ) from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

    return checkpoint_path
