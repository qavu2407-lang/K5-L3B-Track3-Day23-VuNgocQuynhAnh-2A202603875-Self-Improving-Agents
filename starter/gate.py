# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    branches = {}
    for name, version, rows, hash_key in (("base", "v0", base, "base_hash"), ("cand", "v1", cand, "cand_hash")):
        try:
            parsed = [TraceRow.from_dict(row) for row in rows]
        except Exception as exc:
            raise EvidenceError(f"Dòng trace {name} không đúng hợp đồng: {exc}") from exc
        ids = [row.task_id for row in parsed]
        if len(ids) != len(set(ids)):
            raise EvidenceError(f"Nhánh {name} có task_id trùng")
        if set(ids) != set(lock["tasks"]):
            raise EvidenceError(f"Nhánh {name} không khớp tập task_id đã khóa")
        for row in parsed:
            meta = lock["tasks"][row.task_id]
            if row.split != "val" or row.version != version:
                raise EvidenceError(f"Sai split hoặc version ở {row.task_id} (nhánh {name})")
            if row.config_hash != lock[hash_key]:
                raise EvidenceError(f"config_hash của {row.task_id} không khớp lock (nhánh {name})")
            if (row.task_hash != meta["sha256"] or row.family != meta["family"]
                    or row.protected != meta["protected"]):
                raise EvidenceError(f"Metadata tác vụ {row.task_id} không khớp lock (nhánh {name})")
            if (row.evaluator_hash != lock["evaluator_hash"] or row.budget_hash != lock["budget_hash"]
                    or row.lock_hash != lock["lock_hash"]):
                raise EvidenceError(f"Hash evaluator, budget hoặc lock của {row.task_id} không khớp (nhánh {name})")
            calls = row.usage.get("call_ids")
            if not isinstance(calls, list) or not 1 <= len(calls) <= 3 or len(set(map(str, calls))) != len(calls):
                raise EvidenceError(f"usage.call_ids của {row.task_id} không hợp lệ (nhánh {name})")
        if len({(r.mode, r.model, r.seed, r.run_id) for r in parsed}) != 1:
            raise EvidenceError(f"Nhánh {name} trộn mode, model, seed hoặc run_id")
        branches[name] = {row.task_id: row for row in parsed}
    keys = {name: {(r.mode, r.model, r.seed, r.run_id) for r in rows.values()} for name, rows in branches.items()}
    if keys["base"] != keys["cand"]:
        raise EvidenceError("Hai nhánh khác mode, model, seed hoặc run_id")
    for i, task_id in enumerate(sorted(lock["tasks"])):
        v0_first = 2 * i if i % 2 == 0 else 2 * i + 1
        v1_first = 2 * i + 1 if i % 2 == 0 else 2 * i
        for rows, want in ((branches["base"], v0_first), (branches["cand"], v1_first)):
            order = rows[task_id].pair_order
            if type(order) is not int or order != want:
                raise EvidenceError(f"pair_order của {task_id} sai (cần {want}, có {order})")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for row in sorted(base, key=lambda r: r["task_id"]):
        task_id, old, new = row["task_id"], row["passed"], after[row["task_id"]]["passed"]
        if old and new:
            table["n11"] += 1
        elif not old and not new:
            table["n00"] += 1
        else:
            direction = "b" if new else "c"
            table[direction] += 1
            is_protected = task_id in protected
            if direction == "c" and is_protected:
                table["c_protected"] += 1
            table["flips"].append({"task_id": task_id, "family": row["family"],
                                   "direction": direction, "protected": is_protected})
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if any(type(v) is not int or v < 0 for v in (b, c)):
        raise ValueError("b và c phải là số nguyên không âm")
    m = b + c
    if m == 0:
        return 1.0
    tail = sum(comb(m, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / 2 ** m)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    reasons = []
    gain = stats["b"] - stats["c"]
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng b − c = {gain} thấp hơn ngưỡng min_net_gain = {prereg['min_net_gain']}")
    if stats["c"] > prereg["max_broken"]:
        reasons.append(f"Số bài bị làm hỏng c = {stats['c']} vượt max_broken = {prereg['max_broken']}")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append(f"Số bài protected bị hỏng = {stats['c_protected']} vượt max_protected_broken = "
                       f"{prereg['max_protected_broken']}")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append(f"Số lỗi critical = {stats['critical']} vượt max_critical = {prereg['max_critical']}")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"]:
        reasons.append(f"Token tăng {stats['token_increase_pct']:.2f} % vượt max_token_increase_pct = "
                       f"{prereg['max_token_increase_pct']} %")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p = {stats['p_value']:.4f} lớn hơn alpha = {prereg['alpha']}")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
