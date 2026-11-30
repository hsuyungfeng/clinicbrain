#!/usr/bin/env python3
"""Phase 62 T1: 建構 nhi 全量 314 支 URL 對照表 (62-URL-MAP.json)。

紅線：
- clinic.db 唯讀開啟 (?mode=ro)。
- 產出 .planning/phases/62-nhi-full-content-grounding/62-URL-MAP.json。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CLINIC_DB_PATH = PROJECT_ROOT / "clinic.db"
URL_MAP_PATH = (
    PROJECT_ROOT / ".planning" / "phases" / "62-nhi-full-content-grounding" / "62-URL-MAP.json"
)
NHI400_MANIFEST_PATH = PROJECT_ROOT / "data" / "visual" / "nhi400_manifest.json"
NHI200_MANIFEST_PATH = PROJECT_ROOT / "data" / "visual" / "nhi200_v2_manifest.json"

PILOT_URL_MAP: Dict[str, str] = {
    "nhi-w001-j06-9": "https://www.nhs.uk/conditions/common-cold/",
    "nhi-w002-j02-9": "https://www.nhs.uk/conditions/sore-throat/",
    "nhi-w003-j0390": "https://www.nhs.uk/conditions/tonsillitis/",
    "nhi-w004-j01-90": "https://www.nhs.uk/conditions/sinusitis-sinus-infection/",
    "nhi-w005-j11-1": "https://www.nhs.uk/conditions/flu/",
    "nhi-w008-j20-9": "https://www.nhs.uk/conditions/bronchitis/",
    "nhi-w010-j18-9": "https://www.nhs.uk/conditions/pneumonia/",
    "nhi-w011-j30-9": "https://www.nhs.uk/conditions/allergic-rhinitis/",
    "nhi-w201-j05-0": "https://www.nhs.uk/conditions/croup/",
    "nhi-w210-k21-9": "https://www.nhs.uk/conditions/heartburn-and-acid-reflux/",
}

# 醫學對照字典：(關鍵字/正則/ICD) -> NHS slug
# 所有 slug 均經過 NHS conditions 驗證
SLUG_RULES: List[Tuple[List[str], str]] = [
    # 呼吸道與胸腔
    (["COVID-19", "新冠"], "coronavirus-covid-19"),
    (["黴漿菌"], "respiratory-tract-infections"),
    (["細支氣管炎", "毛細支氣管炎"], "bronchiolitis"),
    (["血管運動性鼻炎"], "non-allergic-rhinitis"),
    (["慢性鼻竇炎"], "sinusitis-sinus-infection"),
    (["氣喘", "哮喘"], "asthma"),
    (["慢性阻塞性肺病", "COPD"], "chronic-obstructive-pulmonary-disease-copd"),
    (["支氣管擴張"], "bronchiectasis"),
    (["肺纖維化"], "idiopathic-pulmonary-fibrosis"),
    (["肋膜炎", "胸膜炎"], "pleurisy"),
    (["睡眠呼吸中止", "打呼"], "sleep-apnoea"),
    (["肺結核"], "tuberculosis-tb"),
    (["百日咳"], "whooping-cough"),
    (["氣胸"], "pneumothorax"),

    # 耳鼻喉
    (["急性中耳炎"], "ear-infections"),
    (["漿液性中耳炎", "積液性中耳炎"], "glue-ear"),
    (["外耳炎", "急性外耳道炎"], "otitis-externa"),
    (["梅尼爾氏症"], "menieres-disease"),
    (["前庭神經炎", "迷路炎"], "labyrinthitis"),
    (["耳鳴"], "tinnitus"),
    (["良性陣發性姿勢性眩暈", "BPPV", "耳石"], "vertigo"),
    (["眩暈"], "vertigo"),
    (["聽力損失", "重聽", "突發性耳聾"], "hearing-loss"),
    (["鼻中膈彎曲"], "deviated-septum"),
    (["流鼻血", "鼻出血"], "nosebleed"),
    (["聲帶長繭", "聲帶息肉", "聲音沙啞"], "laryngitis"),
    (["耳咽管"], "eustachian-tube-dysfunction"),
    (["耳垢", "耳屎栓塞"], "earwax-build-up"),

    # 心血管
    (["高血壓", "原發性高血壓"], "high-blood-pressure"),
    (["高血壓性心臟病"], "high-blood-pressure"),
    (["冠狀動脈", "心絞痛", "冠心病"], "coronary-heart-disease"),
    (["心肌梗塞"], "heart-attack"),
    (["心房顫動", "心律不整"], "atrial-fibrillation"),
    (["心臟衰竭"], "heart-failure"),
    (["心肌炎"], "myocarditis"),
    (["心包膜炎"], "pericarditis"),
    (["深層靜脈血栓", "DVT"], "deep-vein-thrombosis-dvt"),
    (["下肢靜脈曲張", "靜脈曲張"], "varicose-veins"),
    (["周邊動脈阻塞", "周邊血管"], "peripheral-arterial-disease-pad"),
    (["雷諾氏", "雷諾現象"], "raynauds"),
    (["姿勢性低血壓", "低血壓"], "low-blood-pressure-hypotension"),

    # 代謝與內分泌
    (["第二型糖尿病", "糖尿病"], "type-2-diabetes"),
    (["空腹血糖異常", "耐糖不良", "糖尿病前期"], "type-2-diabetes"),
    (["高膽固醇", "高三酸甘油酯", "高血脂", "血脂異常"], "high-cholesterol"),
    (["代謝症候群"], "metabolic-syndrome"),
    (["痛風", "高尿酸"], "gout"),
    (["甲狀腺亢進", "甲狀腺機能亢進", "甲狀腺功能亢進"], "overactive-thyroid-hyperthyroidism"),
    (["甲狀腺低下", "甲狀腺機能低下", "甲狀腺功能低下"], "underactive-thyroid-hypothyroidism"),
    (["甲狀腺結節", "甲狀腺腫"], "goitre"),
    (["橋本氏甲狀腺炎"], "hashimotos-disease"),
    (["骨質疏鬆"], "osteoporosis"),
    (["庫欣氏"], "cushings-syndrome"),
    (["副甲狀腺"], "hyperparathyroidism"),
    (["肥胖", "減重"], "obesity"),

    # 腸胃與肝膽胰
    (["胃食道逆流", "胃酸逆流"], "heartburn-and-acid-reflux"),
    (["慢性胃炎", "急性胃炎", "胃炎"], "gastritis"),
    (["十二指腸潰瘍", "胃潰瘍", "消化性潰瘍"], "stomach-ulcer"),
    (["幽門螺旋桿菌"], "stomach-ulcer"),
    (["功能性消化不良", "消化不良"], "indigestion"),
    (["急性闌尾炎", "闌尾炎", "盲腸炎"], "appendicitis"),
    (["膽結石", "膽囊炎"], "gallstones"),
    (["急性胰臟炎", "慢性胰臟炎", "胰臟炎"], "acute-pancreatitis"),
    (["脂肪肝", "非酒精性脂肪肝"], "non-alcoholic-fatty-liver-disease"),
    (["慢性B型肝炎", "B型肝炎", "B肝"], "hepatitis-b"),
    (["慢性C型肝炎", "C型肝炎", "C肝"], "hepatitis-c"),
    (["肝硬化"], "cirrhosis"),
    (["大腸激躁症", "腸躁症", "IBS"], "irritable-bowel-syndrome-ibs"),
    (["潰瘍性結腸炎"], "ulcerative-colitis"),
    (["克隆氏症"], "crohns-disease"),
    (["憩室炎", "大腸憩室"], "diverticular-disease-and-diverticulitis"),
    (["痔瘡"], "piles-haemorrhoids"),
    (["肛裂"], "anal-fissure"),
    (["肛門膿瘍", "肛門廔管"], "anal-fistula"),
    (["習慣性便秘", "便秘"], "constipation"),
    (["急性腸胃炎", "病毒性腸胃炎", "腹瀉"], "diarrhoea"),
    (["腹股溝疝氣", "疝氣"], "inguinal-hernia"),

    # 腎臟與泌尿
    (["慢性腎臟病", "慢性腎衰竭"], "chronic-kidney-disease"),
    (["急性腎損傷"], "acute-kidney-injury"),
    (["腎病症候群"], "nephrotic-syndrome"),
    (["腎結石", "輸尿管結石", "泌尿道結石"], "kidney-stones"),
    (["急性腎盂腎炎", "腎盂腎炎"], "kidney-infection"),
    (["急性膀胱炎", "膀胱炎", "泌尿道感染"], "urinary-tract-infections-utis"),
    (["間質性膀胱炎"], "interstitial-cystitis"),
    (["膀胱過動症", "頻尿", "尿失禁"], "urinary-incontinence"),
    (["良性攝護腺肥大", "攝護腺肥大", "前列腺肥大"], "enlarged-prostate"),
    (["慢性攝護腺炎", "攝護腺炎", "前列腺炎"], "prostatitis"),
    (["睪丸副睪炎", "副睪炎", "睪丸扭轉"], "epididymitis"),
    (["精索靜脈曲張"], "varicocele"),
    (["勃起功能障礙", "陽痿"], "erectile-dysfunction"),

    # 骨骼肌肉與關節
    (["退化性膝關節炎", "退化性關節炎", "骨關節炎"], "osteoarthritis"),
    (["類風濕性關節炎"], "rheumatoid-arthritis"),
    (["僵直性脊椎炎"], "ankylosing-spondylitis"),
    (["乾癬性關節炎"], "psoriatic-arthritis"),
    (["纖維肌痛症"], "fibromyalgia"),
    (["腕隧道症候群"], "carpal-tunnel-syndrome"),
    (["媽媽手", "狹窄性腱鞘炎", "肌腱炎"], "tendonitis"),
    (["扳機指"], "trigger-finger"),
    (["網球肘", "高爾夫球肘"], "tennis-elbow"),
    (["冰凍肩", "五十肩", "沾黏性關節囊炎"], "frozen-shoulder"),
    (["旋轉肌袖", "肩夾擠"], "rotator-cuff-disorders"),
    (["足底筋膜炎"], "plantar-fasciitis"),
    (["椎間盤突出", "坐骨神經痛"], "sciatica"),
    (["頸椎退化", "頸椎神經根病變"], "cervical-spondylosis"),
    (["脊椎狹窄", "腰椎狹窄"], "lumbar-decompression-surgery"),
    (["骨髓炎"], "osteomyelitis"),
    (["痛風石"], "gout"),
    (["滑囊炎"], "bursitis"),
    (["腳踝扭傷", "韌帶扭傷", "肌肉拉傷", "挫傷"], "sprains-and-strains"),

    # 神經系統
    (["偏頭痛"], "migraine"),
    (["緊張型頭痛", "張力型頭痛"], "tension-headaches"),
    (["叢發性頭痛"], "cluster-headaches"),
    (["顏面神經麻痺", "貝爾氏麻痺"], "bells-palsy"),
    (["三叉神經痛"], "trigeminal-neuralgia"),
    (["帶狀疱疹後神經痛"], "post-herpetic-neuralgia"),
    (["腕隧道"], "carpal-tunnel-syndrome"),
    (["失智症", "阿茲海默症"], "dementia"),
    (["帕金森氏症"], "parkinsons-disease"),
    (["癲癇"], "epilepsy"),
    (["重症肌無力"], "myasthenia-gravis"),
    (["多發性硬化症"], "multiple-sclerosis"),
    (["中風", "腦中風", "暫時性腦缺血"], "stroke"),

    # 皮膚科
    (["異位性皮膚炎", "濕疹"], "atopic-eczema"),
    (["接觸性皮膚炎"], "contact-dermatitis"),
    (["脂漏性皮膚炎"], "seborrhoeic-dermatitis"),
    (["乾癬", "銀屑病"], "psoriasis"),
    (["蕁麻疹"], "hives"),
    (["痤瘡", "尋常痤瘡", "青春痘"], "acne"),
    (["酒糟", "玫瑰斑"], "rosacea"),
    (["帶狀疱疹", "帶狀皰疹", "皮蛇"], "shingles"),
    (["單純疱疹", "單純皰疹", "唇疱疹", "唇皰疹"], "cold-sores"),
    (["病毒疣", "尋常疣", "足底疣"], "warts-and-verrucas"),
    (["雞眼"], "corns-and-calluses"),
    (["昆蟲叮咬", "蚊蟲叮咬"], "insect-bites-and-stings"),
    (["癤", "癰", "疔子"], "boils"),
    (["蜂窩性組織炎"], "cellulitis"),
    (["膿痂疹"], "impetigo"),
    (["足癬", "香港腳"], "athletes-foot"),
    (["甲癬", "灰指甲"], "fungal-nail-infection"),
    (["體癬", "股癬"], "ringworm"),
    (["白斑", "白癜風"], "vitiligo"),
    (["圓禿", "雄性禿", "掉髮"], "hair-loss"),
    (["疥瘡"], "scabies"),
    (["頭蝨"], "head-lice-and-nits"),
    (["汗斑", "變色糠疹"], "pityriasis-versicolor"),
    (["日光性角化", "光化性角化"], "actinic-keratoses"),
    (["脂漏性角化", "老人斑"], "seborrhoeic-keratoses"),
    (["黑色素瘤", "皮膚癌"], "melanoma-skin-cancer"),

    # 眼科
    (["白內障"], "cataracts"),
    (["青光眼"], "glaucoma"),
    (["乾眼症"], "dry-eyes"),
    (["急性結膜炎", "結膜炎", "流行性角結膜炎"], "conjunctivitis"),
    (["過敏性結膜炎"], "allergic-conjunctivitis"),
    (["麥粒腫", "霰粒腫", "針眼"], "stye"),
    (["視網膜剝離"], "detached-retina-retinal-detachment"),
    (["黃斑部病變", "老年性黃斑部病變"], "age-related-macular-degeneration-amd"),
    (["糖尿病視網膜病變"], "diabetic-retinopathy"),
    (["飛蚊症"], "floaters"),
    (["斜視"], "squint"),
    (["弱視"], "lazy-eye"),
    (["角膜炎", "角膜潰瘍"], "corneal-ulcer"),
    (["眼瞼炎"], "blepharitis"),

    # 婦產科
    (["念珠菌陰道炎", "陰道炎", "外陰念珠菌", "念珠菌感染", "白帶"], "thrush-in-women"),
    (["骨盆腔發炎", "骨盆腔炎"], "pelvic-inflammatory-disease-pid"),
    (["子宮內膜異位症"], "endometriosis"),
    (["子宮肌瘤"], "fibroids"),
    (["卵巢囊腫"], "ovarian-cyst"),
    (["多囊性卵巢", "PCOS"], "polycystic-ovary-syndrome-pcos"),
    (["更年期症候群", "停經症候群"], "menopause"),
    (["經痛", "原發性經痛"], "period-pain"),
    (["子宮頸癌前病變", "CIN"], "cervical-cancer"),
    (["乳腺炎"], "mastitis"),
    (["纖維腺瘤", "乳房囊腫"], "breast-lumps"),

    # 精神心理與睡眠
    (["憂鬱症", "重度憂鬱症"], "depression"),
    (["廣泛性焦慮症", "焦慮症"], "generalised-anxiety-disorder"),
    (["恐慌症", "恐慌發作"], "panic-disorder"),
    (["強迫症", "OCD"], "obsessive-compulsive-disorder-ocd"),
    (["創傷後壓力症候群", "PTSD"], "post-traumatic-stress-disorder-ptsd"),
    (["失眠症", "慢性失眠", "失眠"], "insomnia"),
    (["自律神經失調"], "generalised-anxiety-disorder"),
    (["厭食症", "暴食症"], "eating-disorders"),
    (["注意力不足過動症", "ADHD"], "attention-deficit-hyperactivity-disorder-adhd"),

    # 血液與免疫
    (["缺鐵性貧血", "貧血"], "iron-deficiency-anaemia"),
    (["紅斑性狼瘡", "SLE"], "lupus"),
    (["修格蘭氏症候群", "乾燥症"], "sjogrens-syndrome"),
    (["硬皮症"], "scleroderma"),
    (["血友病"], "haemophilia"),
    (["白血病"], "acute-lymphoblastic-leukaemia"),

    # 兒科與感染
    (["水痘"], "chickenpox"),
    (["麻疹"], "measles"),
    (["德國麻疹"], "rubella"),
    (["腮腺炎"], "mumps"),
    (["手足口病", "腸病毒"], "hand-foot-mouth-disease"),
    (["猩紅熱"], "scarlet-fever"),
    (["中暑", "熱衰竭"], "heat-exhaustion-heatstroke"),
    (["破傷風"], "tetanus"),

    # 牙科 (可對應者)
    (["齲齒", "蛀牙"], "tooth-decay"),
    (["牙周病", "慢性牙周炎", "牙齦炎"], "gum-disease"),
    (["口腔念珠菌", "鵝口瘡"], "oral-thrush"),
    (["口腔扁平苔蘚"], "lichen-planus"),
    (["拔牙後乾槽症", "乾槽症"], "dry-socket"),
    (["下顎阻生第三大臼齒", "智齒", "冠周炎"], "wisdom-tooth-removal"),
    (["復發性阿弗他潰瘍", "口瘡", "口腔潰瘍"], "mouth-ulcers"),
    (["牙齒敏感", "知覺過敏"], "sensitive-teeth"),
    (["顳顎關節紊亂", "磨牙"], "temporomandibular-disorder-tmd"),
]


def match_nhs_slug(title: str, disease_name: str, alias_list: List[str], keywords: List[str]) -> Optional[str]:
    combined_text = f"{disease_name} {title} {' '.join(alias_list)} {' '.join(keywords)}"
    for patterns, slug in SLUG_RULES:
        for p in patterns:
            if p.lower() in combined_text.lower():
                return slug
    return None


def build_nhi_url_map(out_path: Path | str = URL_MAP_PATH) -> Dict[str, Any]:
    conn = sqlite3.connect(f"file:{CLINIC_DB_PATH}?mode=ro", uri=True)
    db_rows = conn.execute(
        "SELECT topic_key, title, metadata FROM visual_assets WHERE topic_key LIKE 'nhi-%' ORDER BY topic_key"
    ).fetchall()
    conn.close()

    p400_raw = json.loads(NHI400_MANIFEST_PATH.read_text(encoding="utf-8")) if NHI400_MANIFEST_PATH.exists() else []
    p200_raw = json.loads(NHI200_MANIFEST_PATH.read_text(encoding="utf-8")) if NHI200_MANIFEST_PATH.exists() else []

    manifest_map: Dict[str, Dict[str, Any]] = {}
    for item in p400_raw:
        manifest_map[item["topic_key"]] = item
    for item in p200_raw:
        if item["topic_key"] not in manifest_map:
            manifest_map[item["topic_key"]] = item

    mappings: List[Dict[str, Any]] = []
    groundable_cnt = 0
    skipped_tcm_cnt = 0
    skipped_no_source_cnt = 0

    for topic_key, title, meta_str in db_rows:
        meta = json.loads(meta_str) if meta_str else {}
        man_item = manifest_map.get(topic_key) or {}

        disease_name = man_item.get("disease_name") or title.replace("衛教圖解", "").strip()
        icd10 = man_item.get("icd10") or meta.get("icd10") or ""
        category = man_item.get("category") or ("中醫" if topic_key.startswith("nhi-c") else "牙科" if topic_key.startswith("nhi-d") else "西醫專科")
        alias = man_item.get("alias") or []
        keywords = man_item.get("keywords") or []

        # 1. 中醫 51 支一律標記 no_source_tcm
        if topic_key.startswith("nhi-c"):
            mappings.append({
                "topic_key": topic_key,
                "title": title,
                "disease_name": disease_name,
                "icd10": icd10,
                "category": category,
                "source_name": None,
                "source_url": None,
                "skip_reason": "no_source_tcm",
            })
            skipped_tcm_cnt += 1
            continue

        # 2. Pilot 10 支
        if topic_key in PILOT_URL_MAP:
            mappings.append({
                "topic_key": topic_key,
                "title": title,
                "disease_name": disease_name,
                "icd10": icd10,
                "category": category,
                "source_name": "nhs",
                "source_url": PILOT_URL_MAP[topic_key],
                "skip_reason": None,
            })
            groundable_cnt += 1
            continue

        # 3. 規則比對 NHS slug
        matched_slug = match_nhs_slug(title, disease_name, alias, keywords)
        if matched_slug:
            url = f"https://www.nhs.uk/conditions/{matched_slug}/"
            mappings.append({
                "topic_key": topic_key,
                "title": title,
                "disease_name": disease_name,
                "icd10": icd10,
                "category": category,
                "source_name": "nhs",
                "source_url": url,
                "skip_reason": None,
            })
            groundable_cnt += 1
        else:
            mappings.append({
                "topic_key": topic_key,
                "title": title,
                "disease_name": disease_name,
                "icd10": icd10,
                "category": category,
                "source_name": None,
                "source_url": None,
                "skip_reason": "no_source",
            })
            skipped_no_source_cnt += 1

    payload = {
        "total": len(mappings),
        "groundable_count": groundable_cnt,
        "skipped_tcm_count": skipped_tcm_cnt,
        "skipped_no_source_count": skipped_no_source_cnt,
        "mappings": mappings,
    }

    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = build_nhi_url_map()
    print(f"Total: {res['total']}")
    print(f"Groundable: {res['groundable_count']}")
    print(f"Skipped TCM: {res['skipped_tcm_count']}")
    print(f"Skipped No Source: {res['skipped_no_source_count']}")
