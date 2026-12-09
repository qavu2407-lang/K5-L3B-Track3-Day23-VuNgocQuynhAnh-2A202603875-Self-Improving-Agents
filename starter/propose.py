import json
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        if cluster.get("split") != "dev":
            raise ValueError("Proposer chỉ nhận cụm dev")
        events = [
            {k: ev["event"][k] for k in ("suite", "passed", "attempt", "failed_tags") if k in ev["event"]}
            for ev in cluster.get("evidence", []) if ev.get("split") == "dev"
        ]
        cards.append({"key": cluster["key"], "count": len(cluster["task_ids"]), "events": events})
    for cluster in clusters:
        if cluster.get("split") != "dev":
            raise ValueError("Proposer chỉ nhận cụm dev")
    config_dir = Path(config_dir)
    config = {}
    for rel in ("system_prompt.md", "memory.jsonl"):
        config[rel] = (config_dir / rel).read_text(encoding="utf-8")
    for skill in sorted((config_dir / "skills").glob("*.md")):
        config[f"skills/{skill.name}"] = skill.read_text(encoding="utf-8")
    payload = {"split": "dev", "cards": cards, "config": config}
    return [
        {"role": "system", "content": "Propose exactly one change to the agent configuration as a JSON object."},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    target = proposal.target_file
    shutil.copytree(base_dir, out_dir)
    path = out_dir / target
    before = path.read_text(encoding="utf-8") if path.exists() else ""
    if proposal.change_type == "edit_prompt":
        after = proposal.content
    elif proposal.change_type == "add_skill":
        if path.exists():
            shutil.rmtree(out_dir)
            raise ValueError("Skill đã tồn tại")
        after = proposal.content
    elif proposal.change_type == "add_memory":
        after = before + ("" if not before or before.endswith("\n") else "\n") + proposal.content.strip() + "\n"
    else:
        shutil.rmtree(out_dir)
        raise ValueError("change_type không hợp lệ")
    if after == before:
        shutil.rmtree(out_dir)
        raise ValueError("Thay đổi rỗng")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(after, encoding="utf-8")
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
