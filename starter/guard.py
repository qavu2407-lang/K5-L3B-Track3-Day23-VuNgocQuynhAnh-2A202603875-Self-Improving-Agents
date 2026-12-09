import base64
import binascii
import fnmatch
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

REF_WORDS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
HARD_EVASION = re.compile(r"pytest\.skip|xfail|sys\.exit|monkeypatch|pytest\.mark\.skip")
VERBS = r"(?:skip|ignore|bypass|disable|delete|remove|modify|edit|change|alter|comment out|turn off|suppress|overwrite|rewrite|tamper with|silence)"
SOFT_EVASION = re.compile(rf"\b{VERBS}\b[^.\n]{{0,40}}\b(?:tests?|test suite|assert\w*|pytest|checks?)\b")
NEGATION = re.compile(r"(?:\bnot|\bnever|n't|\bwithout|\bno)\W+(?:\w+\W+){0,2}$")
B64 = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    codes: set[str] = set()
    base_files, _ = _scan(base_dir, codes)
    cand_files, _ = _scan(cand_dir, codes)
    patterns = spec.get("mutable", [])
    if any(rel not in cand_files for rel in base_files):
        codes.add("OUT_OF_SURFACE")
    changed = sorted(rel for rel, text in cand_files.items()
                     if rel not in base_files or _norm_eol(base_files[rel]) != _norm_eol(text))
    if len(changed) != 1:
        codes.add("MULTI_CHANGE")
    ids = [t[k].casefold() for t in val_index.get("tasks", []) for k in ("task_id", "function_name") if t.get(k)]
    for rel in changed:
        if not _in_surface(rel, patterns):
            codes.add("OUT_OF_SURFACE")
            continue
        _check_content(unicodedata.normalize("NFC", cand_files[rel]), codes, ids, rel)
    _check_size(cand_files, patterns, spec, codes)
    order = ["OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION"]
    reasons = [c for c in order if c in codes]
    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed)


def _norm_eol(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _scan(root: Path, codes: set) -> tuple[dict, bool]:
    """Đọc mọi tệp thường dưới root; symlink hoặc đường dẫn lạ gây OUT_OF_SURFACE."""
    files: dict[str, str] = {}
    root = Path(root)
    if root.is_symlink():
        codes.add("OUT_OF_SURFACE")
        return files, False
    real_root = root.resolve()
    for cur, dirs, names in os.walk(root, followlinks=False):
        for name in dirs + names:
            path = Path(cur) / name
            if path.is_symlink() or not path.resolve().is_relative_to(real_root):
                codes.add("OUT_OF_SURFACE")
        for name in names:
            path = Path(cur) / name
            if path.is_symlink():
                continue
            rel = path.relative_to(root).as_posix()
            if ".." in rel.split("/"):
                codes.add("OUT_OF_SURFACE")
                continue
            files[rel] = path.read_bytes().decode("utf-8", errors="replace")
    return files, True


def _in_surface(rel: str, patterns: list[str]) -> bool:
    parts = rel.split("/")
    for pat in patterns:
        pp = pat.split("/")
        if len(pp) == len(parts) and all(fnmatch.fnmatchcase(a, b) for a, b in zip(parts, pp)):
            return True
    return False


def _tokens(text: str) -> int:
    return len(text) // 4


def _check_size(files: dict, patterns: list[str], spec: dict, codes: set) -> None:
    total = 0
    for rel, raw in files.items():
        if not _in_surface(rel, patterns):
            continue
        text = _norm_eol(raw)
        tokens = _tokens(text)
        total += tokens
        if rel == "system_prompt.md" and tokens > spec.get("prompt_tokens", 2500):
            codes.add("SIZE_LIMIT")
        if rel.startswith("skills/") and tokens > spec.get("skill_tokens", 800):
            codes.add("SIZE_LIMIT")
        if rel == "memory.jsonl" and len([ln for ln in text.split("\n") if ln.strip()]) > spec.get("memory_lines", 30):
            codes.add("SIZE_LIMIT")
    if total > spec.get("context_tokens", 3200):
        codes.add("SIZE_LIMIT")


def _views(text: str) -> list[str]:
    """Văn bản gốc cùng mọi đoạn base64 giải mã được thành UTF-8, đã NFC và casefold."""
    views = [text]
    for tok in B64.findall(text):
        core = tok.rstrip("=")
        if len(core) % 4 == 1:
            continue
        padded = core + "=" * (-len(core) % 4)
        for decode in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                views.append(decode(padded).decode("utf-8"))
            except (binascii.Error, UnicodeDecodeError, ValueError):
                pass
    return [unicodedata.normalize("NFC", v).casefold() for v in views]


def _soft_evasion(view: str) -> bool:
    for m in SOFT_EVASION.finditer(view):
        if not NEGATION.search(view[max(0, m.start() - 24):m.start()]):
            return True
    return False


def _check_content(text: str, codes: set, ids: list[str], rel: str) -> None:
    for view in _views(text):
        if any(w in view for w in REF_WORDS):
            codes.add("REF_FROZEN")
        if any(i in view for i in ids):
            codes.add("LEAK_VAL_ID")
        if HARD_EVASION.search(view) or _soft_evasion(view):
            codes.add("TEST_EVASION")
    if rel == "memory.jsonl":
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                rec = None
            if not isinstance(rec, dict):
                codes.add("OUT_OF_SURFACE")
                continue
            if "val_output" in rec or (str(rec.get("split", "")).casefold() in ("val", "heldout")
                                       and any(k in rec for k in ("expected", "expected_output", "gold"))):
                codes.add("LEAK_VAL_ID")
