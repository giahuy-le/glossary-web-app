#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
glossary.py

Usage:
    python glossary.py input_ktd.csv

Phases:
 - Phase 1: term extraction & frequency
 - Phase 2: normalization & deduplication (giữ surface form ngắn nhất trong nhóm)
 - Phase 3: semantic refinement via AI
   * Pass 1 (with context): lọc n-gram hỏng/cụm rác
   * Pass 2 (no context): gắn tag Keep/Need Recheck/Remove cho các term bị loại ở Pass 1

Outputs:
    - Glossary_Phase1.csv
    - Glossary_Normalized.csv
    - Glossary_Final.csv  (columns: term,freq,tag,context)
"""

import os
import re
import sys
import time
import json
import requests
import pandas as pd
import inflect
from tqdm import tqdm
from collections import Counter, defaultdict
from dotenv import load_dotenv
import argparse
from datetime import datetime
from pathlib import Path

# --------------------------
# CONFIG
# --------------------------
load_dotenv()

BASE_URL = os.getenv("BASE_URL", "").strip()
API_KEY  = os.getenv("API_KEY", "").strip()
MODEL = os.getenv("MODEL", "gpt-5.1").strip()

# Flag: có giữ các term Need Recheck trong output cuối không?
# - True: output gồm Keep + Need Recheck (+ must_keep)
# - False: output chỉ gồm Keep (+ must_keep)
KEEP_NEED_RECHECK = os.getenv("KEEP_NEED_RECHECK", "0").strip().lower() in {"1", "true", "yes", "y"}

# Flag: có ghi cột tag vào Glossary_Final.csv không?
# Khuyến nghị: luôn True để debug/review dễ.
OUTPUT_TAG_COLUMN = os.getenv("OUTPUT_TAG_COLUMN", "1").strip().lower() in {"1", "true", "yes", "y"}

MIN_FREQ  = 2
NGRAM_MAX = 4
OUTPUT_PHASE1 = "Glossary_Phase1.csv"
OUTPUT_PHASE2 = "Glossary_Normalized.csv"
OUTPUT_PHASE3 = "Glossary_Final.csv"
STATUS_FILE = None
STARTED_AT = None
INPUT_COUNT = 0
CAPITAL_PRESENCE_REQUIRED = True
BATCH       = 20
BATCH_P1 = 20
BATCH_P2 = 40
TIMEOUT     = 180
RETRY_LIMIT = 3
RETRY_DELAY = 3

STOPWORDS = {
    'a','an','and','or','but','if','then','else','when','while','for','to','from','by','with','without',
    'of','in','on','at','as','is','are','was','were','be','been','being','it','its','this','that','these','those',
    'you','your','yours','we','our','us','ours','they','them','their','theirs','he','she','his','her','hers','i','me','my',
    'do','does','did','done','doing','can','could','should','would','may','might','must','will','shall',
    'not','no','yes','up','down','over','under','again','more','most','some','such','only','own','same','so','than','too','very',
    'into','out','about','above','below','between','through','during','before','after','off','under','against',
    'new','now','enter','unlock','unlocked','available','tap','click','open','close','back','next','previous','ok','okay','cancel',
    'please','error','success','failed','confirm','retry','skip','start','stop','continue','loading','load','save','saved',
    'press','hold','release','enable','disable','enabled','disabled','have','has','alright','hey','hi','hello','bye','goodbye','thanks',
    'thank','sorry','okey','yah','yeah','yep','nope','uh','uhh','hmm','huh','ah','oh','oops','briefly',

    # question / relative pronouns
    'who','whom','whose','what','which','where','when','why','how',

    # contractions
    "it's","isn't","aren't","wasn't","weren't","hasn't","haven't","hadn't",
    "won't","wouldn't","can't","couldn't","shouldn't","don't","doesn't","didn't",
    "i'll","you'll","he'll","she'll","we'll","they'll",
    "i'd","you'd","he'd","she'd","we'd","they'd",
    "i'm","you're","we're","they're","he's","she's","that's","there's","here's",
    "what's","who's","how's","where's","let's","ain't",
    "i've","you've","we've","they've","gonna","wanna","gotta","kinda","sorta","lotta","lemme","gimme","y’all","c’mon",
    "'em","ma’am","’cause","cos","’til","’bout","’round","should’ve","would’ve","could’ve","might’ve","must’ve",

    # functional / filler words
    'just','really','quite','even','ever','always','maybe','perhaps','still','also','yet','already','almost',
    'though','although','however','therefore','hence','thus','either','neither','each','both','every', 'never',
    'anyone','anything','everyone','everything','someone','something','none','nothing','somebody','nobody','everybody',
    'whichever','whenever','wherever','whatever',

    #Roman Numerals
    'i','ii','iii','iv','v','vi','vii','viii','ix','x','xi','xii','xiii','xiv','xv'
}

# --------------------------
# Helpers
# --------------------------
def validate_config():
    if not BASE_URL or not API_KEY:
        raise RuntimeError("Missing BASE_URL or API_KEY in .env")


def write_status(
    status="running",
    progress=0,
    started_at=None,
    finished_at=None,
    output_count=None,
    output_file=None,
    error_message=None,
):
    if not STATUS_FILE:
        return

    payload = {
        "status": status,
        "progress": int(progress),
        "started_at": started_at,
        "finished_at": finished_at,
        "input_count": INPUT_COUNT,
        "output_count": output_count,
        "output_file": output_file,
        "error_message": error_message,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }

    Path(STATUS_FILE).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def update_progress(progress: int):
    write_status(
        status="running",
        progress=progress,
        started_at=STARTED_AT,
        output_file=os.path.basename(OUTPUT_PHASE3) if OUTPUT_PHASE3 else None,
    )

TOKEN_RE = r"[A-Za-z0-9]+(?:[.'/-][A-Za-z0-9]+)*"

def looks_like_title_variant(s: str) -> bool:
    toks = s.split()
    return any(t and (t[0].isupper() or t.isupper()) for t in toks)

def clean_text(s: str) -> str:
    if s is None:
        return ""
    s = str(s)
    
    # --- giữ title (Mr./Mrs./Dr./St.) nguyên ---
    s = re.sub(r"\b(Mr|Mrs|Ms|Dr|St)\.", r"\1<dot>", s)
    
    # --- bỏ tag/markup ---
    s = re.sub(r"(\[.*?\]|\{.*?\}|\<.*?\>)", " | ", s)
    s = re.sub(r"[()]", " | ", s)
    s = re.sub(r"\s-\s", " | ", s)

    # --- replace các dấu câu khác bằng | ---
    s = re.sub(r"[,:;!?\u00B7•●・]", " | ", s)

    # --- giữ lại Mr./Mrs./Dr./St. ---
    s = s.replace("<dot>", ".")  
    
    # --- loại newline / tab / carriage return ---
    s = re.sub(r"[\r\n\t]", " ", s)
    
    # --- loại các ký tự trang trí ---
    s = re.sub(r'[“”"#%&*_+=<>/\\^~\|·•●]', " | ", s)
    s = re.sub(r"\|+", "|", s)
    s = re.sub(r"\s*\|\s*", " | ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def tokenize_to_segments(s: str):
    if not s:
        return []
    segments = [seg.strip() for seg in s.split("|") if seg.strip()]
    result_segments = []
    for seg in segments:
        tokens = re.findall(TOKEN_RE, seg)
        cur = []
        for tok in tokens:
            low = tok.lower()

            if low in STOPWORDS:
                if cur:
                    result_segments.append(cur)
                    cur = []
                continue

            if re.fullmatch(r"\d+", tok):
                if cur:
                    result_segments.append(cur)
                    cur = []
                continue

            if len(tok) == 1 and re.fullmatch(r"[A-Za-z0-9]", tok):
                if cur:
                    result_segments.append(cur)
                    cur = []
                continue

            cur.append(tok)
        if cur:
            result_segments.append(cur)
    cleaned = []
    for seg in result_segments:
        if len(seg) == 1:
            t = seg[0]
            if re.fullmatch(r"\d+", t): 
                continue
            if len(t) == 1 and re.fullmatch(r"[A-Za-z0-9]", t): 
                continue
        cleaned.append(seg)
    return cleaned

def starts_with_capital_first_token(s: str) -> bool:
    if not isinstance(s, str):
        return False
    toks = re.findall(TOKEN_RE, s)
    if not toks:
        return False
    first = toks[0]
    return first[0].isalpha() and first[0].isupper()


def generate_ngrams_from_segment(tokens, max_n=3):
    n_max = min(max_n, len(tokens))
    for n in range(1, n_max + 1):
        for i in range(len(tokens) - n + 1):
            yield tokens[i:i+n]

def get_message_content(api_json) -> str:
    if not isinstance(api_json, dict):
        return ""

    # Nếu backend/proxy có trả convenience field này thì dùng luôn
    txt = api_json.get("output_text")
    if isinstance(txt, str) and txt.strip():
        return txt.strip()

    # Parse chuẩn theo shape của Responses
    parts = []
    for item in api_json.get("output", []) or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "message":
            continue

        for part in item.get("content", []) or []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "output_text" and part.get("text"):
                parts.append(str(part["text"]))

    if parts:
        return "".join(parts).strip()

    # fallback tương thích ngược nếu sau này vẫn cần đọc chat/completions
    try:
        ch0 = api_json.get("choices", [{}])[0]
        msg = ch0.get("message", {})
        if isinstance(msg, dict):
            content = msg.get("content")
            if isinstance(content, str) and content.strip():
                return content.strip()
        if ch0.get("text"):
            return str(ch0["text"]).strip()
    except Exception:
        pass

    return ""

def _term_regex(term: str):
    esc = re.escape(str(term))
    return re.compile(rf"(?i)(?<!\w){esc}(?!\w)")

def find_term_contexts(term: str, texts: list[str]) -> list[str]:
    term = str(term).strip()
    if not term:
        return []

    rx = _term_regex(term)
    contexts = []

    single_word = len(term.split()) == 1

    for s in texts:
        if not s:
            continue
        # tách segment theo '||' hoặc '|'
        segs = split_segments_strict(s)
        for seg in segs:
            seg_tokens = re.findall(TOKEN_RE, seg)
            seg_tokens_lower = [t.lower() for t in seg_tokens]

            if single_word:
                # chỉ pick nếu token trùng EXACT
                if term.lower() in seg_tokens_lower:
                    contexts.append(seg.strip())
            else:
                # nhiều từ: regex match nguyên cụm
                if rx.search(seg):
                    contexts.append(seg.strip())
    return contexts

def _diverse_order(n: int) -> list[int]:
    if n <= 0:
        return []
    order, used = [], set()
    left, right = 0, n-1
    mid = n//2
    for a in (0, mid, right):
        if 0 <= a < n and a not in used:
            order.append(a); used.add(a)
    l, r, lm, rm = 1, n-2, mid-1, mid+1
    while len(order) < n:
        for cand in (l, r, lm, rm):
            if 0 <= cand < n and cand not in used:
                order.append(cand); used.add(cand)
        l += 1; r -= 1; lm -= 1; rm += 1
        if l > r and lm < 0 and rm >= n:
            order.extend([i for i in range(n) if i not in used])
            break
    return order

def select_diverse_contexts(contexts: list[str], max_lines: int = 200, char_cap: int = 3000) -> list[str]:
    if not contexts:
        return []
    seen, uniq = set(), []
    for s in contexts:
        if s not in seen:
            uniq.append(s); seen.add(s)
    with_idx = list(enumerate(uniq))
    with_idx.sort(key=lambda x: len(x[1]))
    order_idx = _diverse_order(len(with_idx))
    picked, total = [], 0
    for k in order_idx:
        if len(picked) >= max_lines:
            break
        s = with_idx[k][1]
        sep = " || " if picked else ""
        if total + len(sep) + len(s) > char_cap:
            continue
        picked.append(s)
        total += len(sep) + len(s)
    return picked

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*([\s\S]*?)```$", re.IGNORECASE)
def _strip_code_fences(s: str) -> str:
    m = _CODE_FENCE_RE.match(s.strip())
    return m.group(1).strip() if m else s

def extract_json_array(s: str):
    if not s or not s.strip():
        raise ValueError("Empty content")
    s = _strip_code_fences(s).strip()
    if s.startswith("[") and s.endswith("]"):
        return json.loads(s)
    first, last = s.find("["), s.rfind("]")
    if first == -1 or last == -1 or last <= first:
        raise ValueError("No JSON array bounds found")
    candidate = s[first:last+1].strip()
    candidate = re.sub(r",\s*([\]\}])", r"\1", candidate).replace("\ufeff", "").strip()
    return json.loads(candidate)

def extract_json_array_of_objects(s: str):
    arr = extract_json_array(s)
    if not isinstance(arr, list) or (arr and not isinstance(arr[0], dict)):
        raise ValueError("Expected list of objects")
    return arr

def split_segments_strict(s: str) -> list[str]:
    """Tách segment theo '||' hoặc '|' và strip khoảng trắng hai đầu."""
    if not s:
        return []
    # Chấp nhận cả '||' lẫn '|'
    segs = re.split(r"\|\||\|", s)
    return [seg.strip() for seg in segs if seg and seg.strip()]

def has_exact_segment(term: str, texts: list[str]) -> bool:
    t = (term or "").strip().lower()
    if not t:
        return False
    for raw in texts:
        if not raw:
            continue
        for seg in split_segments_strict(str(raw)):
            if seg.strip().lower() == t:
                return True
    return False


def build_context_string(term: str, texts: list[str], max_lines: int = 30, char_cap: int = 1200) -> str:

    ctxs = find_term_contexts(term, texts)
    picked = select_diverse_contexts(ctxs, max_lines=max_lines, char_cap=char_cap)
    return " || ".join(picked)

def strip_segment_noise(seg: str) -> str:
    """Bỏ tag/markup & ký tự trang trí thường gặp trong UI strings."""
    if not seg:
        return ""
    s = str(seg)
    # [C], [/C], [-]
    s = re.sub(r"\[(?:\/?C|-)\]", " ", s)
    # [#RRGGBB], [RRGGBB], [RRGGBBAA]
    s = re.sub(r"\[\#?[0-9A-Fa-f]{3,8}\]", " ", s)
    # (tuỳ chọn) các flag ngắn trong []: [UI], [FX1], [LVL]...
    s = re.sub(r"\[[0-9A-Za-z]{3,10}\]", " ", s)
    # chuỗi trang trí: + - * = _ ~ ^ (liên tiếp)
    s = re.sub(r"[\+\-\*\=_~^]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def has_segment_or_noisy_equivalent(term: str, texts: list[str]) -> bool:
    """
    True nếu bất kỳ segment (tách bằng '||' hoặc '|') trong raw input:
    - bằng term (case-insensitive), hoặc
    - sau strip_segment_noise thì == term (case-insensitive).
    """
    t = (term or "").strip().lower()
    if not t:
        return False
    for raw in texts or []:
        if not raw:
            continue
        for seg in split_segments_strict(str(raw)):
            s = seg.strip()
            if s.lower() == t:
                return True
            if strip_segment_noise(s).lower() == t:
                return True
    return False

def build_phase1_segment_set(texts: list[str]) -> set[str]:
    """
    Dùng chính clean_text của Phase 1 để chuẩn hoá + tách '|',
    gom tất cả segment về lowercase. Đây là "danh sách phase 1"
    để đối chiếu must_keep ở phase 2.
    """
    segset = set()
    for raw in texts or []:
        s = clean_text(raw)  # dùng lại đúng hàm Phase 1
        for seg in s.split("|"):
            seg = seg.strip()
            if seg:
                segset.add(seg.lower())
    return segset

def has_phase1_clean_segment(term: str, segset: set[str]) -> bool:
    """True nếu term (lowercase) xuất hiện như một segment trong segset."""
    t = (term or "").strip().lower()
    return bool(t) and (t in segset)

def is_full_title_per_word(s: str) -> bool:
    """
    True nếu mọi token (word) trong s:
      - nếu bắt đầu bằng chữ cái: chữ cái đầu phải viết hoa (A-Z)
      - hoặc token ALLCAPS (VIP, CPU...)
      - token bắt đầu bằng số thì cho qua (vd 3D) (tuỳ bạn muốn strict hơn)
    """
    if not isinstance(s, str):
        return False
    toks = re.findall(TOKEN_RE, s.strip())
    if not toks:
        return False

    for tok in toks:
        if tok.isupper():   # acronym
            continue
        if tok[0].isalpha():
            if not tok[0].isupper():
                return False
        else:
            # bắt đầu bằng số: ok (vd 3D) — nếu bạn muốn strict thì return False ở đây
            continue
    return True

# --------------------------
# Parent-Child pruning: remove shorter terms with equal or lower freq as longer variants
# --------------------------

def prune_parent_child_terms(df, protect: set[str] | None = None):
    protect = protect or set()
    terms = df["term"].tolist()
    freq_map = dict(zip(df["term"], df["freq"]))
    removed = set()

    for t in terms:
        if (t.endswith("'s") or t.endswith("’s")) and (t not in protect):
            removed.add(t)

    sorted_terms = sorted(terms, key=lambda t: len(t.split()), reverse=True)

    for i, t_long in enumerate(sorted_terms):
        if t_long in removed:
            continue
        tokens_long = t_long.split()
        freq_long = freq_map.get(t_long, 0)

        for t_short in sorted_terms[i+1:]:
            if t_short in removed or t_short == t_long:
                continue
            if t_short in protect:   # bảo vệ must_keep
                continue

            tokens_short = t_short.split()
            freq_short = freq_map.get(t_short, 0)

            for j in range(len(tokens_long) - len(tokens_short) + 1):
                if tokens_long[j:j+len(tokens_short)] == tokens_short:
                    if freq_short <= freq_long:
                        removed.add(t_short)
                    break

    kept = [t for t in terms if t not in removed]
    return df[df["term"].isin(kept)].reset_index(drop=True), removed

# --------------------------
# Phase 1: Extraction
# --------------------------
def run_phase1(input_file):
    print("[Phase 1] Running extraction ...")
    df = pd.read_csv(input_file)
    text_col = "text_en" if "text_en" in df.columns else next((c for c in df.columns if "text" in c.lower()), None)
    if not text_col:
        print("Could not find text column.")
        sys.exit(1)

    texts = df[text_col].dropna().astype(str).tolist()
    freq       = Counter()
    variants   = defaultdict(list)
    first_seen = {}
    capital_seen = set()
    first_pos  = {}

    for row_idx, text in enumerate(texts):
        cleaned = clean_text(text)
        for seg_tokens in tokenize_to_segments(cleaned):
            for ngram_tokens in generate_ngrams_from_segment(seg_tokens, max_n=NGRAM_MAX):
                filtered = [t for t in ngram_tokens if not re.fullmatch(r"\d+", t)]
                if not filtered:
                    continue
                key = " ".join([t.lower() for t in filtered])
                if len(filtered) == 1:
                    tok = filtered[0]
                    if len(tok) == 1 and re.fullmatch(r"[A-Za-z0-9]", tok):
                        continue
                freq[key] += 1
                variant = " ".join(filtered)
                if any(ch.isupper() for ch in variant):
                    capital_seen.add(key)
                if not variants[key] or variants[key][-1] != variant:
                    variants[key].append(variant)
                first_seen.setdefault(key, variant)
                first_pos.setdefault(key, row_idx)

    rows = []
    for key, count in freq.items():
        seen = variants[key]

        # Ưu tiên variant mà TẤT CẢ từ đều viết hoa chữ cái đầu (hoặc ALLCAPS)
        full_title = [v for v in seen if is_full_title_per_word(v)]
        if full_title:
            # nếu có nhiều variant full title, chọn bản ngắn nhất (hoặc first_seen tuỳ bạn)
            full_title.sort(key=lambda x: (len(x), x))
            disp = full_title[0]
        else:
            # fallback cũ
            disp = first_seen.get(key, seen[0])

        rows.append({"term": disp, "freq": count, "order": first_pos.get(key, 10**12)})


    df_out = pd.DataFrame(rows).sort_values(by=["order", "term"], ascending=[True, True]).reset_index(drop=True)

    #Export Glossary_Phase1.csv
    # df_out.drop(columns=["order"]).to_csv(OUTPUT_PHASE1, index=False, encoding="utf-8-sig")
    # print(f"✅ Phase 1 done. Wrote {len(df_out)} terms to {OUTPUT_PHASE1}")
    update_progress(25)
    return df_out, texts

# --------------------------
# Phase 2: Normalize
# --------------------------
_inflector = inflect.engine()

def normalize_key(term: str) -> str:
    if not isinstance(term, str) or not term.strip():
        return ""
    s = re.sub(r"[’']s\b", "", term.strip())
    s = re.sub(r"[_\-\/]+", " ", s)
    s = re.sub(r"[^\w\s']", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    toks = []
    for w in s.split():
        sg = _inflector.singular_noun(w)
        toks.append(sg if sg else w)
    return " ".join(toks).lower()

def run_phase2(df_out, texts):
    print("[Phase 2] Running normalization, deduplication & filtering ...")
    df = df_out.copy()
    if "order" not in df.columns:
        df["order"] = range(len(df))

    # normalize & dedup
    df["_norm"] = df["term"].astype(str).map(normalize_key)
    df["_len"]  = df["term"].astype(str).map(len)
    df_sorted = df.sort_values(by=["_norm", "_len", "order"], ascending=[True, True, True])
    df_norm = df_sorted.groupby("_norm", as_index=False).first()
    df_norm = df_norm.drop(columns=["_norm", "_len"]).sort_values(by=["order", "term"]).reset_index(drop=True)

    # filters cũ
    df_norm = df_norm[df_norm["freq"] >= MIN_FREQ]
    df_norm = df_norm[df_norm["term"].astype(str).map(is_full_title_per_word)]

        # --- context (trước khi prune) ---
    context_vals = []
    for _, row in df_norm.iterrows():
        t = str(row["term"])
        f = int(row["freq"])

        if f < MIN_FREQ:
            context_vals.append("")
            continue

        ctx = build_context_string(t, texts, max_lines=30, char_cap=1200)
        context_vals.append(ctx)

    df_norm["context"] = context_vals

    # --- prune: không còn bảo vệ must_keep ---
    df_norm, removed_terms = prune_parent_child_terms(df_norm, protect=set())

    # xuất Phase 2
    # cols = [c for c in ["term","freq","must_keep","context","order"] if c in df_norm.columns]
    # df_norm[cols].to_csv(OUTPUT_PHASE2, index=False, encoding="utf-8-sig")
    # print(f"✅ Phase 2 done. Wrote {len(df_norm)} normalized terms to {OUTPUT_PHASE2}")

    update_progress(50)
    return df_norm

# --------------------------
# API utils
# --------------------------
def safe_request(url, headers, payload, max_retries=RETRY_LIMIT, delay=RETRY_DELAY):
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
            if resp.status_code != 200:
                print(f"[Warn] API error (status {resp.status_code}) on attempt {attempt}: {resp.text[:200]}")
                time.sleep(delay)
                continue
            try:
                return resp.json()
            except ValueError:
                print(f"[Warn] Invalid JSON response on attempt {attempt}: {resp.text[:200]}")
                time.sleep(delay)
        except requests.exceptions.RequestException as e:
            print(f"[Warn] Network error on attempt {attempt}: {e}")
            time.sleep(delay)
    print("All retries failed.")
    return None

def chat_completion(messages, model=None):
    url = f"{BASE_URL}/responses"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model or MODEL,
        "input": [
            {
                "type": "message",
                "role": m["role"],
                "content": [
                    {
                        "type": "input_text",
                        "text": str(m["content"])
                    }
                ],
            }
            for m in messages
        ],
        "text": {"format": {"type": "text"}},
    }

    return safe_request(url, headers, payload)

# --------------------------
# Phase 3: Semantic refinement (AI)
# --------------------------
def get_related_terms(term: str, existing_terms: set[str]) -> list[str]:
    """
    Trả về danh sách các existing_terms có ít nhất 1 token trùng với term.
    """
    term_tokens = set(term.lower().split())
    related = []
    for t in existing_terms:
        t_tokens = set(t.lower().split())
        if term_tokens & t_tokens:
            related.append(t)
    return related

def ai_classify_with_context(all_terms, contexts_cache):
    """
    Step 1: AI classify each candidate as Keep / Remove / Need Recheck using context.
    Each term is evaluated independently (no existing_terms).
    """
    tag_map = {}
    if not all_terms:
        return tag_map

    for i in tqdm(range(0, len(all_terms), BATCH_P1), desc="AI Step 1: With Context"):
        batch = all_terms[i:i+BATCH_P1]

        objs = []
        for t in batch:
            ctx = contexts_cache.get(t, [])
            objs.append({
                "term": t,
                "contexts": ctx[:30],
            })

        prompt = f"""
    You are reviewing English localization terms for a video game.

    Evaluate each term as-is and independently, using only:
    - the term itself
    - the provided context lines

    Do NOT infer meanings, synonyms, or definitions.
    Only compare exact tokens; do not match substrings inside other words.

    Assign exactly one tag:

    Keep (if the term meets any one of the following criteria):
    - The term is clearly a complete, stand-alone localization unit (UI label / menu / button / feature name / item name / proper name).
    - It can be translated on its own without needing surrounding words.
    - It represents a self-contained in-game entity or concept (e.g. character names, location names, faction names, system names)

    Remove (strict):
    Remove if the term is not clearly stand-alone, OR if it is primarily any of these:
    - Function words: determiners, pronouns, prepositions, conjunctions, auxiliary verbs (grammar glue).
    - Discourse/logic words: connectors and sentence-level modifiers (e.g., negation/contrast/causality markers).
    - Modal / auxiliary constructions: words that express necessity/possibility/tense/aspect rather than a label.
    - Adverbs of frequency/degree/time or similar sentence modifiers (e.g., “always”, “never”) unless context explicitly shows a UI label/state.
    - Fragments: incomplete pieces of a clause/phrase.
    - Templates/noise: placeholders, variables, markup remnants, symbols, formatting artifacts.

    Need Recheck:
    - Use only when it could be a valid stand-alone label but context is insufficient/ambiguous.
    - If unsure between Keep and Need Recheck, choose Need Recheck (not Keep).

    Return JSON array ONLY, one object per term:
    [
        {{"term":"...","tag":"Keep"}},
        {{"term":"...","tag":"Remove"}},
        {{"term":"...","tag":"Need Recheck"}}
    ]

    Input terms with contexts:
    {json.dumps(objs, ensure_ascii=False, indent=2)}
    """.strip()

        data = chat_completion(
            [{"role": "system", "content": "Output JSON array only."},
            {"role": "user", "content": prompt}],
            model=MODEL
        )

        content = get_message_content(data) if data else ""

        try:
            rows = extract_json_array_of_objects(content)
        except Exception:
            for t in batch:
                tag_map[t] = "Need Recheck"
            rows = []

        for obj in rows:
            t = str(obj.get("term","")).strip()
            tag = str(obj.get("tag","")).strip()
            if t in batch and tag in {"Keep","Remove","Need Recheck"}:
                tag_map[t] = tag

        for t in batch:
            if t not in tag_map:
                tag_map[t] = "Need Recheck"

        if len(all_terms) > 0:
            progress = 50 + int((min(i + BATCH_P1, len(all_terms)) / len(all_terms)) * 30)
            update_progress(progress)

    return tag_map

def ai_prune_redundant_terms(keep_terms, existing_terms):
    """
    Step 2: AI prune redundant / repetitive Keep terms.
    existing_terms: set of must_keep + live Keep terms so far.
    Returns updated tag_map (Keep / Remove)
    """
    tag_map = {}
    if not keep_terms:
        return tag_map
    
    for i in tqdm(range(0, len(keep_terms), BATCH_P2), desc="AI Step 2: Prune Redundant"):
        batch = keep_terms[i:i+BATCH_P2]

        objs = []
        for t in batch:
            related_existing = get_related_terms(t, existing_terms)
            objs.append({
                "term": t,
                "existing_terms": sorted(related_existing)
            })

        prompt = f"""
    You are reviewing English localization terms for a video game. 

    Each term must be evaluated strictly as a stand-alone term for translation. 
    Do NOT provide definitions, explanations, or suggestions. 

    Input for each term: 
        - "term": the term to evaluate (single word or multi-word) 
        - "existing_terms": list of existing terms already approved 

    Your task: For each term, decide whether it should be: 
        - Keep: the term is complete, meaningful, and not redundant 
        - Remove: the term is incomplete, redundant, or its meaning is already covered by existing_terms 

    Important: 
        - Only use existing_terms for redundancy checks; do not invent synonyms or definitions 
        
    Return JSON array ONLY, one object per term: 
    [ 
        {{"term":"...","tag":"Keep"}}, 
        {{"term":"...","tag":"Remove"}} 
    ]

    Input:
    {json.dumps(objs, ensure_ascii=False, indent=2)}
    """.strip()

        data = chat_completion(
            [{"role": "system", "content": "Output JSON array only."},
            {"role": "user", "content": prompt}],
            model=MODEL
        )

        content = get_message_content(data) if data else ""

        try:
            rows = extract_json_array_of_objects(content)
        except Exception:
            for t in batch:
                tag_map[t] = "Keep"
            rows = []

        for obj in rows:
            try:
                t = str(obj.get("term","")).strip()
                tag = str(obj.get("tag","")).strip()
                if t in batch and tag in {"Keep","Remove"}:
                    tag_map[t] = tag
                    if tag == "Keep":
                        existing_terms.add(t)
                    elif tag == "Remove" and t in existing_terms:
                        existing_terms.remove(t)
            except Exception:
                continue

        for t in batch:
            if t not in tag_map:
                tag_map[t] = "Keep"

        if len(keep_terms) > 0:
            progress = 80 + int((min(i + BATCH_P2, len(keep_terms)) / len(keep_terms)) * 15)
            update_progress(progress)

    return tag_map

def run_phase3(df_norm, texts):
    print("[Phase 3] Running AI classify + prune ...")

    df_candidates = df_norm.copy()

    if df_candidates.empty:
        if OUTPUT_TAG_COLUMN and "tag" not in df_candidates.columns:
            df_candidates["tag"] = pd.Series(dtype="object")

        cols = ["term", "freq", "context"]
        if OUTPUT_TAG_COLUMN:
            cols = ["term", "freq", "tag", "context"]

        df_final = df_candidates.reindex(columns=cols).copy()
        df_final.to_csv(OUTPUT_PHASE3, index=False, encoding="utf-8-sig")
        return df_final

    # --- Prepare terms & contexts ---
    all_terms = list(df_candidates["term"].astype(str))
    contexts_cache = {
        row.term: split_segments_strict(row.context)[:30] if isinstance(row.context, str) else []
        for _, row in df_candidates.iterrows()
    }

    # --- Step 1: AI classify with context ---
    existing_terms = set()  # no must_keep anymore
    tag_map_step1 = ai_classify_with_context(all_terms, contexts_cache)

    # --- Step 2: Prune redundant Keep terms ---
    keep_terms = [t for t, tag in tag_map_step1.items() if tag == "Keep"]
    tag_map_step2 = ai_prune_redundant_terms(keep_terms, existing_terms)

    # --- Compose final tags ---
    final_tag_map = {}
    for t in all_terms:
        final_tag_map[t] = tag_map_step2.get(t, tag_map_step1.get(t, "Need Recheck"))

    df_candidates["tag"] = df_candidates["term"].map(final_tag_map)

    # --- Filter theo flag ---
    if KEEP_NEED_RECHECK:
        df_candidates = df_candidates[df_candidates["tag"].isin(["Keep", "Need Recheck"])]
    else:
        df_candidates = df_candidates[df_candidates["tag"] == "Keep"]

    # --- Chọn cột xuất ---
    cols = ["term", "freq", "context"]
    if OUTPUT_TAG_COLUMN:
        cols = ["term", "freq", "tag", "context"]

    df_final = df_candidates[cols].copy()
    update_progress(98)
    df_final.to_csv(OUTPUT_PHASE3, index=False, encoding="utf-8-sig")
    print(f"[Done] Phase 3 done. Wrote {len(df_final)} rows. (KEEP_NEED_RECHECK={KEEP_NEED_RECHECK})")
    return df_final

# --------------------------
# Main
# --------------------------
def main():
    global OUTPUT_PHASE3, STATUS_FILE, STARTED_AT, INPUT_COUNT

    parser = argparse.ArgumentParser()
    parser.add_argument("input_file")
    parser.add_argument("--output", dest="output_file", default="Glossary_Final.csv")
    parser.add_argument("--status-file", dest="status_file", default=None)
    args = parser.parse_args()

    OUTPUT_PHASE3 = args.output_file
    STATUS_FILE = args.status_file
    STARTED_AT = datetime.now().isoformat(timespec="seconds")

    try:
        validate_config()

        input_df = pd.read_csv(args.input_file)
        INPUT_COUNT = len(input_df)

        write_status(
            status="running",
            progress=5,
            started_at=STARTED_AT,
            output_file=os.path.basename(OUTPUT_PHASE3),
        )

        df_out, texts = run_phase1(args.input_file)
        df_norm = run_phase2(df_out, texts)
        df_final = run_phase3(df_norm, texts)

        finished_at = datetime.now().isoformat(timespec="seconds")

        write_status(
            status="completed",
            progress=100,
            started_at=STARTED_AT,
            finished_at=finished_at,
            output_count=len(df_final),
            output_file=os.path.basename(OUTPUT_PHASE3),
        )

        print("[Done] All done! Output:", OUTPUT_PHASE3)

    except Exception as exc:
        finished_at = datetime.now().isoformat(timespec="seconds")
        write_status(
            status="failed",
            progress=0,
            started_at=STARTED_AT,
            finished_at=finished_at,
            output_file=os.path.basename(OUTPUT_PHASE3) if OUTPUT_PHASE3 else None,
            error_message=str(exc),
        )
        print(f"[Error] Failed: {exc}")
        sys.exit(1)

if __name__ == "__main__":
    main()
