"""Command line: ``vnstyle build-profile | compare | check | serve``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .checker import check, suggest
from .contrast import contrast_texts
from .io import parse_doc, read_dir
from .profile import build_profile, compare, save_profile, write_report_md

__all__ = ["main"]


def _dump(obj: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_build_profile(a: argparse.Namespace) -> int:
    docs = read_dir(a.input)
    if not docs:
        print(f"Không thấy file .txt nào trong {a.input}", file=sys.stderr)
        return 1
    prof = build_profile(docs, group_by=a.group_by)
    save_profile(prof, a.out)
    print(f"Đã ghi {a.out}: {prof['overall']['n_docs']} tài liệu, {prof['overall']['n_words']} âm tiết, "
          f"nhóm: {', '.join(prof['groups'])}")
    return 0


def cmd_compare(a: argparse.Namespace) -> int:
    hdocs, adocs = read_dir(a.human), read_dir(a.ai)
    if not hdocs or not adocs:
        print("Cần có văn bản ở cả hai thư mục --human và --ai", file=sys.stderr)
        return 1
    out = Path(a.out_dir)
    hp = build_profile(hdocs, group_by=a.group_by)
    ap = build_profile(adocs, group_by=a.group_by)
    comp = compare(hp, ap)
    ngr = contrast_texts([d.text for d in hdocs], [d.text for d in adocs], top=a.top,
                         min_count=a.min_count, min_docs=a.min_docs)
    save_profile(hp, out / "human_profile.json")
    save_profile(ap, out / "ai_profile.json")
    _dump(comp, out / "comparison.json")
    _dump(ngr, out / "ngrams.json")
    write_report_md(comp, out / "report.md", human_profile=hp, ai_profile=ap, ngrams=ngr)
    print(f"Đã ghi human_profile.json, ai_profile.json, comparison.json, ngrams.json, report.md vào {out}")
    for r in comp[:5]:
        print(f"  {r['metric']:<28} d={r['cohens_d']:+.2f}  người={r['human_mean']:.3g}  AI={r['ai_mean']:.3g}")
    return 0


def cmd_check(a: argparse.Namespace) -> int:
    raw = sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8")
    doc = parse_doc(raw)
    genre = a.genre or doc.meta.get("genre")
    res = check(doc.text, genre=genre, profile=a.profile)
    if a.json:
        res["suggestions"] = suggest(doc.text, genre=genre, result=res)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(res["summary_vi"])
    for h in res["findings"]:
        print(f"  [{h['severity']}] {h['rule_id']}: «{h['match']}» — {h['fix']}")
    for f in res["metric_flags"]:
        print(f"  [chỉ số] {f['label_vi']} = {f['value']} (khoảng {f['p10']}–{f['p90']}, {f['direction']})")
    items = suggest(doc.text, genre=genre, result=res)
    if items:
        print("\nGợi ý sửa:")
        for it in items:
            n = f" [{it['count']} chỗ]" if it["kind"] == "rule" else ""
            print(f"  - ({it['severity']}) {it['instruction']}{n}")
    return 0


def cmd_serve(a: argparse.Namespace) -> int:
    from .server import main as serve

    serve()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="vnstyle", description="Đo và kiểm tra giọng văn tiếng Việt.")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build-profile", help="Dựng profile từ thư mục văn bản")
    b.add_argument("--input", required=True, help="Thư mục chứa .txt (đọc đệ quy)")
    b.add_argument("--out", required=True, help="File JSON đầu ra")
    b.add_argument("--group-by", default="genre", help="Khóa metadata để chia nhóm (mặc định genre)")
    b.set_defaults(func=cmd_build_profile)

    c = sub.add_parser("compare", help="So sánh văn người và văn AI")
    c.add_argument("--human", required=True)
    c.add_argument("--ai", required=True)
    c.add_argument("--out-dir", required=True)
    c.add_argument("--group-by", default="genre")
    c.add_argument("--top", type=int, default=50, help="Số n-gram mỗi bên")
    c.add_argument("--min-count", type=int, default=5)
    c.add_argument("--min-docs", type=int, default=3)
    c.set_defaults(func=cmd_compare)

    k = sub.add_parser("check", help="Kiểm tra một file văn bản ('-' = stdin)")
    k.add_argument("file")
    k.add_argument("--genre", default=None)
    k.add_argument("--profile", default=None, help="Profile văn người (mặc định data/profiles/human_profile.json)")
    k.add_argument("--json", action="store_true")
    k.set_defaults(func=cmd_check)

    s = sub.add_parser("serve", help="Chạy MCP server (stdio)")
    s.set_defaults(func=cmd_serve)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; returns the exit code."""
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
