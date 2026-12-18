#!/usr/bin/env bash
# 把 AGENTS.md 裡「務必記得檢查」的幾條不變量變成可執行驗收。全唯讀。
# 用法：scripts/check_invariants.sh
# 結束碼：0 全過／1 有違反。
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

FAIL=0
hr() { printf '\n──── %s ────\n' "$1"; }
bad() { echo "  ❌ $*"; FAIL=1; }
ok()  { echo "  ✅ $*"; }

hr "FTS5 中文分詞鐵則：所有 fts5 表必須 tokenize='trigram'"
if [ -f clinic.db ]; then
  MISSING=$(sqlite3 clinic.db "SELECT name FROM sqlite_master WHERE sql LIKE '%fts5%' AND sql NOT LIKE '%trigram%';" 2>/dev/null)
  if [ -n "$MISSING" ]; then
    bad "下列 fts5 表沒有 trigram（中文會完全搜不到）：$(echo "$MISSING" | tr '\n' ' ')"
  else
    N=$(sqlite3 clinic.db "SELECT COUNT(*) FROM sqlite_master WHERE sql LIKE '%fts5%';" 2>/dev/null)
    ok "$N 張 fts5 表全部使用 trigram"
  fi
  # 不只信任 schema：跑一次真實中文 MATCH。
  # 關鍵字必須 >= 3 字元：trigram 本身對 2 字查詢永遠回 0，用 2 字詞測會得到假警報。
  PROBE=術後冰敷
  HITS=$(sqlite3 clinic.db "SELECT COUNT(*) FROM page_index_fts WHERE page_index_fts MATCH '$PROBE';" 2>/dev/null)
  if [ -n "$HITS" ] && [ "$HITS" -gt 0 ] 2>/dev/null; then
    ok "真實中文查詢可用（'$PROBE' 命中 $HITS 筆）"
  else
    bad "真實中文 MATCH 查不到東西（schema 正確不代表分詞正常）"
  fi
else
  echo "  ⏭  clinic.db 不存在（先跑 python scripts/clinic_db_dump.py restore）"
fi

hr "單一寫入路徑：page_index_trees / faq_cache 不得被繞過"
OFFENDERS=$(grep -rnE "INSERT OR REPLACE INTO (page_index_trees|faq_cache)" --include=*.py src/ scripts/ 2>/dev/null)
if [ -n "$OFFENDERS" ]; then
  bad "出現 INSERT OR REPLACE（會重置 created_at、失去版本追蹤）："; echo "$OFFENDERS" | sed 's/^/     /'
else
  ok "沒有 INSERT OR REPLACE"
fi
# 已登記的例外（AGENTS.md §2.2）：tree_review.py::promote_tree 要寫 db_writer 不處理的
# review_status/reviewed_at/reviewed_by 與佔位守衛，無法改走 upsert_trees()。
EXCEPTIONS="src/pageindex/tree_review.py"
WRITERS=$(grep -rlE "INSERT INTO (page_index_trees|faq_cache)" --include=*.py src/ scripts/ 2>/dev/null \
          | grep -vE "src/pageindex/(db_writer|faq_writer)\.py|src/db/")
UNREGISTERED=""
for f in $WRITERS; do
  case " $EXCEPTIONS " in *" $f "*) ;; *) UNREGISTERED="$UNREGISTERED $f";; esac
done
if [ -n "$UNREGISTERED" ]; then
  bad "未登記的檔案直接 INSERT（要新增例外請先問）：$UNREGISTERED"
else
  ok "寫入只經由 db_writer.py / faq_writer.py（加上已登記例外）"
fi

# 例外不是放行：逐條複驗它該守住的三件事
for f in $EXCEPTIONS; do
  [ -f "$f" ] || continue
  grep -qE "INSERT OR REPLACE" "$f" \
    && bad "例外 $f 用了 INSERT OR REPLACE" \
    || ok "例外 $f 未用 INSERT OR REPLACE"
  grep -qE "(SET|,)\s*created_at\s*=" "$f" \
    && bad "例外 $f 會重置 created_at" \
    || ok "例外 $f 不碰 created_at"
  grep -qE "content_version = content_version \+" "$f" \
    && ok "例外 $f 的 content_version 是遞增而非重設" \
    || bad "例外 $f 沒有遞增 content_version"
done

hr "黃金集與盲測集防篡改：golden/ 與 blind/ 必須唯讀"
for d in golden blind; do
  if [ -d "$d" ]; then
    WRITABLE=$(find "$d" -type f \( -name "*.xlsx" -o -name "*.csv" \) -perm -u+w 2>/dev/null)
    if [ -n "$WRITABLE" ]; then
      bad "$d/ 有可寫的標註檔（應 chmod 444）："; echo "$WRITABLE" | sed 's/^/     /'
    else
      ok "$d/ 標註檔皆為唯讀"
    fi
  else
    echo "  ⏭  $d/ 不存在"
  fi
done

hr "OCR 草稿工具絕不入庫"
BADIMP=$(grep -nE "^\s*(import|from)\s+(sqlite3|.*db_writer|.*faq_writer|.*faq_review|.*custom_notes)" \
         scripts/ocr_draft.py src/ingestion/ocr_draft.py 2>/dev/null)
if [ -n "$BADIMP" ]; then bad "ocr_draft 匯入了資料庫模組："; echo "$BADIMP" | sed 's/^/     /'; else ok "ocr_draft 沒有資料庫相依"; fi

hr "常駐服務是否吃到最新程式碼（git commit 不會自動載入）"
TS=$(systemctl --user show clinicbrain-api.service -p ActiveEnterTimestamp --value 2>/dev/null)
if [ -n "$TS" ]; then
  echo "  行程啟動於：$TS"
  NEWER=$(git log --oneline --since="$TS" -- src/api src/visual src/pageindex src/clinic src/batch 2>/dev/null)
  if [ -n "$NEWER" ]; then
    bad "啟動後有 commit 動到它會 import 的模組，這些修復對目前行程無效："
    echo "$NEWER" | sed 's/^/     /'
    echo "     → 需重啟（部署動作，由使用者同意後執行）：systemctl --user restart clinicbrain-api.service"
  else
    ok "啟動後沒有相關 commit"
  fi
else
  echo "  ⏭  clinicbrain-api.service 未在執行"
fi

echo
[ "$FAIL" = 0 ] && echo "✅ 不變量全部成立" || echo "❌ 有不變量被違反，見上列 ❌"
exit $FAIL
