"""中国版ワイルドリフトの勝率を取得して _site/data.json を作る"""
import json, os, urllib.request

STATS = "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2"
HEROES_CN = "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js"
HEROES_JA = "https://ry2x.github.io/WildRift-Champs/hero.json"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8-sig")
    return json.loads(text[text.index(min((c for c in "{[" if c in text), key=text.index)):].rstrip().rstrip(";"))


def names(icons):
    out = {}
    try:
        for hid, h in get(HEROES_CN)["heroList"].items():
            key = str(h.get("heroId", hid))
            out[key] = h.get("name", hid)
            if str(h.get("avatar", "")).startswith("http"):
                icons[key] = h["avatar"].replace("http://", "https://")
    except Exception as e:
        print("中国語の名前を取得できません:", e)
    try:  # 日本語名があれば上書き
        data = get(HEROES_JA)
        for h in (data.values() if isinstance(data, dict) else data):
            if h.get("hero_id") and h.get("name"):
                out[str(h["hero_id"])] = h["name"]
    except Exception as e:
        print("日本語の名前を取得できません:", e)
    return out


def percent(value):
    text = str(value).strip()
    if text.endswith("%"):
        return round(float(text[:-1]), 2)
    number = float(text)
    return round(number * 100 if number <= 1 else number, 2)


def pick(row, *keys):
    for k in keys:
        if row.get(k) not in (None, ""):
            return row[k]
    raise KeyError(f"項目がありません {keys}: {row}")


def convert(raw, name_map, icons):
    stats, date = {}, ""
    for rank, lanes in raw["data"].items():
        for lane, rows in lanes.items():
            for r in rows:
                hid = str(r["hero_id"])
                date = max(date, str(r.get("dtstatdate", "")))
                stats.setdefault(str(rank), {}).setdefault(str(lane), []).append({
                    "id": hid,
                    "name": name_map.get(hid, hid),
                    "win": percent(pick(r, "win_rate", "win_rate_percent", "win")),
                    "pick": percent(pick(r, "appear_rate", "appear_rate_percent", "pick")),
                    "ban": percent(pick(r, "forbid_rate", "forbid_rate_percent", "ban")),
                })
    if not stats:
        raise SystemExit("データが空です")
    return {"date": date, "stats": stats, "icons": icons}


if __name__ == "__main__":
    icons = {}
    name_map = names(icons)
    result = convert(get(STATS), name_map, icons)
    os.makedirs("_site", exist_ok=True)
    with open("_site/data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print("OK", result["date"], "icons", len(icons))
