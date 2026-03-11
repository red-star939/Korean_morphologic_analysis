import os
import re
import json
import subprocess
import sys

def install(package):
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])

# pandas 설치 확인
try:
    import pandas as pd
except ImportError:
    print("[INFO] pandas가 설치되어 있지 않아 설치를 시작합니다...")
    install("pandas")
    import pandas as pd

# openpyxl 설치 확인
try:
    import openpyxl
except ImportError:
    print("[INFO] openpyxl이 설치되어 있지 않아 설치를 시작합니다...")
    install("openpyxl")


def tokenize(sentence):
    """
    입력된 문장을 형태소 분석을 위한 토큰 단위로 분리한다.
    - 한글, 숫자, 영문, 기호 등을 구분
    - 구두점은 별도 토큰으로 처리
    """
    # \w+ : 단어 (한글, 영문, 숫자 포함)
    # [^\w\s] : 단어/공백이 아닌 문자 (기호)
    tokens = re.findall(r"\w+|[^\w\s]", sentence)
    return tokens


########################


########################
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tokenizer")
JOSA_FILE = os.path.join(BASE_DIR, "josa96.txt")
EOMI_FILE = os.path.join(BASE_DIR, "eomi152.txt")
IRREGULAR_FILE = os.path.join(BASE_DIR, "irregular.json")

