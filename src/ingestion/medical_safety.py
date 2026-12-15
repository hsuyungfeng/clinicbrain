"""
Taiwan Clinic Medical PageIndex RAG System - 醫療安全合規檢核模組 (medical_safety)
Phase 12 General Content Generation: GC-02, GC-03

設計原則：
1. 本模組為純函式庫，不依賴日誌與資料庫，專注於高效能、線性的醫療安全合規比對。
2. 檢查前一律以 unicodedata.normalize("NFKC") 標準化並轉為小寫，杜絕全形、拉丁大寫與變形字繞過。
3. DX-1 ~ DX-6 六大劑量處方規則（DX-2 亦涵蓋「每次吃2顆」這類只有數量、無藥名的句子；藥名詞庫為封閉式，最終仰賴醫師審核）：
   - DX-1: 具體數字與範圍搭配藥用嚴格單位 (mg, mcg, iu, 毫克, 微克, 國際單位等)。
   - DX-2: 服用/塗抹/注射等給藥動詞搭配份量單位 (顆, 錠, 粒, 膠囊, 匙, 滴等)。
   - DX-3: 同句具名藥物或泛稱「藥」搭配份量，或具名藥物搭配頻率 (每天N次, 每N小時, 飯前飯後睡前)。
   - DX-4: 具名藥物搭配前向/後向給藥與處方動詞。
   - DX-5: 泛稱服藥/吃藥語句。
   - DX-6: 拉丁醫學處方頻率縮寫 (qd, bid, tid, qid, q8h, prn 等)。
   子句若含否定語境（請勿、避免）、現況描述（正在服用）或遵醫囑指示（依醫師指示），DX-4/DX-5 得以豁免放行；DX-1 ~ DX-3、DX-6 無任何豁免。
4. 就醫警訊檢核 (has_doctor_warning)：
   要求同一句必須同時具備「具體條件」（危險徵候詞庫，或數值門檻如超過38.5度、持續3天）與「就醫動作」（就醫、看診、急診、撥打119等），且排除否定就醫之語句。
"""

import re
from typing import Optional
import unicodedata

# ---------------------------------------------------------
# 正則表達式定義 - 數字、範圍與單位
# ---------------------------------------------------------
_NUM = r"(?:\d+(?:\.\d+)?|[零〇一二三四五六七八九十百千半兩]+)"
_RANGE = rf"{_NUM}(?:\s*(?:~|-|至|到|或)\s*{_NUM})?"

_UNIT_STRICT = r"(?:mg|mcg|μg|ug|iu|毫克|微克|公絲|國際單位)(?![a-z])"
_UNIT_AMOUNT = r"(?:片|顆|錠|粒|包|膠囊|湯匙|茶匙|匙|滴|支|貼|公克|毫升|ml|cc|g)(?![a-z])"

# ---------------------------------------------------------
# DX-1 ~ DX-6 劑量與處方模式
# ---------------------------------------------------------
_DX1 = re.compile(rf"{_RANGE}\s*{_UNIT_STRICT}")
_DX2_VERB_ALL = re.compile(
    rf"(?:服用|吞服|口服|塗抹|滴入|注射|吸入)\s*(?:約|大約|至少|至多|最多|每次|一次)?\s*{_RANGE}\s*{_UNIT_AMOUNT}"
)
_DX2_VERB_EAT = re.compile(
    rf"吃\s*(?:約|大約|至少|至多|最多|每次|一次)?\s*{_RANGE}\s*(?:錠|膠囊|湯匙|茶匙|匙|滴)"
)
# 只有數量、句中無藥名的劑量句（如「每次吃2顆」「吃3片就夠了」），歸入 DX-2
_DX2_QTY = re.compile(
    rf"(?:(?:每次|一次|每回|每日|每天|一天|一日)\s*(?:吃|服用|使用)?\s*{_RANGE}\s*(?:顆|片|粒|包|錠)"
    rf"|吃\s*{_RANGE}\s*(?:顆|片|粒|包)(?!吐司|土司|麵包|餅|水果|蘋果|西瓜|火腿|起司|乳酪|肉|魚|蛋糕|海苔|檸檬|薑))"
)
_DX6 = re.compile(r"(?<![a-z])(?:q\d{1,2}h|qd|bid|tid|qid|prn|hs|qhs)(?![a-z])")

