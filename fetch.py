"""中国版ワイルドリフトの勝率を取得して _site/data.json を作る"""
import json, os, time, urllib.request

STATS = "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2"
HEROES_CN = "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js"
HEROES_JA = "https://ry2x.github.io/WildRift-Champs/hero.json"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):  # 中国のサーバーは時々タイムアウトする
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8-sig")
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(10)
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
    try:  # 漢字のまま残った名前は Riot 公式データ(Data Dragon)で日本語にする
        dd = "https://ddragon.leagueoflegends.com"
        ver = get(dd + "/api/versions.json")[0]
        zh = get(f"{dd}/cdn/{ver}/data/zh_CN/champion.json")["data"]
        ja = get(f"{dd}/cdn/{ver}/data/ja_JP/champion.json")["data"]
        table = {c[k]: ja[cid]["name"] for cid, c in zh.items() if cid in ja for k in ("name", "title")}
        for hid, name in out.items():
            out[hid] = table.get(name, name)
    except Exception as e:
        print("公式の名前を取得できません:", e)
    return out


def build_links(result):
    """各チャンピオンのビルド紹介ページ(外部サイト)で、開けるURLを調べる"""
    import re
    links = {}
    try:
        dd = "https://ddragon.leagueoflegends.com"
        ver = get(dd + "/api/versions.json")[0]
        ja = get(f"{dd}/cdn/{ver}/data/ja_JP/champion.json")["data"]
        en = get(f"{dd}/cdn/{ver}/data/en_US/champion.json")["data"]
        ids = {c["name"]: cid for cid, c in ja.items()}
    except Exception as e:
        print("ビルドリンクを作れません:", e)
        return links
    names_by_id = {r["id"]: r["name"] for x in result["stats"].values() for rows in x.values() for r in rows}
    missing = []
    for hid, name in names_by_id.items():
        cid = ids.get(name)
        if not cid:
            missing.append(name)
            continue
        slugs = [re.sub(r"[^a-z0-9]+", "-", en[cid]["name"].lower()).strip("-"),
                 re.sub(r"[^a-z0-9]", "", en[cid]["name"].lower()), cid.lower()]
        for slug in dict.fromkeys(slugs):
            url = "https://www.riftpatchnotes.com/champion/" + slug
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "wr-stats link check"})
                with urllib.request.urlopen(req, timeout=20):
                    links[hid] = url
                    break
            except Exception:
                pass
        else:
            missing.append(name)
    print("ビルドリンク:", len(links), "なし:", missing)
    return links


def lane_icons():
    """公式のロールアイコンを取得。5個そろう組だけを使う"""
    wiki = "https://wiki.leagueoflegends.com/en-us/Special:FilePath/{}_icon_WR.png"
    cd = ("https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-clash/global/default/"
          "assets/images/position-selector/positions/icon-position-{}.png")
    sets = {
        "wildrift": {"2": ["Baron", "Top"], "5": ["Jungle"], "1": ["Mid"], "3": ["Duo", "Dragon"], "4": ["Support"]},
        "lol": {"2": ["top"], "5": ["jungle"], "1": ["middle"], "3": ["bottom"], "4": ["utility"]},
    }
    for kind, lanes in sets.items():
        found = {}
        for lane, candidates in lanes.items():
            for c in candidates:
                url = (wiki if kind == "wildrift" else cd).format(c)
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "wr-stats fan site"})
                    with urllib.request.urlopen(req, timeout=30) as r:
                        body = r.read()
                    if body.startswith(b"\x89PNG"):
                        found[lane] = body
                        break
                except Exception as e:
                    print("アイコン取得失敗:", url, e)
        if len(found) == 5:
            os.makedirs("_site", exist_ok=True)
            for lane, body in found.items():
                with open(f"_site/lane{lane}.png", "wb") as f:
                    f.write(body)
            return kind
    return ""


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
    try:
        raw = get(STATS)
    except OSError as e:  # 取得できない日は、公開中の前回データをそのまま使う
        print("::warning::中国サーバーに接続できないため前回のデータを使います:", e)
        result = get("https://wrstats-jp.github.io/wr-stats/data.json")
        icons = result.get("icons", {})
    else:
        icons = {}
        name_map = names(icons)
        result = convert(raw, name_map, icons)
        left = {r["name"] for x in result["stats"].values() for rows in x.values() for r in rows
                if not any("\u3040" <= ch <= "\u30ff" for ch in r["name"])}
        print("未翻訳:", sorted(left))
    os.makedirs("_site", exist_ok=True)
    result["links"] = build_links(result)
    result["lane_icons"] = lane_icons()
    print("レーンアイコン:", result["lane_icons"] or "自作のまま")
    with open("_site/data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print("OK", result["date"], "icons", len(icons))
