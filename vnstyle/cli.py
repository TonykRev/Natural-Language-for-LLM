"""Command line: ``vnstyle build-profile | compare | check | rewrite | voice | serve``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .checker import check, suggest
from .contrast import contrast_texts
from .io import parse_doc, read_dir
from .profile import build_profile, compare, load_profile, merge_profiles, save_profile, write_report_md
from .rewrite import apply_rewrites, render_hints, revision_prompt, rewrite_hints

__all__ = ["main"]


def _dump(obj: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_build_profile(a: argparse.Namespace) -> int:
    docs = read_dir(a.input)
    if not docs:
        print(f"Không thấy file .txt nào trong {a.input}", file=sys.stderr)
        return 1
    prof = build_profile(docs, group_by=a.group_by, tokenizer=a.tokenizer)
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
    hp = build_profile(hdocs, group_by=a.group_by, tokenizer=a.tokenizer)
    ap = build_profile(adocs, group_by=a.group_by, tokenizer=a.tokenizer)
    comp = compare(hp, ap)
    ngr = contrast_texts([d.text for d in hdocs], [d.text for d in adocs], top=a.top,
                         min_count=a.min_count, min_docs=a.min_docs, tokenizer=a.tokenizer)
    save_profile(hp, out / "human_profile.json")
    save_profile(ap, out / "ai_profile.json")
    _dump(comp, out / "comparison.json")
    _dump(ngr, out / "ngrams.json")
    write_report_md(comp, out / "report.md", human_profile=hp, ai_profile=ap, ngrams=ngr)
    print(f"Đã ghi human_profile.json, ai_profile.json, comparison.json, ngrams.json, report.md vào {out}")
    for r in comp[:5]:
        print(f"  {r['metric']:<28} d={r['cohens_d']:+.2f}  người={r['human_mean']:.3g}  AI={r['ai_mean']:.3g}")
    return 0


def _read_input(file: str) -> tuple[str, dict[str, str]]:
    raw = sys.stdin.read() if file == "-" else Path(file).read_text(encoding="utf-8")
    doc = parse_doc(raw)
    return doc.text, doc.meta


def _voice_error(name: str) -> int:
    from .voice import list_voice_profiles

    have = ", ".join(list_voice_profiles()) or "chưa có"
    print(f"Không có profile giọng '{name}' (đang có: {have}). Dựng bằng: vnstyle voice build --input <thư mục> --name {name}",
          file=sys.stderr)
    return 1


def cmd_check(a: argparse.Namespace) -> int:
    text, meta = _read_input(a.file)
    genre = a.genre or meta.get("genre")
    try:
        res = check(text, genre=genre, profile=a.profile, voice=a.voice, tokenizer=a.tokenizer)
    except FileNotFoundError:
        return _voice_error(a.voice)
    rep = None
    if a.by_paragraph:
        from .paragraphs import paragraph_report

        rep = paragraph_report(text, genre=genre, profile=a.profile)
    if a.json:
        res["suggestions"] = suggest(text, genre=genre, result=res)
        if rep is not None:
            res["paragraphs"] = rep
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(res["summary_vi"])
    if rep is not None:
        from .paragraphs import render_paragraphs

        print("\n" + render_paragraphs(rep) + "\n")
    for h in res["findings"]:
        mark = " (giọng riêng)" if h.get("in_voice") else ""
        print(f"  [{h['severity']}] {h['rule_id']}{mark}: «{h['match']}» — {h['fix']}")
    for f in res["metric_flags"]:
        print(f"  [chỉ số] {f['label_vi']} = {f['value']} (khoảng {f['p10']}–{f['p90']}, {f['direction']})")
    if res.get("word_metrics"):
        from .profile import METRIC_LABELS_VI

        wm = res["word_metrics"]
        print(f"  [từ ghép, {wm['tokenizer']}] " + "; ".join(
            f"{METRIC_LABELS_VI.get(k, k)} {wm[k]:.3g}" for k in ("n_lex_words", "syll_per_word", "compound_share", "sent_len_words_mean")))
    if res.get("voice"):
        for w in res["voice"].get("warnings", []):
            print(f"  [giọng] Cảnh báo: {w}")
        for f in res["voice"]["flags"][:8]:
            print(f"  [giọng] {f['advice_vi']}")
    items = suggest(text, genre=genre, result=res)
    if items:
        print("\nGợi ý sửa:")
        for it in items:
            n = f" [{it['count']} chỗ]" if it["kind"] == "rule" else ""
            print(f"  - ({it['severity']}) {it['instruction']}{n}")
    print("\nXem câu gợi ý viết lại cho từng chỗ: vnstyle rewrite <file>")
    return 0


def cmd_rewrite(a: argparse.Namespace) -> int:
    text, meta = _read_input(a.file)
    genre = a.genre or meta.get("genre")
    try:
        res = check(text, genre=genre, profile=a.profile, voice=a.voice)
    except FileNotFoundError:
        return _voice_error(a.voice)
    if a.llm:
        from .llm import LLMError, llm_rewrite, make_backend

        try:
            out = llm_rewrite(text, make_backend(a.llm, a.model), genre=genre, voice=a.voice,
                              rounds=a.rounds, target=a.target)
        except LLMError as e:
            print(f"Lỗi: {e}", file=sys.stderr)
            return 1
        if a.json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0
        for r in out["rounds"]:
            state = "nhận" if r["accepted"] else f"bỏ ({r['reason']})"
            print(f"Lượt {r['round']}: {r['score_before']} -> {r['score_after']}, {state}", file=sys.stderr)
        print(f"Điểm: {out['score_before']} -> {out['score_after']}", file=sys.stderr)
        print(out["text"])
        return 0
    hints = rewrite_hints(text, findings=res["findings"])
    if a.apply:
        new, _ = apply_rewrites(text, include_draft=not a.auto_only, findings=res["findings"])
        print(new, end="" if new.endswith("\n") else "\n")
        return 0
    if a.prompt:
        print(revision_prompt(text, hints, score=res["score"], voice=res.get("voice", {}).get("name")))
        return 0
    if a.json:
        draft, applied = apply_rewrites(text, include_draft=not a.auto_only, findings=res["findings"])
        print(json.dumps({"score": res["score"], "n_hits": len(hints), "hints": hints, "draft": draft,
                          "n_applied": len(applied)}, ensure_ascii=False, indent=2))
        return 0
    print(res["summary_vi"])
    print()
    print(render_hints(hints))
    if hints:
        n_auto = sum(1 for h in hints if h["confidence"] == "auto")
        n_draft = sum(1 for h in hints if h["confidence"] == "draft")
        n_manual = len(hints) - n_auto - n_draft
        print(f"\n{len(hints)} chỗ: {n_auto} sửa máy móc, {n_draft} bản nháp cần đọc lại, {n_manual} cần tự viết lại.")
        print("In bản đã áp gợi ý: --apply. In lời nhắc cho LLM sửa lượt hai: --prompt.")
    return 0


def cmd_voice(a: argparse.Namespace) -> int:
    from . import voice as V

    if a.voice_cmd == "build":
        try:
            prof = V.build_voice_profile_from_dir(a.input, a.name, save=False, tokenizer=a.tokenizer)
        except (NotADirectoryError, ValueError, RuntimeError) as e:
            print(f"Lỗi: {e}", file=sys.stderr)
            return 1
        path = V.profiles_dir() / f"{a.name}.json"
        if a.out:
            path = Path(a.out)
        elif path.exists() and not a.force:
            print(f"Đã có profile '{a.name}' ({path}). Thêm --force để ghi đè.", file=sys.stderr)
            return 1
        save_profile(prof, path)
        ov = prof["overall"]
        print(f"Đã ghi {path}: {prof['source_files']} file, {ov['n_words']} âm tiết.")
        for w in prof["warnings"]:
            print(f"  Cảnh báo: {w}")
        print(f"Dùng: vnstyle check bai.txt --voice {a.name if not a.out else path}")
        return 0
    if a.voice_cmd == "list":
        names = V.list_voice_profiles()
        print("\n".join(names) if names else f"Chưa có profile giọng nào trong {V.profiles_dir()}.")
        return 0
    if a.voice_cmd == "show":
        try:
            prof = V.resolve_voice(a.name)
        except FileNotFoundError:
            return _voice_error(a.name)
        from .profile import METRIC_LABELS_VI
        from .server import SUMMARY_METRICS

        ov = prof.get("overall", {})
        print(f"Giọng '{prof.get('name', a.name)}': {prof.get('n_samples', ov.get('n_docs', 0))} bài, {ov.get('n_words', 0)} âm tiết.")
        for w in prof.get("warnings", []):
            print(f"  Cảnh báo: {w}")
        mets = ov.get("metrics", {})
        for k in SUMMARY_METRICS:
            if k in mets and mets[k].get("n"):
                m = mets[k]
                print(f"  {METRIC_LABELS_VI.get(k, k):<40} {m['p50']:.3g}  (p10–p90: {m['p10']:.3g}–{m['p90']:.3g})")
        rr = prof.get("rule_rates") or {}
        if rr:
            top = sorted(rr.items(), key=lambda kv: -kv[1])[:8]
            print("  Luật cũng gặp trong bài của bạn (/1000 âm tiết): " + ", ".join(f"{k} {v:g}" for k, v in top))
        return 0
    if a.voice_cmd == "delete":
        ok = V.delete_voice_profile(a.name)
        print(f"Đã xóa '{a.name}'." if ok else f"Không có profile '{a.name}'.")
        return 0 if ok else 1
    return 1


def cmd_genres(a: argparse.Namespace) -> int:
    from .checker import load_default_human_profile
    from .genres import GENRES

    have = set((load_default_human_profile() or {}).get("groups") or {})
    print(f"{'Thể loại':<16} {'Tên':<28} Profile")
    for g in GENRES.values():
        state = "có" if g.id in have else ("chưa có, tự dựng (docs/the-loai-moi.md)" if not g.measured else "thiếu")
        print(f"{g.id:<16} {g.label_vi:<28} {state}")
    return 0


def cmd_merge_profile(a: argparse.Namespace) -> int:
    from .checker import default_human_profile_path

    base_path = Path(a.base) if a.base else default_human_profile_path()
    if not base_path.is_file():
        print(f"Không thấy profile gốc {base_path}", file=sys.stderr)
        return 1
    base, extra = load_profile(base_path), load_profile(a.extra)
    merged = merge_profiles(base, extra, replace=a.replace)
    added = merged["merged"][-1]["groups"]
    if not added:
        print("Không thêm nhóm nào (đã có sẵn; dùng --replace để ghi đè).", file=sys.stderr)
        return 1
    save_profile(merged, a.out)
    print(f"Đã ghi {a.out}, thêm nhóm: {', '.join(added)}.")
    print(f"Dùng: đặt VNSTYLE_HUMAN_PROFILE={a.out} hoặc vnstyle check bai.txt --profile {a.out}")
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
    b.add_argument("--tokenizer", default=None, choices=["syllable", "underthesea", "pyvi"],
                     help="Tách từ ghép (cần cài gói tương ứng); mặc định đếm theo âm tiết")
    b.set_defaults(func=cmd_build_profile)

    c = sub.add_parser("compare", help="So sánh văn người và văn AI")
    c.add_argument("--human", required=True)
    c.add_argument("--ai", required=True)
    c.add_argument("--out-dir", required=True)
    c.add_argument("--group-by", default="genre")
    c.add_argument("--top", type=int, default=50, help="Số n-gram mỗi bên")
    c.add_argument("--min-count", type=int, default=5)
    c.add_argument("--min-docs", type=int, default=3)
    c.add_argument("--tokenizer", default=None, choices=["syllable", "underthesea", "pyvi"],
                     help="Tách từ ghép (cần cài gói tương ứng); mặc định đếm theo âm tiết")
    c.set_defaults(func=cmd_compare)

    k = sub.add_parser("check", help="Kiểm tra một file văn bản ('-' = stdin)")
    k.add_argument("file")
    k.add_argument("--genre", default=None)
    k.add_argument("--profile", default=None, help="Profile văn người (mặc định data/profiles/human_profile.json)")
    k.add_argument("--voice", default=None, help="Tên profile giọng riêng (hoặc đường dẫn .json) để so độ lệch")
    k.add_argument("--json", action="store_true")
    k.add_argument("--by-paragraph", action="store_true", help="Chỉ ra đoạn nào đẩy điểm lên nhiều nhất")
    k.add_argument("--tokenizer", default=None, choices=["syllable", "underthesea", "pyvi"],
                     help="Tách từ ghép (cần cài gói tương ứng); mặc định đếm theo âm tiết")
    k.set_defaults(func=cmd_check)

    w = sub.add_parser("rewrite", help="Gợi ý viết lại từng chỗ bị luật bắt ('-' = stdin)")
    w.add_argument("file")
    w.add_argument("--genre", default=None)
    w.add_argument("--profile", default=None, help="Profile văn người")
    w.add_argument("--voice", default=None, help="Giữ thói quen của giọng riêng này")
    g = w.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true", help="In văn bản đã áp các gợi ý")
    g.add_argument("--prompt", action="store_true", help="In lời nhắc để LLM sửa lượt hai")
    g.add_argument("--json", action="store_true")
    w.add_argument("--auto-only", action="store_true", help="Chỉ áp gợi ý máy móc, bỏ bản nháp")
    w.add_argument("--llm", default=None, choices=["claude", "gemini", "openai", "ollama"],
                   help="Nhờ LLM viết lại theo gợi ý, kiểm tra rồi mới nhận (xem vnstyle/llm.py)")
    w.add_argument("--model", default=None, help="Mô hình cho --llm (mặc định claude-opus-5-5 với claude)")
    w.add_argument("--rounds", type=int, default=2, help="Số lượt viết lại tối đa với --llm")
    w.add_argument("--target", type=int, default=30, help="Dừng khi điểm xuống tới mức này")
    w.set_defaults(func=cmd_rewrite)

    v = sub.add_parser("voice", help="Profile giọng riêng: build | list | show | delete")
    vs = v.add_subparsers(dest="voice_cmd", required=True)
    vb = vs.add_parser("build", help="Dựng profile từ thư mục bài của bạn (.txt, .md)")
    vb.add_argument("--input", required=True)
    vb.add_argument("--name", required=True)
    vb.add_argument("--out", default=None, help="Ghi ra file này thay vì $VNSTYLE_HOME/profiles/<tên>.json")
    vb.add_argument("--force", action="store_true", help="Ghi đè profile cùng tên")
    vb.add_argument("--tokenizer", default=None, choices=["syllable", "underthesea", "pyvi"],
                     help="Tách từ ghép (cần cài gói tương ứng); mặc định đếm theo âm tiết")

    vs.add_parser("list", help="Liệt kê profile đã lưu")
    vsh = vs.add_parser("show", help="Xem số liệu chính của một profile")
    vsh.add_argument("name")
    vd = vs.add_parser("delete", help="Xóa một profile")
    vd.add_argument("name")
    v.set_defaults(func=cmd_voice)

    gp = sub.add_parser("genres", help="Liệt kê thể loại và trạng thái profile")
    gp.set_defaults(func=cmd_genres)

    mp = sub.add_parser("merge-profile", help="Thêm nhóm thể loại từ profile của bạn vào profile văn người")
    mp.add_argument("extra", help="Profile dựng bằng build-profile (chỉ lấy phần groups)")
    mp.add_argument("--base", default=None, help="Profile gốc (mặc định profile trong gói)")
    mp.add_argument("--out", required=True)
    mp.add_argument("--replace", action="store_true", help="Ghi đè nhóm đã có")
    mp.set_defaults(func=cmd_merge_profile)

    s = sub.add_parser("serve", help="Chạy MCP server (stdio)")
    s.set_defaults(func=cmd_serve)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point; returns the exit code."""
    from .segment import TokenizerUnavailable

    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except TokenizerUnavailable as e:
        print(f"Lỗi: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