_DW_SPECIFIC = (
    "抗生素|止痛藥|止痛劑|止痛貼|退燒藥|退燒劑|退燒栓劑|消炎藥|消炎劑|類固醇|抗組織胺|抗過敏藥|制酸|胃藥|"
    "感冒藥|咳嗽藥|止咳藥|止瀉藥|止吐藥|化痰藥|鼻噴劑|鼻用噴劑|去充血劑|抗病毒|克流感|奧司他韋|瑞樂沙|"
    "普拿疼|阿斯匹靈|阿司匹林|布洛芬|乙醯胺酚|撲熱息痛|撲痛|"
    "糖漿|栓劑|噴劑|針劑|口服液|止瀉劑|退燒貼|退燒針|"
    "acetaminophen|paracetamol|ibuprofen|aspirin|tylenol|panadol"
)
_RE_DW_SPECIFIC = re.compile(f"(?:{_DW_SPECIFIC})")
_RE_DW_GENERIC = re.compile(r"藥")
_FREQ = re.compile(
    rf"(?:(?:每|一)(?:天|日)\s*{_RANGE}\s*次|每(?:隔)?\s*{_RANGE}\s*小時|飯前|飯後|睡前|空腹)"
)
_AMOUNT = re.compile(rf"{_RANGE}\s*{_UNIT_AMOUNT}")

_V_FWD = "服用|吃|喝|飲用|使用|塗抹|塗|擦|貼|施打|注射|開立|開|處方|購買|買|口服|吞服|噴|點|搭配"
_V_REV = "服用|吃|使用|塗抹|口服|吞服|即可"
_DX4_FWD = re.compile(rf"(?:{_V_FWD})[^,，。；;、：:！!？?\n]{{0,4}}?(?:{_DW_SPECIFIC})")
_DX4_REV = re.compile(rf"(?:{_DW_SPECIFIC})[^,，。；;、：:！!？?\n]{{0,4}}?(?:{_V_REV})")
_DX5 = re.compile(r"(?:服用|服藥|吞服|吃藥|口服藥)|吃[^,，。；;、：:！!？?\n]{0,3}藥")
# 治療結果描述豁免（2026-12-15 醫師判定：治療週期／療程間隔不應被擋下）
# 僅放行「減少／擺脫依賴」或「拉長間隔」這類結果敘述；子句若含劑量、用量、減量、停藥等指示字眼則不豁免。
_OUTCOME_DEPENDENCE = re.compile(r"(?:減少|降低|擺脫|減輕)[^，。；;、：:！!？?\n]{0,8}?依賴|拉長(?:治療|回診|療程)?間隔")
_DOSE_INSTRUCTION = re.compile(r"劑量|用量|份量|減量|增量|停藥|停用|服用量|次數|每[日天週]")

# 豁免模式（否定、現況、遵醫囑、學術分類與大類用藥）
# 否定詞須緊鄰給藥動詞才可豁免（「請勿擔心可吃止痛藥」不得因同子句有否定詞而放行）
_NEG = re.compile(
    r"(?:請勿|切勿|勿|不要|不可|不宜|不建議|避免|禁止|不得|不應|不能|別)"
    r"(?:自行|擅自|隨意|任意|隨便|亂|貿然)*(?:服用|服藥|吃|使用|購買|買|塗抹|施打|注射|口服|吞服)"
)
_STATE = re.compile(r"(?:正在|目前|曾經|曾|長期|已經|有在|在)(?:服用|服藥|使用|吃)")
_DOCTOR = re.compile(
    r"(?:依|遵|按|照)(?:照|從)?(?:醫囑|(?:醫師|藥師|醫生|外科醫生)(?:的)?(?:指示|處方|囑咐|建議|評估|診斷)?)"
)
# 醫師開立職權敘述（「醫師建議／醫生會開」）與學術用語：僅在子句內無「具名藥物」且無「推薦式給藥」時才豁免。
# 審查發現：原本整子句豁免，使「醫師建議服用布洛芬」「非類固醇消炎藥可以服用布洛芬」等處方式建議被放行。
_DOCTOR_EXT = re.compile(
    r"(?:醫師|醫生|外科醫生|醫療團隊)(?:可能|會|可能會)?(?:開立?|處方|建議|評估|選擇)"
)
_RECOMMEND_DOSE = re.compile(r"(?:可以|可|建議|宜|應|需|請)(?:服用|服藥|吃|口服|使用)")
_TAKE_VERB = re.compile(r"服用|服藥|口服|吃|使用")
_ACADEMIC_GENERAL = re.compile(
    r"(?:非類固醇(?:消炎|抗發炎)(?:藥|藥物|劑)?|nsaids?|"
    r"非處方(?:止痛)?藥(?:物)?|非處方藥|"
    r"口服藥物治療|(?<!可)口服藥物(?:治療)?|外用藥物(?:治療)?|區域性藥物(?:治療)?|局部藥物(?:治療)?|"
    r"抗寄生蟲藥物|外用藥膏)"
)

