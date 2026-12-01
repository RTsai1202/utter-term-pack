"""公開詞源補充：只讀公開名稱，維持 Utter 詞包既有格式。"""
import csv
import gzip
import time
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

CASK_URL = "https://formulae.brew.sh/api/cask.json"
NAER_URL = "https://opendata.naer.edu.tw/" + urllib.parse.quote(
    "學術名詞/國家教育研究院-資訊名詞-高中含以下資訊學術名詞.csv"
)
POPULAR_URL = "https://formulae.brew.sh/api/analytics/cask-install/365d.json"
ATTRIBUTION = ("Homebrew Cask (BSD-2-Clause), https://github.com/Homebrew/homebrew-cask; "
               "國家教育研究院，資訊名詞－高中含以下資訊學術名詞，政府資料開放授權條款第1版，"
               "https://data.gov.tw/dataset/15407")


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "UtterTermPack/1.0", "Accept-Encoding": "gzip"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                data = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
                return data.decode("utf-8-sig")
        except (OSError, EOFError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def supplement(entries, casks, terminology, analytics, limit):
    names = {row["t"]: row for row in entries}
    keys = {name.replace(" ", "").lower() for name in names}
    installs = {row["cask"]: int(row["count"].replace(",", "")) for row in analytics["items"]}
    if len(installs) < 1000:
        raise ValueError("Homebrew 安裝統計不完整")
    base_count = len(entries)
    eligible = []
    for item in casks:
        token = item["token"]
        if item.get("disabled") or token.startswith("font-") or installs.get(token, 0) < 500:
            continue
        name = item["name"][0].strip()
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ]{4,39}", name)
                or not re.search("[A-Za-z]", name)
                or re.search(r"\b(Beta|Nightly|Canary|PTB)\b", name, re.I)):
            continue
        eligible.append((-installs[token], name))
    for _, name in sorted(eligible):
        if len(entries) >= limit:
            break
        key = name.replace(" ", "").lower()
        if key in keys:
            continue
        keys.add(key)
        row = {"t": name, "c": "application", "zh": []}
        entries.append(row)
        names[name] = row

    # 教材只補有第二個來源佐證的中文譯名，不把英文拼字當品牌或錯拼。
    labels_added = 0
    reader = csv.DictReader(io.StringIO(terminology))
    if not {"英文名稱", "中文名稱"}.issubset(reader.fieldnames or []):
        raise ValueError("國教院資訊名詞欄位已變更")
    for row in reader:
        name = re.sub(r"\s*\{[^{}]*\}\s*$", "", row["英文名稱"]).strip()
        if name not in names:
            continue
        labels = names[name]["zh"]
        for part in row["中文名稱"].split("；"):
            label = part.strip()
            if re.fullmatch("[一-鿿]{2,5}", label) and label not in labels:
                labels.append(label)
                labels_added += 1
    return {"wikidata": base_count, "homebrew": len(entries) - base_count, "naerLabels": labels_added}


def enrich(pack, limit):
    casks = json.loads(download(CASK_URL))
    terminology = download(NAER_URL)
    analytics = json.loads(download(POPULAR_URL))
    if len(casks) < 1000 or len(terminology.splitlines()) < 500:
        raise ValueError("公開詞源不完整，保留舊詞包")
    counts = supplement(pack["entries"], casks, terminology, analytics, limit)
    pack["sourceCounts"] = counts
    pack["source"] += "; " + ATTRIBUTION
    pack["notices"] = {"Homebrew Cask": Path(__file__).with_name("Homebrew-Cask-LICENSE.txt").read_text(encoding="utf-8")}
