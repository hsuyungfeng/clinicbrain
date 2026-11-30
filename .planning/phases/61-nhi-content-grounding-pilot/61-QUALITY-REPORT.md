# 61-QUALITY-REPORT：nhi 內容接地 Pilot 品質與改善點報告

- **產出時間 (UTC)**：2026-11-30T04:27:30+00:00
- **候選總數**：10 筆（全數維持 `applied: false`，未寫入 `clinic.db`）
- **接地率**：10/10 (100.0%)
- **安全 Gate 通過率**：10/10 (100.0%)

## 各主題對照與可改善點（現有 `edu_json` vs 接地候選）

| `topic_key` | ICD-10 | 接地 | 安全 Gate | 可改善點 | 來源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `nhi-w001-j06-9` | `J06.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；旁白長度 147 字 -> 186 字（原文接地更新） | https://www.nhs.uk/conditions/common-cold/ |
| `nhi-w002-j02-9` | `J02.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；旁白長度 173 字 -> 196 字（原文接地更新） | https://www.nhs.uk/conditions/sore-throat/ |
| `nhi-w003-j0390` | `J03.90` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；擴充急診紅旗警訊 (3 -> 4 項)；旁白長度 141 字 -> 153 字（原文接地更新） | https://www.nhs.uk/conditions/tonsillitis/ |
| `nhi-w004-j01-90` | `J01.90` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；旁白長度 161 字 -> 182 字（原文接地更新） | https://www.nhs.uk/conditions/sinusitis-sinus-infection/ |
| `nhi-w005-j11-1` | `J11.1` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；擴充急診紅旗警訊 (2 -> 3 項)；旁白長度 143 字 -> 175 字（原文接地更新） | https://www.nhs.uk/conditions/flu/ |
| `nhi-w008-j20-9` | `J20.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；擴充急診紅旗警訊 (3 -> 4 項)；旁白長度 145 字 -> 236 字（原文接地更新） | https://www.nhs.uk/conditions/bronchitis/ |
| `nhi-w010-j18-9` | `J18.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；擴充急診紅旗警訊 (3 -> 4 項)；旁白長度 168 字 -> 210 字（原文接地更新） | https://www.nhs.uk/conditions/pneumonia/ |
| `nhi-w011-j30-9` | `J30.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；旁白長度 156 字 -> 156 字（原文接地更新） | https://www.nhs.uk/conditions/allergic-rhinitis/ |
| `nhi-w201-j05-0` | `J05.0` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；旁白長度 159 字 -> 208 字（原文接地更新） | https://www.nhs.uk/conditions/croup/ |
| `nhi-w210-k21-9` | `K21.9` | ✅ | **PASS** | 新增權威醫學原文 provenance (NHS OGL + SHA-256)；擴充急診紅旗警訊 (2 -> 3 項)；旁白長度 153 字 -> 175 字（原文接地更新） | https://www.nhs.uk/conditions/heartburn-and-acid-reflux/ |