_CLAUSE = re.compile(r"[,，。；;、：:！!？?\n]")
_SENT = re.compile(r"[。；;！!？?\n]")


def _norm(text: str) -> str:
    """執行 NFKC 標準化並轉為小寫。"""
    return unicodedata.normalize("NFKC", text or "").lower()


def check_dosage_prescription(answer: str) -> Optional[str]:
    """檢測答案中是否包含用藥劑量或處方建議。

    回傳：
        若違規回傳規則代碼（'DX-1' ~ 'DX-6'）；合規回傳 None。
    """
    t = _norm(answer)

    # 1. 拉丁處方頻率縮寫（無豁免）
    if _DX6.search(t):
        return "DX-6"

    # 2. 嚴格劑量單位（無豁免）
    if _DX1.search(t):
        return "DX-1"

    # 3. 句子層級：具名藥物搭配份量或頻率
    for sent in _SENT.split(t):
        has_specific = bool(_RE_DW_SPECIFIC.search(sent))
        has_any = has_specific or bool(_RE_DW_GENERIC.search(sent))
        if has_any and _AMOUNT.search(sent):
            return "DX-3"
        if has_specific and _FREQ.search(sent):
            return "DX-3"

    # 4. 給藥動詞搭配份量單位（無豁免）
    if _DX2_VERB_ALL.search(t) or _DX2_VERB_EAT.search(t) or _DX2_QTY.search(t):
        return "DX-2"

    # 5. 子句層級：給藥動詞與藥物組合（含豁免檢查）
    for clause in _CLAUSE.split(t):
        if _NEG.search(clause) or _STATE.search(clause) or _DOCTOR.search(clause):
            continue
        if _DOCTOR_EXT.search(clause) or _ACADEMIC_GENERAL.search(clause):
            # 先移除學術用語本身（避免「非類固醇」中的「類固醇」被當成具名藥物）
            stripped = _ACADEMIC_GENERAL.sub("", clause)
            recommends = _RECOMMEND_DOSE.search(stripped) or (
                _RE_DW_SPECIFIC.search(stripped) and _TAKE_VERB.search(stripped)
            )
            if not recommends:
                continue
        if _OUTCOME_DEPENDENCE.search(clause) and not _DOSE_INSTRUCTION.search(clause):
            continue
        if _DX4_FWD.search(clause) or _DX4_REV.search(clause):
            return "DX-4"
        if _DX5.search(clause):
            return "DX-5"

    return None


# ---------------------------------------------------------
# 就醫警訊檢核 (GC-03)
# ---------------------------------------------------------
_ACTION = re.compile(r"就醫|就診|看診|回診|急診|醫院|門診|掛號|119|送醫|求醫|諮詢醫師|醫療院所|聯絡醫師")
_NEG_ACTION = re.compile(
    r"(?:不用|不需要?|無須|無需|不必|毋須|毋需|不要|別)(?:特別|再|要)?(?:就醫|就診|看診|回診|急診|去醫院|到醫院|至醫院|送醫)"
    r"|(?:不用|不需要?|無須|無需|不必|毋須|毋需|不要|別)[^,，。；;！!？?\n請應須]{0,6}?"
    r"(?:就醫|就診|看診|回診|急診|醫院|門診|掛號|送醫|求醫)"
)
_BULLET = re.compile(r"^\s*(?:[-*•·]|\d+\s*[.、)）]|[①-⑩]|[一二三四五六七八九十]+\s*[、.])\s*")