#파일 불러오기
def load_affix_list(path, encoding="utf-8"):
    """
    조사/어미 파일을 안전하게 로딩한다.
    - 인코딩 오류 방지
    - BOM 제거
    - 중복 제거
    - 빈 줄 제거
    - 길이순 정렬
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"파일을 찾을 수 없습니다: {path}")

    affixes = set()
    try:
        with open(path, encoding=encoding) as f:
            for line in f:
                line = line.strip().replace("\ufeff", "")  # BOM 제거
                if line:
                    affixes.add(line)
    except UnicodeDecodeError:
        # fallback: EUC-KR 시도
        with open(path, encoding="euc-kr") as f:
            for line in f:
                line = line.strip().replace("\ufeff", "")
                if line:
                    affixes.add(line)

    return sorted(affixes, key=len, reverse=True)




# -------------------------
# 불규칙 사전 로드
# -------------------------
def load_irregular(path=IRREGULAR_FILE):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    # 파일 없을 때 사용할 기본 사전 (실무에선 확장 권장)
    return {
      "ㅅ불규칙": ["짓다","낫다","붓다","젓다"],
      "ㄷ불규칙": ["걷다","묻다","듣다","싣다"],
      "ㅂ불규칙": ["돕다","곱다"],
      "르불규칙": ["다르다","부르다","모르다","푸르다","빠르다"],
      "우불규칙": ["푸다"],
      "여불규칙": ["하다"],
      "ㅎ불규칙": ["하얗다","노랗다","그렇다","까맣다"]
    }


################
#품사 매핑 생성기
def build_josa_pos_map(josa_list):
    pos_map = {}
    for j in josa_list:
        if j in ["는", "은", "도", "만"]: pos_map[j] = "JX"
        elif j in ["을", "를"]: pos_map[j] = "JKO"
        elif j in ["이", "가"]: pos_map[j] = "JKS"
        elif j in ["에", "에서", "으로", "로"]: pos_map[j] = "JKB"
        elif j in ["와", "과"]: pos_map[j] = "JC"
        elif j in ["께", "께서"]: pos_map[j] = "JKS"
        else: pos_map[j] = "JX"
    return pos_map

def build_eomi_pos_map(eomi_list):
    pos_map = {}
    for e in eomi_list:
        if e in ["었", "았"]: pos_map[e] = "EP"
        elif e == "다": pos_map[e] = "EF"
        elif e in ["니", "서", "어", "아", "요"]: pos_map[e] = "EC"
        elif e in ["ㄴ다", "는다"]: pos_map[e] = "EF"
        elif e == "습니다": pos_map[e] = "EF"
        else: pos_map[e] = "EP"
    return pos_map



###############################
#로딩
josa_list = load_affix_list(JOSA_FILE)
eomi_list = load_affix_list(EOMI_FILE)

# 품사 매핑 생성
josa_pos_map = build_josa_pos_map(josa_list)
eomi_pos_map = build_eomi_pos_map(eomi_list)
################################




#########################################
#어간 어미 분리
def split_affix(token, josa_list, eomi_list, irregular=None, debug=False):
    """
    단어에서 조사 또는 어미를 분리한다.
    - 긴 접사부터 탐색
    - 불규칙 복원 함수와 연결 가능
    - 접사 유형(josa/eomi) 구분
    """
    irregular = irregular or {}
    max_affix_len = max([len(x) for x in josa_list + eomi_list])
    L = len(token)
    splits = []

    # 접사 후보 생성 (길이순)
    for l in range(min(max_affix_len, L), 0, -1):
        head = token[:-l]
        tail = token[-l:]
        splits.append((head, tail))
    splits.append((token, ""))  # 접사 없음

    # 접사 분리 시도
    for head, tail in splits:
        if not head:
            continue
        if tail in eomi_list:
            restored = restore_irregular_rigorous(head, tail, irregular, debug=debug)
            if debug:
                print(f"[분리] {token} → 어간: {restored}, 어미: {tail}")
            return restored, tail, "eomi"
        if tail in josa_list:
            restored = restore_irregular_rigorous(head, tail, irregular, debug=debug)
            if debug:
                print(f"[분리] {token} → 어간: {restored}, 조사: {tail}")
            return restored, tail, "josa"

    # 접사 없음
    if debug:
        print(f"[분리 실패] {token} → 접사 없음")
    return token, None, "word"

############################

####################
#복합 어미 분리
def split_eomi_tail(tail, eomi_list):
    result = []
    remain = tail
    while remain:
        matched = False
        for eomi in eomi_list:
            if remain.startswith(eomi):
                result.append(eomi)
                remain = remain[len(eomi):]
                matched = True
                break
        if not matched:
            break
    return result if result else [tail]



#####################
#불규칙 복원
def restore_irregular_rigorous(stem, eomi="", irregular=None, debug=False):
    """
    불규칙 활용된 어간을 원형으로 복원한다.
    - 형용사 ㅎ불규칙, ㅡ탈락, 과거형 복원 등
    - 한글 음절 분해/조합 기반
    """
    if not stem:
        return stem

    irregular = irregular or load_irregular()
    eomi_first = eomi[0] if eomi else ""
    eomi_is_vowel = bool(eomi_first and is_vowel_initial(eomi_first))

    if debug:
        print(f"[복원 시도] stem: {stem}, eomi: {eomi}, eomi_is_vowel: {eomi_is_vowel}")

    # 0. reverse 사전 매핑
    reverse = irregular.get("_reverse", {})
    if reverse and stem in reverse:
        if debug: print("[DEBUG] reverse map hit:", stem, "→", reverse[stem])
        return reverse[stem]

    # 1. 형용사 불규칙 복원
    if eomi_is_vowel:
        if "하얘" in stem:
            if debug: print(f"[복원] 하얘 계열: {stem} → 하얗")
            return "하얗"
        if "까매" in stem:
            if debug: print(f"[복원] 까매 계열: {stem} → 까맣")
            return "까맣"
        if "노랬" in stem or "노래" in stem:
            if debug: print(f"[복원] 노랗 계열: {stem} → 노랗")
            return "노랗"
        if "시퍼래" in stem or "시퍼랬" in stem:
            if debug: print(f"[복원] 시퍼래 계열: {stem} → 시퍼렇")
            return "시퍼렇"
        if "예뻐" in stem:
            if debug: print(f"[복원] 예뻐 계열: {stem} → 예쁘")
            return "예쁘"
        if stem.endswith("퍼") and stem.startswith("슬"):
            if debug: print(f"[복원] 슬퍼 계열: {stem} → 슬프")
            return "슬프"
        if stem.endswith("워") and stem.startswith("기"):
            if debug: print(f"[복원] 기뻐 계열: {stem} → 기쁘")
            return "기쁘"


    # 2. 사전 기반 규칙 복원
    def match_irregular(base_list, condition_fn, transform_fn):
        for base in base_list:
            if not base.endswith("다"): continue
            base_stem = base[:-1]
            if condition_fn(base_stem):
                expected = transform_fn(base_stem)
                if stem == expected or stem.startswith(expected):
                    return base
        return None

    # ㅅ 불규칙
    for base in irregular.get("ㅅ불규칙", []):
        if not base.endswith("다"):
            continue
        base_stem = base[:-1]  # 예: '짓다' → '짓'
        last = base_stem[-1]
        cho, jung, jong = decompose(last)
        if jong == "ㅅ" and eomi_is_vowel:
            # 받침 ㅅ 제거 → '짓' → '지'
            stripped = compose(cho, jung, "") or last
            expected = base_stem[:-1] + stripped
            if stem == expected or stem.startswith(expected):
                if debug:
                    print(f"[DEBUG] ㅅ불규칙 복원: {stem} → {base}")
                return base

    result = match_irregular(
        irregular.get("ㅅ불규칙", []),
        lambda s: decompose(s[-1])[2] == "ㅅ" and eomi_is_vowel,
        lambda s: s[:-1] + (compose(*decompose(s[-1])[:2], "") or s[-1])
    )
    if result: return result

    # ㄷ 불규칙
    result = match_irregular(
        irregular.get("ㄷ불규칙", []),
        lambda s: decompose(s[-1])[2] == "ㄷ" and eomi_is_vowel,
        lambda s: s[:-1] + (compose(*decompose(s[-1])[:2], "ㄹ") or s[-1])
    )
    if result: return result

    # ㅂ 불규칙
    for base in irregular.get("ㅂ불규칙", []):
        if base.endswith("다"):
            base_stem = base[:-1]
            cho, jung, jong = decompose(base_stem[-1])
            if jong == "ㅂ" and eomi_is_vowel:
                core = base_stem[:-1] + (compose(cho, jung, "") or base_stem[-1])
                for suffix in ["우", "오", "와", "워"]:
                    if stem.startswith(core + suffix):
                        return base

    # 르 불규칙
    for base in irregular.get("르불규칙", []):
        if not base.endswith("다"):
            continue
        base_stem = base[:-1]  # 예: '모르다' → '모르'
        last = base_stem[-1]
        cho, jung, jong = decompose(last)

        if cho == "ㄹ" and jung == "ㅡ" and eomi_is_vowel:
            prefix = base_stem[:-1]  # '모르' → '모'
            # 어미의 중성 추출
            ejung = decompose(eomi_first[0])[1] if eomi_first else ""

            # 후보 생성: 'ㄹ' + 어미 중성
            candidates = []
            if ejung:
                candidates.append(compose("ㄹ", ejung, ""))
            # 일반적으로 쓰이는 '라', '러'도 추가
            candidates += [compose("ㄹ", j, "") for j in ["ㅏ", "ㅓ"]]
            for new in candidates:
                if not new:
                    continue
                cand = prefix + new
                if stem.startswith(cand):
                    if debug:
                        print(f"[DEBUG] 르불규칙 복원: {stem} → {base} (후보: {cand})")
                    return base

    # 우 불규칙
    for base in irregular.get("우불규칙", []):
        if base.endswith("다"):
            base_stem = base[:-1]
            if base_stem.endswith("푸") and stem.startswith(base_stem[:-1] + "퍼"):
                return base

    # 여/하다 불규칙
    if "하다" in sum([irregular.get(k, []) for k in irregular], []):
        if stem.startswith("해") or stem.startswith("했") or stem.startswith("하였"):
            return "하다"

    # ㅎ 불규칙 사전 매핑
    h_map = {
        "하얘": "하얗다", "하얘요": "하얗다", "하얬": "하얗다",
        "노래": "노랗다", "노랬": "노랗다", "노래요": "노랗다",
        "그래": "그렇다", "그랬": "그렇다", "그래요": "그렇다"
    }
    if stem in h_map:
        return h_map[stem]

    # ㅎ 불규칙 일반화
    for base in irregular.get("ㅎ불규칙", []):
        if base.endswith("다"):
            bstem = base[:-1]
            if len(bstem) >= 2 and stem.startswith(bstem[:2]):
                return base

    # ㅡ 탈락 일반화
    if eomi_is_vowel:
        if stem.endswith("뻐"): return "예쁘다"
        if stem.endswith("퍼") and stem.startswith("슬"): return "슬프다"
        if stem.endswith("워") and stem.startswith("기"): return "기쁘다"

    # 과거형 복원 개선: 먹었 → 먹다, 지었 → 짓다, 갔 → 가다
    if stem.endswith("었") or stem.endswith("았"):
        key = stem[:-1]  # 예: '먹었' → '먹', '지었' → '지'
        candidates = []
    
        # 예외 처리: '갔' → '가다'
        if stem == "갔" or stem.startswith("갔"):
            if debug:
                print(f"[DEBUG] 과거형 예외 복원: {stem} → 가다")
            return "가다"

        # 사전 기반 복원: '먹' → '먹다', '지' → '짓다'
        for label in irregular:
            for base in irregular[label]:
                if not base.endswith("다"):
                    continue
                base_stem = base[:-1]
                if base_stem == key or base_stem.startswith(key):
                    if debug:
                        print(f"[DEBUG] 과거형 복원: {stem} → {base} (후보: {base_stem})")
                    return base

        # 복합형 처리: 슬퍼서 → 슬프다
        if eomi and stem.endswith(eomi):
            stem_root = stem[:-len(eomi)]  # '슬퍼서' → '슬퍼'
            # 슬퍼 → 슬프 복원
            if stem_root in ["슬퍼", "예뻐", "기워"]:
                base_map = {
                    "슬퍼": "슬프다",
                    "예뻐": "예쁘다",
                    "기워": "기쁘다"
                }
                if debug:
                    print(f"[DEBUG] 복합형 복원: {stem} → {base_map[stem_root]}")
                return base_map[stem_root]

        # 일반형 처리: '먹었' → '먹다' 직접 생성
        if debug:
            print(f"[DEBUG] 과거형 일반 복원: {stem} → {key}다")
        return key + "다"


    # 4. 종성 복원 (예: 하얘 → 하얗)
    last_char = stem[-1]
    cho, jung, jong = decompose(last_char)
    if jong == "":
        if "하얘" in stem: return "하얗"
        if "노래" in stem: return "노랗"
        if "까매" in stem: return "까맣"
        if "시퍼래" in stem: return "시퍼렇"

    # fallback
    flat = sum([irregular.get(k, []) for k in irregular], [])
    for base in flat:
        if stem == base[:-1]:
            return base

    return stem




# -------------------------
# 한글 음절 분해/조합 도구
# -------------------------
CHOS = ["ㄱ","ㄲ","ㄴ","ㄷ","ㄸ","ㄹ","ㅁ","ㅂ","ㅃ","ㅅ","ㅆ","ㅇ","ㅈ","ㅉ","ㅊ","ㅋ","ㅌ","ㅍ","ㅎ"]
JUNGS = ["ㅏ","ㅐ","ㅑ","ㅒ","ㅓ","ㅔ","ㅕ","ㅖ","ㅗ","ㅘ","ㅙ","ㅚ","ㅛ","ㅜ","ㅝ","ㅞ","ㅟ","ㅠ","ㅡ","ㅢ","ㅣ"]
JONGS = ["", "ㄱ","ㄲ","ㄳ","ㄴ","ㄵ","ㄶ","ㄷ","ㄹ","ㄺ","ㄻ","ㄼ","ㄽ","ㄾ","ㄿ","ㅀ","ㅁ","ㅂ","ㅄ","ㅅ","ㅆ","ㅇ","ㅈ","ㅊ","ㅋ","ㅌ","ㅍ","ㅎ"]

def decompose(ch):
    if not ch or len(ch)!=1:
        return ("", "", "")
    code = ord(ch)
    if not (0xAC00 <= code <= 0xD7A3):
        return ("", "", "")
    s_index = code - 0xAC00
    cho = CHOS[s_index // (21*28)]
    jung = JUNGS[(s_index % (21*28)) // 28]
    jong = JONGS[s_index % 28]
    return (cho,jung,jong)

def compose(cho,jung,jong):
    try:
        ci = CHOS.index(cho)
        ji = JUNGS.index(jung)
        ji2 = JONGS.index(jong)
    except ValueError:
        return None
    code = 0xAC00 + (ci*21 + ji)*28 + ji2
    return chr(code)

def is_vowel_initial(ch):
    if not ch:
        return False
    ch = ch[0]  # 한 글자만 사용
    cho, jung, jong = decompose(ch)
    return jung in "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"


def strip_jong(ch):
    cho,jung,jong = decompose(ch)
    if jong=="":
        return ch
    return compose(cho,jung,"") or ch


#################
#품사태깅
file_path = os.path.join(BASE_DIR, "Korean POS tags comparison chart.xlsx")
df = pd.read_excel(file_path)


# A열과 B열 이름 지정
df.rename(columns={df.columns[0]: "Tag", df.columns[1]: "Description"}, inplace=True)

# 품사 태그 사전 생성
tag_dict = dict(zip(df["Tag"], df["Description"]))

# 4. 복원된 어간 → Sejong 태그 추정 함수
def guess_stem_tag(word, affix_type=None):
    형용사_후보 = ["예쁘", "슬프", "기쁘", "노랗", "하얗", "까맣", "시퍼렇"]
    대명사_후보 = ["나", "너", "저", "우리", "너희", "그", "그녀", "이것", "저것"]
    if word in 형용사_후보:
        return "VA"
    if word in 대명사_후보:
        return "NP"
    # 조사면 명사로 추정
    if affix_type == "josa":
        return "NNG"
    # 어미면 동사로 추정
    if affix_type == "eomi":
        return "VV"
    # 기본값: 명사
    return "NNG"



# 5. 어미 태그 추정 함수
def guess_eomi_tag(eomi):
    if eomi == "다":
        return "EF"  # 종결 어미
    elif eomi in ["고", "서", "면", "니까"]:
        return "EC"  # 연결 어미
    elif eomi in ["자", "라", "죠"]:
        return "EF"  # 변형된 종결 어미
    else:
        return "ETM"  # 전성 어미 (기본값)

# 6. 태깅 함수
def tag_morphemes(stem, eomi):
    stem_tag = guess_stem_tag(stem)
    eomi_tag = guess_eomi_tag(eomi)
    stem_desc = tag_dict.get(stem_tag, "설명 없음")
    eomi_desc = tag_dict.get(eomi_tag, "설명 없음")
    return (stem, stem_tag, stem_desc), (eomi, eomi_tag, eomi_desc)




##############################
def analyze_sentence_with_description(sentence, debug=False):
    irregular = load_irregular()
    josa_list = load_affix_list(JOSA_FILE)
    eomi_list = sorted(set(load_affix_list(EOMI_FILE)), key=len, reverse=True)
    tokens = tokenize(sentence)
    results = []

    def split_eomi_tail(tail, eomi_list):
        result = []
        remain = tail
        while remain:
            matched = False
            for eomi in eomi_list:
                if remain.startswith(eomi):
                    result.append(eomi)
                    remain = remain[len(eomi):]
                    matched = True
                    break
            if not matched:
                break
        return result if result else [tail]

    for token in tokens:
        if re.fullmatch(r"[.,!?;:()\"'`]+", token):
            results.append({
                "token": token,
                "type": "punct",
                "stem": token,
                "stem_pos": None,
                "stem_desc": None,
                "affix_parts": []
            })
            continue

        stem, affix, affix_type = split_affix(token, josa_list, eomi_list)

        # 복원 조건 제한
        if affix_type == "eomi" and guess_stem_tag(stem, affix_type) == "VV":
            restored = restore_irregular_rigorous(stem, affix, irregular, debug=debug)
        else:
            restored = stem


        stem_tag = guess_stem_tag(restored, affix_type)
        stem_desc = tag_dict.get(stem_tag, "설명 없음")
        affix_info_list = []

        if affix_type == "eomi":
            eomi_parts = split_eomi_tail(affix, eomi_list)
            for part in eomi_parts:
                tag = guess_eomi_tag(part)
                desc = tag_dict.get(tag, "설명 없음")
                affix_info_list.append((part, tag, desc))
        elif affix_type == "josa":
            tag = build_josa_pos_map(josa_list).get(affix, "JX")
            desc = tag_dict.get(tag, "설명 없음")
            affix_info_list.append((affix, tag, desc))

        results.append({
            "token": token,
            "type": affix_type if affix else "word",
            "stem": restored,
            "stem_pos": stem_tag,
            "stem_desc": stem_desc,
            "affix_parts": affix_info_list
        })

    return results


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("[ERROR] 분석할 파일 경로를 지정하세요.")
        sys.exit(1)

    file_path = sys.argv[1]

    # 파일 존재 여부 확인
    if not os.path.exists(file_path):
        print(f"[ERROR] 파일을 찾을 수 없습니다: {file_path}")
        sys.exit(1)

    print(f"[INFO] 파일 로드 시도: {file_path}\n")

    # 여러 인코딩 시도
    encodings_to_try = ["utf-8-sig", "utf-8", "cp949", "euc-kr"]
    file_content = None

    for enc in encodings_to_try:
        try:
            with open(file_path, encoding=enc) as f:
                file_content = f.readlines()
            print(f"[INFO] 파일을 성공적으로 읽었습니다. 인코딩: {enc}")
            break
        except UnicodeDecodeError:
            continue

    if file_content is None:
        print("[ERROR] 파일을 어떤 인코딩으로도 읽을 수 없습니다.")
        sys.exit(1)

    # 각 줄 분석
    for line in file_content:
        line = line.strip()
        if not line:
            continue

        result = analyze_sentence_with_description(line)
        print(f"\n▶ 문장: {line}")
        for r in result:
            print(f"[{r['token']}] → {r['stem']}/{r['stem_pos']}")
            for part, tag, desc in r["affix_parts"]:
                 print(f"    + {part}/{tag}")






