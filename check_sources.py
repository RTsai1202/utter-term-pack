"""簽章前分別核對每個來源。舊版僅含 Wikidata。"""
import json
import re
import sys
from pathlib import Path


def check(pack, old):
    counts = pack["sourceCounts"]
    previous = old.get("sourceCounts", {"wikidata": len(old["entries"])})
    if counts["wikidata"] + counts["homebrew"] != len(pack["entries"]):
        raise ValueError("分來源條數與詞包不符")
    for source in ("wikidata", "homebrew", "naerLabels"):
        if counts[source] < 1 or counts[source] * 10 < previous.get(source, 0) * 9:
            raise ValueError(f"{source} 缺少資料或比上版減少超過一成")
    seen = set()
    for i, row in enumerate(pack["entries"]):
        name = row["t"]
        key = name.replace(" ", "").lower()
        if i >= counts["wikidata"]:
            if row["c"] != "application" or not re.fullmatch(r"[A-Za-z0-9 ]{5,40}", name) or key in seen:
                raise ValueError("補充名稱無法比對或與既有名稱衝突")
        seen.add(key)
    if not pack.get("notices", {}).get("Homebrew Cask") or "國家教育研究院" not in pack["source"]:
        raise ValueError("缺少詞源授權或出處")
    if pack["version"] <= old["version"]:
        raise ValueError("版本必須比上版新")


if __name__ == "__main__":
    check(*(json.loads(Path(path).read_text(encoding="utf-8")) for path in sys.argv[1:]))