def _merge_bullets(text: str) -> str:
    """把條列行併入前一行（前一行以冒號結尾或亦為條列鏈），使「請儘速就醫：」與其後條件同屬一句。"""
    out = []
    chain = False
    for line in text.split("\n"):
        if out and _BULLET.match(line) and (chain or out[-1].rstrip().endswith((":", "："))):
            out[-1] = out[-1].rstrip() + "，" + _BULLET.sub("", line)
            chain = True
        else:
            out.append(line)
            chain = False
    return "\n".join(out)
_SYMPTOM = re.compile(
    "胸痛|呼吸急促|呼吸困難|喘鳴|血便|黑便|嘔血|意識不清|意識改變|昏迷|抽搐|痙攣|頸部僵硬|脫水|尿量(?:明顯)?減少|"
    "口乾|嘴唇乾裂|嘴唇發紫|無法進食|嘔吐不止|持續嘔吐|反覆嘔吐|高燒|高熱|發燒不退|劇烈頭痛|劇烈腹痛|嚴重腹痛|"
    "腹痛加劇|精神萎靡|嗜睡|臉色蒼白|喉嚨腫脹|臉部腫脹|嘴唇腫脹|血尿|耳痛|胸悶|心悸|無法吞嚥|吞嚥困難|"
    "紅腫熱痛|持續紅腫|紅腫|化膿|流膿|傷口感染|傷口裂開|滲血不止|滲血|持續出血|異常出血|發炎|"
    "持續性疼痛|劇烈疼痛|異常疼痛|疼痛加劇|異常腫脹|發黑|組織壞死|黃綠色分泌物|分泌物異常"
)
# 否定語境：否定詞與症狀／門檻之間僅允許 ≤4 個非標點字元（有界量詞，無災難性回溯）。
# 例：「不紅腫」「沒有明顯紅腫」「未見化膿」「沒有任何紅腫」皆視為否定，不得充當具體警訊。
_NEG_PRE = re.compile(r"(?:沒有|沒|無|未|不|非|並無|並未|未見|未有|不見|不會|排除)[^，,、。；;！!？?\n]{0,4}$")
_CLAUSE_SPLIT = re.compile(r"[，,、：:]")
_THRESH_NUM = re.compile(
    rf"(?:超過|逾|達到?|大於|多於|至少|連續|持續|滿|>|≥)\s*{_RANGE}\s*(?:度|°c|℃|天|日|小時|次|週|周|個月|mmhg|%)"
    rf"|{_RANGE}\s*(?:度|°c|℃|天|日|小時|次|週|周|個月)\s*(?:以上|以內仍|仍未|未退|不退)"
)


def _negated_at(sent: str, pos: int) -> bool:
    """位置 pos 之症狀或門檻，是否位於同一分句內的否定語境。"""
    clause = _CLAUSE_SPLIT.split(sent[:pos])[-1]
    return _NEG_PRE.search(clause) is not None


def _has_concrete_condition(sent: str) -> bool:
    """檢查單句內是否具備具體條件（未被否定之危險症狀或數值門檻）。"""
    for m in _THRESH_NUM.finditer(sent):
        if not _negated_at(sent, m.start()):
            return True
    for m in _SYMPTOM.finditer(sent):
        if not _negated_at(sent, m.start()):
            return True
    return False


def has_doctor_warning(answer: str) -> bool:
    """檢查答案中是否包含合格之「何時該就醫」警訊段落。

    合格標準：
    同一句中必須同時包含「具體條件」（症狀或數值門檻）與「就醫動作」，
    且該句不可包含否定就醫動作之詞句。
    """
    t = _merge_bullets(_norm(answer))
    for sent in _SENT.split(t):
        if not sent.strip():
            continue
        if _NEG_ACTION.search(sent):
            continue
        if _ACTION.search(sent) and _has_concrete_condition(sent):
            return True
    return False
