#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
keiba-g1-news builder (v3.2) — Python標準ライブラリのみ動作（pip不要）

使い方:
  python3 scripts/build.py
    -> data/YYYY/YYYY-MM-DD_slug/input.json を全件ビルドして races/YYYY/YYYY-MM-DD_slug.html を生成
    -> 同時に index.html（最新レース案内＋過去レースのアーカイブ＋成績表）を自動更新

  python3 scripts/build.py data/2026/2026-12-26_hopeful-stakes/input.json
    -> 指定した1レースをビルド＋ index.html を自動更新
"""

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RACES_DIR = ROOT / "races"
TEMPLATE_PATH = ROOT / "template" / "race_v3_2.html"
INDEX_PATH = ROOT / "index.html"
RACE_INFO_PATH = DATA_DIR / "race_info.json"

LANE_MAP = {"内": 0.18, "中": 0.50, "外": 0.80}


def validate_input(data: dict, src: Path) -> None:
    horses = data.get("horses", [])
    n = len(horses)
    if n < 2:
        raise ValueError(f"[{src}] 出走頭数が少なすぎます: {n}")

    nums = [h["num"] for h in horses]
    if sorted(nums) != list(range(1, n + 1)):
        raise ValueError(f"[{src}] 馬番が 1..{n} の連番になっていません: {nums}")

    names = [h["name"] for h in horses]
    if len(set(names)) != n:
        raise ValueError(f"[{src}] 馬名に重複があります")

    sum_a = sum(float(h["sA"]) for h in horses)
    sum_b = sum(float(h["sB"]) for h in horses)
    if not (0.95 <= sum_a <= 1.05):
        raise ValueError(f"[{src}] sA の合計が 1.00 から大きく外れています: {sum_a:.4f}")
    if not (0.95 <= sum_b <= 1.05):
        raise ValueError(f"[{src}] sB の合計が 1.00 から大きく外れています: {sum_b:.4f}")
    if abs(sum_a - 1.0) > 0.002:
        print(f"[WARN] {src}: sA合計={sum_a:.4f} -> 自動正規化します")
    if abs(sum_b - 1.0) > 0.002:
        print(f"[WARN] {src}: sB合計={sum_b:.4f} -> 自動正規化します")

    for h in horses:
        if float(h["sA"]) <= 0 or float(h["sB"]) <= 0:
            raise ValueError(f"[{src}] #{h['num']} {h['name']}: sA/sB に 0 以下が含まれています（最低0.001以上）")
        if float(h["odds"]) <= 1.0:
            raise ValueError(f"[{src}] #{h['num']} {h['name']}: 単勝オッズが不正です: {h['odds']}")


def compute_place_signal(p_lo: list, p_hi: list, top3_q: list[float]) -> list[str]:
    sigs = []
    for lo, hi, t3 in zip(p_lo, p_hi, top3_q):
        if lo is None or hi is None or float(lo) <= 0:
            sigs.append("中立")
            continue
        mid = (float(lo) + float(hi)) / 2.0
        implied = 0.80 / mid
        ratio = implied / t3 if t3 > 0 else 1.0
        if ratio >= 1.18:
            sigs.append("厚い")
        elif ratio <= 0.82:
            sigs.append("薄い")
        else:
            sigs.append("中立")
    return sigs


def benter_precompute(probs: list[float], lam: float = 0.81, gam: float = 0.65) -> dict:
    n = len(probs)
    p2 = [p ** lam for p in probs]
    p3 = [p ** gam for p in probs]
    s2 = sum(p2)
    s3 = sum(p3)

    top3 = [0.0] * n
    umaren = {}
    wide = {}
    trio = {}

    for i in range(n):
        pi = probs[i]
        d2 = s2 - p2[i]
        p3i = p3[i]
        for j in range(n):
            if j == i:
                continue
            pij = pi * (p2[j] / d2)
            pair_key = (i, j) if i < j else (j, i)
            umaren[pair_key] = umaren.get(pair_key, 0.0) + pij
            d3 = s3 - p3i - p3[j]
            for k in range(n):
                if k == i or k == j:
                    continue
                pijk = pij * (p3[k] / d3)
                top3[i] += pijk
                top3[j] += pijk
                top3[k] += pijk
                for x, y in ((i, j), (i, k), (j, k)):
                    pk = (x, y) if x < y else (y, x)
                    wide[pk] = wide.get(pk, 0.0) + pijk
                tk = tuple(sorted((i, j, k)))
                trio[tk] = trio.get(tk, 0.0) + pijk

    uma_flat = [round(umaren.get((i, j), 0.0), 6) for i in range(n) for j in range(i + 1, n)]
    wide_flat = [round(wide.get((i, j), 0.0), 6) for i in range(n) for j in range(i + 1, n)]
    trio_flat = [
        round(trio.get((i, j, k), 0.0), 6)
        for i in range(n)
        for j in range(i + 1, n)
        for k in range(j + 1, n)
    ]

    return {
        "win": [round(x, 6) for x in probs],
        "top3": [round(x, 6) for x in top3],
        "umaren": uma_flat,
        "wide": wide_flat,
        "trio": trio_flat,
        "_raw": (probs, top3, umaren, wide, trio),
    }


def calc_adjusted(q: list[float], sA: list[float], sB: list[float], wA: float, wB: float, k: float, cap: tuple[float, float]) -> list[float]:
    m_raw = [wA * a + wB * b for a, b in zip(sA, sB)]
    m_sum = sum(m_raw)
    m = [x / m_sum for x in m_raw]
    lo, hi = cap
    r = [min(hi, max(lo, (mi / qi) ** k)) for mi, qi in zip(m, q)]
    a_raw = [qi * ri for qi, ri in zip(q, r)]
    a_sum = sum(a_raw)
    return [x / a_sum for x in a_raw]


def generate_trajectories(horses: list[dict], key: str) -> dict:
    n = len(horses)
    by_lane = {"内": [], "中": [], "外": []}
    for h in horses:
        spec = h[key]
        lp = spec[3] if len(spec) >= 4 and spec[3] in LANE_MAP else "中"
        by_lane[lp].append(h["num"])

    lane_target = {}
    for lkey, nums in by_lane.items():
        base = LANE_MAP[lkey]
        cnt = len(nums)
        spread = 0.24 if lkey == "中" else 0.18
        for idx, num in enumerate(nums):
            off = (idx / max(1, cnt - 1) - 0.5) * spread if cnt > 1 else 0.0
            lane_target[num] = round(max(0.08, min(0.92, base + off)), 2)

    out = {}
    for h in horses:
        num = h["num"]
        er, c4, fr, lp = h[key]
        p_e = -(float(er) - 1.0) * 1.45
        p_m = p_e * 1.05
        p_4 = -(float(c4) - 1.0) * 1.35
        p_s = p_4 * 0.45 + (-(float(fr) - 1.0) * 1.30) * 0.55
        p_f = -(float(fr) - 1.0) * 1.35

        l_gate = round(0.10 + ((num - 1) / max(1, n - 1)) * 0.80, 2)
        l_t = lane_target[num]
        l_early = round(l_gate * 0.55 + l_t * 0.45, 2)
        l_mid = round(l_gate * 0.30 + l_t * 0.70, 2)
        l_c4 = round(l_t * 0.95, 2)
        l_str = round(min(0.93, l_t + (0.05 if lp == "外" else 0.0)), 2)

        out[str(num)] = {
            "p": [0.0, round(p_e, 1), round(p_m, 1), round(p_4, 1), round(p_s, 1), round(p_f, 1)],
            "l": [l_gate, l_early, l_mid, l_c4, l_str, l_str],
        }
    return out


def exact_portfolio_stats(mode_raw: tuple, q_raw: tuple, bets: list[dict], lam: float = 0.81, gam: float = 0.65) -> dict:
    p, top3, uma, wide, trio = mode_raw
    pq, t3q, umaq, wideq, trioq = q_raw
    n = len(p)
    p2 = [x ** lam for x in p]
    p3 = [x ** gam for x in p]
    s2 = sum(p2)
    s3 = sum(p3)
    tot = sum(int(b["stake"]) for b in bets)
    all_real = all(b.get("odds") is not None for b in bets)

    hit_p = 0.0
    prof_p = 0.0
    exp_ret = 0.0
    for i in range(n):
        d2 = s2 - p2[i]
        for j in range(n):
            if j == i:
                continue
            pij = p[i] * (p2[j] / d2)
            d3 = s3 - p3[i] - p3[j]
            for k in range(n):
                if k == i or k == j:
                    continue
                pijk = pij * (p3[k] / d3)
                t3 = {i + 1, j + 1, k + 1}
                t2 = {i + 1, j + 1}
                hit_any = False
                ret = 0.0
                for b in bets:
                    bt, cb, st, od = b["type"], b["nums"], b["stake"], b.get("odds")
                    hit = False
                    if bt == "win":
                        hit = (i + 1) == cb[0]
                    elif bt == "place":
                        hit = cb[0] in t3
                    elif bt == "umaren":
                        hit = set(cb) == t2
                    elif bt == "wide":
                        hit = set(cb).issubset(t3)
                    elif bt == "trio":
                        hit = set(cb) == t3
                    if hit:
                        hit_any = True
                        if od is not None:
                            ret += st * float(od)
                if hit_any:
                    hit_p += pijk
                if all_real and ret >= tot:
                    prof_p += pijk
                if all_real:
                    exp_ret += pijk * ret

    gap_sum = 0.0
    for b in bets:
        bt, cb, st = b["type"], b["nums"], b["stake"]
        if bt == "win":
            pr, prq = p[cb[0] - 1], pq[cb[0] - 1]
        elif bt == "place":
            pr, prq = top3[cb[0] - 1], t3q[cb[0] - 1]
        elif bt == "umaren":
            pk = tuple(sorted(x - 1 for x in cb))
            pr, prq = uma[pk], umaq[pk]
        elif bt == "wide":
            pk = tuple(sorted(x - 1 for x in cb))
            pr, prq = wide[pk], wideq[pk]
        else:
            tk = tuple(sorted(x - 1 for x in cb))
            pr, prq = trio[tk], trioq[tk]
        gap_sum += st * (pr / prq if prq > 0 else 1.0)

    return {
        "totStake": tot,
        "allReal": all_real,
        "hitProb": round(hit_p, 4),
        "profitProb": round(prof_p, 4) if all_real else None,
        "expRet": round(exp_ret, 1) if all_real else None,
        "roi": round(exp_ret / tot, 4) if (all_real and tot > 0) else None,
        "avgGap": round(gap_sum / tot, 3) if tot > 0 else 1.0,
    }


def auto_portfolio(mode_raw: tuple, q_raw: tuple, known_odds: dict, win_odds: list[float]) -> list[dict]:
    """input.json に portfolios が省略された場合の固定ルール自動生成（5,000円・5点）"""
    p, top3, uma, wide, trio = mode_raw
    pq, t3q, umaq, wideq, trioq = q_raw
    n = len(p)
    top_idxs = sorted(range(n), key=lambda i: p[i], reverse=True)[:8]

    win_cands = []
    for i in top_idxs:
        gap = p[i] / pq[i] if pq[i] > 0 else 1.0
        if p[i] >= 0.06:
            win_cands.append((gap * 1.2 + p[i] * 1.5, i + 1, win_odds[i], gap))
    win_cands.sort(reverse=True)

    wide_cands = []
    for idx_a in range(len(top_idxs)):
        for idx_b in range(idx_a + 1, len(top_idxs)):
            i, j = sorted((top_idxs[idx_a], top_idxs[idx_b]))
            pr, prq = wide[(i, j)], wideq[(i, j)]
            gap = pr / prq if prq > 0 else 1.0
            key = f"{i+1}-{j+1}"
            od = known_odds.get("wide", {}).get(key)
            if pr >= 0.02:
                wide_cands.append((gap + (0.15 if od is not None else 0.0), [i + 1, j + 1], od, gap))
    wide_cands.sort(reverse=True)

    trio_pool = top_idxs[:6]
    trio_cands = []
    for a in range(len(trio_pool)):
        for b in range(a + 1, len(trio_pool)):
            for c in range(b + 1, len(trio_pool)):
                i, j, k = sorted((trio_pool[a], trio_pool[b], trio_pool[c]))
                pr, prq = trio[(i, j, k)], trioq[(i, j, k)]
                gap = pr / prq if prq > 0 else 1.0
                key = f"{i+1}-{j+1}-{k+1}"
                od = known_odds.get("trio", {}).get(key)
                if pr >= 0.003:
                    trio_cands.append((gap + (0.2 if od is not None else 0.0), [i + 1, j + 1, k + 1], od, gap))
    trio_cands.sort(reverse=True)

    bets = []
    for (role, cls, st), cand in zip([("本線①", "role-main", 1500), ("本線②", "role-main", 1200)], win_cands[:2]):
        bets.append({"role": role, "roleCls": cls, "type": "win", "nums": [cand[1]], "stake": st, "odds": cand[2],
                     "note": f"固定ルール選定（市場比 ×{cand[3]:.2f}）。"})
    for (role, st), cand in zip([("妙味①", 1000), ("妙味②", 800)], wide_cands[:2]):
        bets.append({"role": role, "roleCls": "role-val", "type": "wide", "nums": cand[1], "stake": st, "odds": cand[2],
                     "note": f"固定ルール選定（市場比 ×{cand[3]:.2f}）。"})
    if trio_cands:
        cand = trio_cands[0]
        bets.append({"role": "一発枠", "roleCls": "role-bom", "type": "trio", "nums": cand[1], "stake": 500, "odds": cand[2],
                     "note": f"固定ルール選定（市場比 ×{cand[3]:.2f}）。"})
    return bets


def default_modes(meta: dict, b_modes: dict, n: int, texts: dict) -> dict:
    """input.json に modes が無い場合の自動生成。文章（title/lead）だけ modesText で上書きできる。
    数値（勝率など）を含む定型文はここで計算値から作るので、LLMに数字を書かせない。"""
    wa = round(float(meta.get("wA_std", 0.6)) * 100)
    wb = round(float(meta.get("wB_std", 0.4)) * 100)
    lz = meta.get("lapZones", {})
    la = str(lz.get("A", {}).get("label", "型A")).replace("型A：", "").replace("型A:", "")
    lb = str(lz.get("B", {}).get("label", "型B")).replace("型B：", "").replace("型B:", "")
    odds_txt = f'{meta.get("oddsLabel", "前日")}（{meta.get("oddsTime", "")}）オッズ'

    def top4(mk):
        p = b_modes[mk]["_raw"][0]
        return [i + 1 for i in sorted(range(n), key=lambda i: p[i], reverse=True)[:4]]

    def tx(mk, key, default):
        return (texts.get(mk) or {}).get(key) or default

    # meta.provisional（文字列）があるときは「暫定版」と明記する。完全版ではこの項目を消す。
    prov = meta.get("provisional")
    prov_chip = ["📝 暫定版"] if prov else []
    prov_banner = f"📝 <strong>暫定版：</strong>{html.escape(str(prov))}。<br>" if prov else ""

    return {
        "std": {
            "btnTitle": "⚖️ AI標準バランス", "btnSub": f"A {wa}% : B {wb}%",
            "badge": f"⚖️ AI標準 ({wa}:{wb})", "badgeCls": "mb-std", "heroCls": "",
            "chips": prov_chip + [f"⚖️ AI標準 (A{wa}:B{wb} / k={meta.get('k', 0.3)})", f"🏟️ {meta.get('courseDesc', '')}", "💰 予算 5,000円"],
            "title": tx("std", "title", f"{meta.get('raceName', '')}<br>AI標準の見立て"),
            "lead": tx("std", "lead", ""),
            "pickCaption": "AI標準の上位4頭（タップで新聞詳細へ）", "heroNums": top4("std"),
            "lapNote": f"⚖️ <strong>AI標準（A {wa}% : B {wb}%）適用中：</strong>型A（{html.escape(la)}）と型B（{html.escape(lb)}）を {wa}:{wb} で混ぜた見立てです。上のスイッチで「もし型Aなら／型Bなら」に切り替えられます。",
            "portBanner": prov_banner + f"⚖️ <strong>【公式検証対象】AI標準モードの5,000円・5点：</strong>固定ルールで自動選定（{html.escape(odds_txt)}で計算）。",
            "portBannerStyle": "background:#F0FDFA;color:#115E59;border:1px solid #99F6E4;",
        },
        "A": {
            "btnTitle": f"🔥 型A：{la[:8]}", "btnSub": "条件付き 100:0",
            "badge": f"🔥 型A：{la} (100:0)", "badgeCls": "mb-A", "heroCls": "theme-A",
            "chips": prov_chip + [f"🔥 もし型A（{la}）なら", "📏 答え合わせ基準は展開欄", "💰 予算 5,000円"],
            "title": tx("A", "title", f"もし型A（{la}）になったら？"),
            "lead": tx("A", "lead", ""),
            "pickCaption": "型Aで浮上する上位4頭（タップで新聞詳細へ）", "heroNums": top4("A"),
            "lapNote": f"🔥 <strong>型A（{html.escape(la)}・100:0）を適用中：</strong>この展開になった場合だけを想定した条件付きの見立てです。",
            "portBanner": prov_banner + "🔥 <strong>【シミュレーション用】型Aの5,000円・5点：</strong>固定ルールで自動選定。",
            "portBannerStyle": "background:#FFFBEB;color:#92400E;border:1px solid #FCD34D;",
        },
        "B": {
            "btnTitle": f"🐎 型B：{lb[:8]}", "btnSub": "条件付き 0:100",
            "badge": f"🐎 型B：{lb} (0:100)", "badgeCls": "mb-B", "heroCls": "theme-B",
            "chips": prov_chip + [f"🐎 もし型B（{lb}）なら", "📏 答え合わせ基準は展開欄", "💰 予算 5,000円"],
            "title": tx("B", "title", f"もし型B（{lb}）になったら？"),
            "lead": tx("B", "lead", ""),
            "pickCaption": "型Bで浮上する上位4頭（タップで新聞詳細へ）", "heroNums": top4("B"),
            "lapNote": f"🐎 <strong>型B（{html.escape(lb)}・0:100）を適用中：</strong>この展開になった場合だけを想定した条件付きの見立てです。",
            "portBanner": prov_banner + "🐎 <strong>【シミュレーション用】型Bの5,000円・5点：</strong>固定ルールで自動選定。",
            "portBannerStyle": "background:#EFF6FF;color:#1E40AF;border:1px solid #93C5FD;",
        },
    }


def build_race(input_path: Path) -> Path:
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    validate_input(data, input_path)

    meta = data["meta"]
    horses_in = sorted(data["horses"], key=lambda x: x["num"])
    k = float(meta.get("k", 0.3))
    cap_list = meta.get("cap", [0.5, 1.5])
    cap = (float(cap_list[0]), float(cap_list[1]))
    wA_std = float(meta.get("wA_std", 0.6))
    wB_std = float(meta.get("wB_std", 0.4))

    odds_win = [float(h["odds"]) for h in horses_in]
    p_lo = [h.get("pLo") for h in horses_in]
    p_hi = [h.get("pHi") for h in horses_in]
    sA_raw = [float(h["sA"]) for h in horses_in]
    sB_raw = [float(h["sB"]) for h in horses_in]
    sA = [x / sum(sA_raw) for x in sA_raw]
    sB = [x / sum(sB_raw) for x in sB_raw]

    inv_sum = sum(1.0 / o for o in odds_win)
    q = [(1.0 / o) / inv_sum for o in odds_win]

    b_q = benter_precompute(q)
    mode_weights = {"A": (1.0, 0.0), "std": (wA_std, wB_std), "B": (0.0, 1.0)}
    b_modes = {}
    for mk, (wa, wb) in mode_weights.items():
        adj = calc_adjusted(q, sA, sB, wa, wb, k, cap)
        b_modes[mk] = benter_precompute(adj)

    auto_place_sigs = compute_place_signal(p_lo, p_hi, b_q["_raw"][1])

    horses_out = []
    for idx, h in enumerate(horses_in):
        ped = h["pedigree"]
        ped_note = ped.get("note", "取得不可")
        ped_missing = ped_note in ("", None, "取得不可")
        js = h["jockeyStats"]
        sat_raw = js.get("satRecord", "取得不可")
        is_other = "騎乗なし" in sat_raw or "他場騎乗" in sat_raw
        sat_wins = 0
        wm = re.match(r"^(\d+)-", sat_raw)
        if wm:
            sat_wins = int(wm.group(1))
        sat_disp = sat_raw if not is_other else (sat_raw if "他場" in sat_raw else re.sub(r"0-0-0-0（騎乗なし・?(.*?)）", r"他場騎乗（\1）", sat_raw))

        horses_out.append({
            "waku": h["waku"],
            "num": h["num"],
            "name": h["name"],
            "shortName": h.get("shortName", h["name"][:3]),
            "jockey": h["jockey"],
            "jockeyChange": bool(h.get("jockeyChange", False)),
            "mark": h.get("mark", ""),
            "odds": float(h["odds"]),
            "pLo": float(h["pLo"]) if h.get("pLo") is not None else 0.0,
            "pHi": float(h["pHi"]) if h.get("pHi") is not None else 0.0,
            "placeSig": h.get("placeSig") or auto_place_sigs[idx],
            "sA": round(sA[idx], 4),
            "sB": round(sB[idx], 4),
            "style": h.get("style", "先行"),
            "lapTag": h.get("lapTag", ""),
            "train": h.get("train", "取得不可"),
            "wt": h.get("wt", "対象外"),
            "short": h.get("short", ""),
            "weak": h.get("weak", ""),
            "pedigree": {
                "sire": ped.get("sire", "取得不可"),
                "bms": ped.get("bms", "取得不可"),
                "dam": ped.get("dam", "取得不可"),
                "note": "データ少（産駒母数不足）" if ped_missing else ped_note,
                "missing": ped_missing,
            },
            "jockeyStats": {
                "period": js.get("period", "取得不可"),
                "starts": int(js.get("starts") or 0),
                "winRate": float(js.get("winRate") or 0.0),
                "top3Rate": float(js.get("top3Rate") or 0.0),
                "lowSample": int(js.get("starts") or 0) < 30,
                "satRecord": sat_disp,
                "isOtherVenue": is_other,
                "satHot": (not is_other) and sat_wins >= 2,
            },
            "runs": h.get("runs", []),
        })

    known_odds = data.get("knownOdds", {"wide": {}, "umaren": {}, "trio": {}})
    portfolios_in = data.get("portfolios", {})
    portfolios_out = {}
    for mk in ("std", "A", "B"):
        bets = portfolios_in.get(mk)
        if not bets:
            bets = auto_portfolio(b_modes[mk]["_raw"], b_q["_raw"], known_odds, odds_win)
        portfolios_out[mk] = {
            "bets": bets,
            "stats": exact_portfolio_stats(b_modes[mk]["_raw"], b_q["_raw"], bets),
        }

    sim_in = data["sim"]
    dist_max = int(meta["distance"])
    sim_keys = sim_in.get("keys") or [
        0, round(dist_max * 0.25), round(dist_max * 0.50), round(dist_max * 0.75), round(dist_max * 0.89), dist_max
    ]
    stages = sim_in.get("stages") or [
        {"label": "スタート", "dist": 0},
        {"label": "向正面", "dist": round(dist_max * 0.33)},
        {"label": "3〜4角", "dist": round(dist_max * 0.63)},
        {"label": "直線", "dist": round(dist_max * 0.86)},
        {"label": "ゴール", "dist": dist_max},
    ]

    race_data = {
        "version": data.get("version", "v3.2"),
        "meta": meta,
        "modes": data.get("modes") or default_modes(meta, b_modes, len(horses_in), data.get("modesText", {})),
        "horses": horses_out,
        "probs": {
            "q": {kk: vv for kk, vv in b_q.items() if not kk.startswith("_")},
            "A": {kk: vv for kk, vv in b_modes["A"].items() if not kk.startswith("_")},
            "std": {kk: vv for kk, vv in b_modes["std"].items() if not kk.startswith("_")},
            "B": {kk: vv for kk, vv in b_modes["B"].items() if not kk.startswith("_")},
        },
        "knownOdds": known_odds,
        "portfolios": portfolios_out,
        "spotlights": data["spotlights"],
        "sim": {
            "keys": sim_keys,
            "stages": stages,
            "focusNums": sim_in["focusNums"],
            "starNums": sim_in["starNums"],
            "traj": {
                "A": generate_trajectories(horses_in, "simA"),
                "B": generate_trajectories(horses_in, "simB"),
            },
            "commentary": sim_in["commentary"],
        },
    }

    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        tpl = f.read()

    page_title = ("【暫定版】" if meta.get("provisional") else "") + f"{meta['raceName']} 予想新聞＆馬券診断（{race_data['version']}）"
    payload = json.dumps(race_data, ensure_ascii=False, separators=(",", ":"))
    out_html = tpl.replace("__PAGE_TITLE__", html.escape(page_title)).replace("__RACE_DATA_JSON__", payload)

    year = input_path.parent.parent.name
    slug = input_path.parent.name
    out_dir = RACES_DIR / year
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{slug}.html"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(out_html)

    print(f"[OK] Built {out_path.relative_to(ROOT)} ({len(out_html):,} bytes)")
    return out_path


CIRCLED = "⓪①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱"


def settle_result(inp: dict, res: dict) -> dict:
    """result.json に finishOrder（1〜3着の馬番）と payouts（100円あたり払戻）があれば、
    input.json の AI標準5点（固定ルール）で投資・払戻・勝ち馬のAI/市場比を自動計算して補う。
    result.json 側に手で書いた値があればそちらを優先する。"""
    order = res.get("finishOrder")
    if not order or len(order) < 3:
        return res
    out = dict(res)
    meta = inp["meta"]
    hs = sorted(inp["horses"], key=lambda x: x["num"])
    by_num = {h["num"]: h for h in hs}
    odds = [float(h["odds"]) for h in hs]
    inv = sum(1.0 / o for o in odds)
    q = [(1.0 / o) / inv for o in odds]
    sA_raw = [float(h["sA"]) for h in hs]; sB_raw = [float(h["sB"]) for h in hs]
    sA = [x / sum(sA_raw) for x in sA_raw]; sB = [x / sum(sB_raw) for x in sB_raw]
    cap_l = meta.get("cap", [0.5, 1.5])
    adj = calc_adjusted(q, sA, sB, float(meta.get("wA_std", 0.6)), float(meta.get("wB_std", 0.4)),
                        float(meta.get("k", 0.3)), (float(cap_l[0]), float(cap_l[1])))
    bets = (inp.get("portfolios") or {}).get("std") or auto_portfolio(
        benter_precompute(adj)["_raw"], benter_precompute(q)["_raw"], inp.get("knownOdds", {}), odds)
    pay = res.get("payouts", {})
    top3 = set(order[:3])

    def lookup(kind, nums):
        tbl = pay.get(kind, {})
        key = "-".join(str(x) for x in sorted(nums))
        v = tbl.get(key, tbl.get(str(nums[0])) if len(nums) == 1 else None)
        return float(v) if v is not None else None

    stake = 0; payout = 0; hits = []
    for b in bets:
        st = int(b["stake"]); stake += st; nums = list(b["nums"])
        hit = (b["type"] == "win" and nums[0] == order[0]) or \
              (b["type"] == "wide" and set(nums) <= top3) or \
              (b["type"] == "trio" and set(nums) == top3)
        if hit:
            per100 = lookup(b["type"], nums)
            if per100 is not None:
                payout += int(round(st / 100 * per100)); hits.append(f'{ {"win":"単勝","wide":"ワイド","trio":"3連複"}[b["type"]] }{"-".join(str(x) for x in nums)}')
    w = order[0]
    out.setdefault("stake", stake)
    out.setdefault("payout", payout)
    out.setdefault("winnerNum", w)
    out.setdefault("winnerName", by_num[w]["name"] if w in by_num else "")
    if w in by_num:
        i = hs.index(by_num[w])
        out.setdefault("winnerRatio", round(adj[i] / q[i], 2))
    out.setdefault("finishTop3", " - ".join(f'{CIRCLED[n] if n < len(CIRCLED) else n}{by_num[n]["name"] if n in by_num else ""}' for n in order[:3]))
    honmei = next((h for h in hs if h.get("mark") == "◎"), None)
    if honmei and "honmei" not in out:
        fin = res.get("honmeiFinish")
        pos = (order.index(honmei["num"]) + 1) if honmei["num"] in order else None
        txt = f'{CIRCLED[honmei["num"]]}{honmei["name"]}'
        out["honmei"] = txt + (f"（{pos}着）" if pos else (f"（{fin}）" if fin else "（着外）"))
    if hits and "note" not in out:
        out["note"] = "的中：" + "、".join(hits)
    return out


def load_race_info() -> list[dict]:
    if not RACE_INFO_PATH.exists():
        return []
    with open(RACE_INFO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def find_race_info(race_name: str, infos: list[dict]) -> dict:
    """レース名（「第43回 ホープフルS」など）から、表紙に載せるレース紹介を探す。無ければ空。"""
    for info in infos:
        if any(m in race_name for m in info["match"]):
            return info
    print(f"[WARN] {RACE_INFO_PATH.name} に「{race_name}」の紹介がありません（表紙は紹介なしで表示）")
    return {}


def race_info_html(info: dict) -> str:
    if not info:
        return ""
    course = info["course"]
    kind = "dirt" if course.startswith("ダ") else ("jump" if course.startswith("障") else "turf")
    return (
        f'<div class="info-chips"><span class="chip chip-{kind}">{html.escape(course)}</span>'
        f'<span class="chip">{html.escape(info["cond"])}</span>'
        f'<span class="chip">{html.escape(info["org"])}</span></div>'
        f'<div class="info-desc">{html.escape(info["desc"])}</div>'
    )


def build_index() -> None:
    infos = load_race_info()
    entries = []
    # input.json があるレース（予想HTMLあり）に加え、result.json だけの参考レース
    # （旧ルール期のアーカイブ）も一覧に載せる。
    race_dirs = sorted(
        {p.parent for p in DATA_DIR.glob("*/*/input.json")}
        | {p.parent for p in DATA_DIR.glob("*/*/result.json")},
        key=lambda d: (d.parent.name, d.name),
        reverse=True,
    )
    for race_dir in race_dirs:
        year = race_dir.parent.name
        slug = race_dir.name
        input_path = race_dir / "input.json"
        res_path = race_dir / "result.json"
        res = None
        if res_path.exists():
            with open(res_path, "r", encoding="utf-8") as f:
                res = json.load(f)
        if input_path.exists():
            with open(input_path, "r", encoding="utf-8") as f:
                inp_full = json.load(f)
            meta = inp_full["meta"]
            href = f"races/{year}/{slug}.html"
            if res:
                res = settle_result(inp_full, res)
        else:
            meta = {
                "date": (res or {}).get("date", slug[:10]).replace("-", "/"),
                "raceName": (res or {}).get("raceName", slug),
                "courseDesc": (res or {}).get("venue", ""),
                "grade": (res or {}).get("grade", "重賞"),
            }
            href = None  # 予想HTMLなし（結果のみの参考アーカイブ）
        entries.append({
            "year": year,
            "slug": slug,
            "href": href,
            "date": meta.get("date", slug[:10].replace("-", "/")),
            "raceName": meta["raceName"],
            "courseDesc": meta.get("courseDesc", ""),
            "grade": meta.get("grade", "重賞"),
            "provisional": bool(meta.get("provisional")),
            "info": find_race_info(meta["raceName"], infos),
            "res": res,
        })

    off = [e["res"] for e in entries if e["res"] and e["res"].get("officialCounted")]
    tot_stake = sum(r.get("stake", 0) for r in off)
    tot_pay = sum(r.get("payout", 0) for r in off)
    roi = (tot_pay / tot_stake * 100) if tot_stake > 0 else None
    ratios = [r["winnerRatio"] for r in off if r.get("winnerRatio") is not None]
    avg_ratio = (sum(ratios) / len(ratios)) if ratios else None

    # 発走前（result.json 未確定）のレースが複数あれば全部カードで出す（土日開催・同日2レース対応）。
    # 無ければ予想HTMLのある直近1レースを出す。日付・フォルダ名の昇順（発走順）で並べる。
    live = [e for e in entries if e["href"] and not (e["res"] and e["res"].get("status") == "finished")]
    if live:
        featured = sorted(live, key=lambda e: e["slug"])
    else:
        featured = [e for e in entries if e["href"]][:1]
    latest_cards = []
    for latest in featured:
        badge_txt = "公開中・結果確定" if (latest["res"] and latest["res"].get("status") == "finished") else ("暫定版・公開中" if latest["provisional"] else "最新予想・公開中")
        latest_cards.append(
            f'<a href="{html.escape(latest["href"])}" class="latest-card">'
            f'<div class="latest-meta">'
            f'<span class="pill-light">{html.escape(latest["grade"])}</span>'
            f'<span class="pill-light">{html.escape(badge_txt)}</span>'
            f'<span style="opacity:.9;font-size:11.5px;font-weight:700;">{html.escape(latest["date"])}</span>'
            f'</div>'
            f'<h2>{html.escape(latest["raceName"])}</h2>'
            f'<p>{html.escape(latest["courseDesc"])} — 展開アニメ・競馬新聞・馬券診断を開く</p>'
            f'{race_info_html(latest["info"])}'
            f'<span class="cta">🗞️ 予想新聞を開く →</span>'
            f'</a>'
        )
    latest_html = "\n    ".join(latest_cards)

    years = sorted({e["year"] for e in entries}, reverse=True)
    archive_sections = []
    for yr in years:
        cards = []
        for e in [x for x in entries if x["year"] == yr]:
            r = e["res"]
            if r:
                net = r.get("payout", 0) - r.get("stake", 0)
                status_tag = f'<span class="tag-done">{html.escape(r.get("trackRule", "確定"))}</span>'
                honmei = f'｜◎ {html.escape(r["honmei"])}' if r.get("honmei") else ""
                pace_line = (
                    f'<div class="res-line"><span>展開判定：{html.escape(r["paceJudgement"])}</span></div>'
                    if r.get("paceJudgement") else ""
                )
                ratio = r.get("winnerRatio")
                ratio_txt = f'｜勝馬AI/市場比 <strong>×{ratio:.2f}</strong>' if isinstance(ratio, (int, float)) else ""
                res_block = (
                    f'<div class="res-line"><span>結果：<strong>{html.escape(r.get("finishTop3",""))}</strong>（{html.escape(r.get("popularity",""))}）{honmei}</span></div>'
                    f'{pace_line}'
                    f'<div class="res-line tabular"><span>投資 {r.get("stake",0):,}円 → 払戻 {r.get("payout",0):,}円（<strong>{net:+,}円</strong>）{ratio_txt}</span></div>'
                )
            else:
                status_tag = '<span class="tag-live">発走前</span>'
                res_block = '<div class="res-line" style="color:#0F766E;font-weight:700;">予想・展開シミュレーション・診断フォーム公開中</div>'

            inner = (
                f'<div class="ri-top"><div>'
                f'<div class="ri-date tabular">{html.escape(e["date"])}<span class="ri-grade">{html.escape(e["grade"])}</span></div>'
                f'<div class="ri-name">{html.escape(e["raceName"])}</div>'
                f'<div class="ri-course">{html.escape(e["courseDesc"])}</div>'
                f'</div>{status_tag}</div>{race_info_html(e["info"])}{res_block}'
            )
            if e["href"]:
                cards.append(f'<a href="{html.escape(e["href"])}" class="race-item">{inner}</a>')
            else:
                cards.append(f'<div class="race-item" style="opacity:.95;">{inner}</div>')
        archive_sections.append(f'<h3 class="yr-head">{yr}年（{len(cards)}レース）</h3><div class="race-list">{"".join(cards)}</div>')

    kpi_roi = f"{roi:.1f}%" if roi is not None else "集計待ち"
    kpi_ratio = f"×{avg_ratio:.2f}" if avg_ratio is not None else "集計待ち"
    kpi_net = f"{tot_pay - tot_stake:+,}円" if off else "±0円"

    index_html = (
        "<!DOCTYPE html>\n"
        '<html lang="ja">\n<head>\n'
        '  <meta charset="UTF-8" />\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />\n'
        "  <title>競馬予想新聞 アーカイブ</title>\n"
        '  <link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;600;700;800;900&display=swap" rel="stylesheet">\n'
        "  <style>\n"
        "    :root{--bg:#F3F6F9;--card:#FFFFFF;--ink:#0F172A;--muted:#64748B;--border:#E2E8F0;--turf:#0F766E;--turf-dark:#115E59;}\n"
        "    *{box-sizing:border-box;}\n"
        '    body{margin:0;font-family:"Noto Sans JP",-apple-system,BlinkMacSystemFont,"Hiragino Sans",sans-serif;background:var(--bg);color:var(--ink);line-height:1.55;padding:0 12px 40px;font-size:14px;}\n'
        "    .wrap{max-width:720px;margin:0 auto;}.tabular{font-variant-numeric:tabular-nums;}\n"
        "    header{padding:18px 2px 10px;display:flex;align-items:center;justify-content:space-between;gap:8px;}\n"
        "    .brand{display:flex;align-items:center;gap:9px;}\n"
        "    .badge{background:var(--turf);color:#fff;font-weight:900;font-size:12px;padding:5px 8px;border-radius:8px;}\n"
        "    h1{margin:0;font-size:17px;font-weight:900;}.sub{font-size:11px;color:var(--muted);}\n"
        "    .latest-card{display:block;text-decoration:none;color:#fff;border-radius:20px;padding:18px 16px;background:linear-gradient(145deg,#0F766E 0%,#115E59 60%,#0D4A46 100%);box-shadow:0 8px 24px rgba(15,118,110,0.22);margin-top:4px;margin-bottom:10px;}\n"
        "    .latest-meta{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;}\n"
        "    .pill-light{background:rgba(255,255,255,0.18);border:1px solid rgba(255,255,255,0.25);padding:2px 8px;border-radius:999px;font-size:10.5px;font-weight:800;}\n"
        "    .latest-card h2{margin:0 0 6px;font-size:21px;font-weight:900;}.latest-card p{margin:0 0 12px;font-size:12.5px;opacity:0.92;}\n"
        "    .cta{display:inline-block;background:#fff;color:var(--turf-dark);font-weight:900;font-size:12.5px;padding:8px 14px;border-radius:10px;}\n"
        "    .kpi-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px;}\n"
        "    .kpi{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:11px 8px;text-align:center;}\n"
        "    .kpi-lb{font-size:10.5px;color:var(--muted);font-weight:700;}.kpi-val{font-size:17px;font-weight:900;margin-top:2px;}\n"
        "    .yr-head{margin:20px 2px 8px;font-size:14.5px;font-weight:900;}\n"
        "    .race-list{display:flex;flex-direction:column;gap:9px;}\n"
        "    .race-item{display:block;text-decoration:none;color:inherit;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:13px 14px;box-shadow:0 2px 8px rgba(15,23,42,0.04);}\n"
        "    .ri-top{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;margin-bottom:6px;}\n"
        "    .ri-date{font-size:11px;color:var(--muted);font-weight:700;}.ri-name{font-size:16px;font-weight:900;}.ri-course{font-size:11.5px;color:var(--muted);}\n"
        "    .tag-done{font-size:10px;font-weight:800;color:#475569;background:#F1F5F9;border:1px solid #CBD5E1;padding:3px 7px;border-radius:999px;white-space:nowrap;}\n"
        "    .tag-live{font-size:10px;font-weight:800;color:#0F766E;background:#F0FDFA;border:1px solid #99F6E4;padding:3px 7px;border-radius:999px;white-space:nowrap;}\n"
        "    .ri-grade{display:inline-block;margin-left:7px;padding:0 7px;border-radius:5px;background:#0F172A;color:#fff;font-size:10px;font-weight:800;}\n"
        "    .info-chips{display:flex;flex-wrap:wrap;gap:5px;}\n"
        "    .chip{font-size:10.5px;font-weight:800;padding:1px 7px;border-radius:6px;color:#475569;background:#F1F5F9;border:1px solid #E2E8F0;}\n"
        "    .chip-turf{color:#166534;background:#F0FDF4;border-color:#BBF7D0;}.chip-dirt{color:#92400E;background:#FFFBEB;border-color:#FDE68A;}.chip-jump{color:#5B21B6;background:#F5F3FF;border-color:#DDD6FE;}\n"
        "    .info-desc{font-size:12px;color:#334155;margin:5px 0 8px;}.latest-card .info-desc{color:#fff;opacity:.95;margin:7px 0 14px;}\n"
        "    .res-line{font-size:11.5px;color:#334155;padding-top:4px;border-top:1px dashed #E2E8F0;margin-top:4px;}\n"
        "    footer{text-align:center;font-size:11px;color:var(--muted);margin-top:26px;}\n"
        "  </style>\n</head>\n<body>\n"
        '  <div class="wrap">\n'
        '    <header><div class="brand"><span class="badge">競馬</span><div><h1>競馬予想新聞アーカイブ</h1><div class="sub">スマホ対応・展開シミュ＆馬券診断ポータル</div></div></div></header>\n'
        f"    {latest_html}\n"
        '    <div class="kpi-grid tabular">\n'
        f'      <div class="kpi"><div class="kpi-lb">v3.3 公式戦数</div><div class="kpi-val">{len(off)}戦</div></div>\n'
        f'      <div class="kpi"><div class="kpi-lb">収支 / 回収率</div><div class="kpi-val">{kpi_roi}</div><div style="font-size:10px;color:var(--muted);font-weight:700;">{kpi_net}</div></div>\n'
        f'      <div class="kpi"><div class="kpi-lb">勝馬AI/市場比平均</div><div class="kpi-val">{kpi_ratio}</div></div>\n'
        "    </div>\n"
        f'    {"".join(archive_sections)}\n'
        "    <footer>※仮想5,000円・厳選5点（AI標準モード）のシミュレーション記録です。<br>旧ルール期（v2.2以前）のレースは参考表示として集計外にしています。</footer>\n"
        "  </div>\n</body>\n</html>\n"
    )
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        f.write(index_html)
    print(f"[OK] Updated index.html ({len(entries)} races, {len(off)} official v3.3)")


def main() -> None:
    if len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            p = Path(arg)
            if not p.is_absolute():
                p = ROOT / p
            build_race(p)
    else:
        targets = sorted(DATA_DIR.glob("*/*/input.json"))
        if not targets:
            print("No input.json found under data/YYYY/slug/input.json")
            sys.exit(1)
        for p in targets:
            build_race(p)
    build_index()


if __name__ == "__main__":
    main()
