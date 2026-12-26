"""UI copy for the target manager. Game names and imported strings stay untouched."""

MESSAGES = {
    "目标管理": ("Targets", "목표 관리"),
    "任务": ("Quest", "퀘스트"),
    "首领": ("Boss", "우두머리"),
    "普通目标": ("Regular", "일반 목표"),
    "小站": ("Waypoint", "순간이동진"),
    "全部分类": ("All types", "모든 유형"),
    "全部目标": ("All targets", "모든 목표"),
    "预览示例": ("Sample targets", "미리보기 예시"),
    "已隐藏": ("Hidden", "숨김"),
    "已修改": ("Edited", "수정됨"),
    "翻译匹配": ("Matched", "번역 일치"),
    "需手动核对": ("Needs review", "확인 필요"),
    "全屏": ("Full screen", "전체 화면"),
    "小地图": ("Minimap", "미니맵"),
    "头顶": ("Above head", "머리 위"),
    "脚下": ("At feet", "발밑"),
    "边缘": ("Screen edge", "화면 가장자리"),
    "导航语言": ("Label language", "목표 언어"),
    "简中短名": ("Chinese (short)", "중국어 간체 (약칭)"),
    "国服松岗": ("Chinese (SG)", "중국어 간체 (SG)"),
    "韩文 · Malgun Gothic 已锁定": ("Korean uses Malgun Gothic", "한국어는 맑은 고딕으로 고정됩니다"),
    "导入自定义翻译": ("Import translations", "번역 가져오기"),
    "导入游戏翻译 JSON": ("Import game translations", "게임 번역 JSON 가져오기"),
    "游戏翻译 JSON": ("Game translation JSON", "게임 번역 JSON"),
    "文件语言": ("Source", "원본 언어"),
    "移除参考": ("Remove", "참조 해제"),
    "采用译名": ("Use names", "번역 적용"),
    "覆盖已改名项": ("Replace edits", "수정한 이름 덮어쓰기"),
    "搜索": ("Search", "검색"),
    "隐藏": ("Hide", "숨기기"),
    "编号": ("ID", "번호"),
    "默认名称": ("Default name", "기본 이름"),
    "分类": ("Type", "유형"),
    "游戏 Key": ("Game key", "게임 키"),
    "文件译名": ("Translation", "번역 이름"),
    "显示名称": ("Display name", "표시 이름"),
    "显示名称 · 最多 {limit} 字符": ("Name · {limit} characters max", "표시 이름 · 최대 {limit}자"),
    "单独颜色": ("Color", "색상"),
    "恢复此项": ("Reset target", "목표 초기화"),
    "默认名": ("Reset name", "기본 이름"),
    "默认色": ("Reset color", "기본 색상"),
    "隐藏该目标的文字和标记": ("Hide label and marker", "이 목표의 이름과 표식 숨기기"),
    "采用此项": ("Use this name", "이 번역 적용"),
    "当前筛选条件没有匹配项": ("No targets match these filters.", "필터와 일치하는 목표가 없습니다."),
    "应用并预览": ("Apply & preview", "적용 후 미리보기"),
    "取消": ("Cancel", "취소"),
    "{shown} / {total}  ·  已隐藏 {hidden}": (
        "{shown} / {total}  ·  Hidden {hidden}", "{shown} / {total}  ·  숨김 {hidden}"),
    "单独颜色需要六位十六进制数，例如 #FF7468": (
        "Enter a six-digit hex color, such as #FF7468.", "색상은 #FF7468처럼 6자리 16진수로 입력하세요."),
    "字库 {count} / {limit}": ("Glyphs {count} / {limit}", "글자 종류 {count} / {limit}"),
    "采用 {count} 项译名": ("Use {count} names", "번역 {count}개 적용"),
    "系统缺少 Malgun Gothic，暂时无法采用韩文": (
        "Install Malgun Gothic to use Korean names.", "한국어 이름을 사용하려면 맑은 고딕을 설치하세요."),
    "采用后切换为 {lang}，各语言的修改独立保留。": (
        "Applying names switches to {lang}. Edits are saved separately for each language.",
        "번역을 적용하면 {lang}(으)로 전환됩니다. 수정 사항은 언어별로 저장됩니다."),
    "批量采用仅限当前列表，跳过共用键和冲突。": (
        "Bulk changes affect listed targets only. Shared keys and conflicts are skipped.",
        "목록에 있는 목표에만 일괄 적용합니다. 공유 키와 충돌 항목은 건너뜁니다."),
    "点击首列勾选隐藏，点击表头批量切换。双击目标编辑名称。": (
        "Check a row to hide it. Click Hide in the header to toggle all listed targets. Double-click a name to edit.",
        "첫 열을 선택하면 목표가 숨겨집니다. 열 제목을 클릭하면 목록 전체가 전환됩니다. 이름을 두 번 클릭해 수정하세요."),
    "手动设置": ("Manual", "직접 설정"),
    "{files} 个文件 · 匹配 {matches} 项 · 需核对 {review} 项": (
        "Files {files} · Matches {matches} · Review {review}",
        "파일 {files}개 · 일치 {matches}개 · 확인 필요 {review}개"),
    "仅用于展示首领样式。": ("Preview only. Shows the boss style.", "우두머리 스타일을 보여 주는 예시입니다."),
    "预览中已抵达，可单独指定颜色。": (
        "Shown as reached in the preview. You can override its color.",
        "미리보기에서 도착한 목표입니다. 색상을 따로 지정할 수 있습니다."),
    "名称留空后使用默认名称。": (
        "Leave the name blank to use the default.", "이름을 비워 두면 기본 이름을 사용합니다."),
    "已采用 {count} 项译名": ("Applied {count} translations.", "번역 {count}개를 적용했습니다."),
    "另有 {count} 项超出字库容量，保留原名。": (
        "Kept {count} original names to stay within the glyph limit.",
        "글자 수 제한으로 인해 {count}개 항목은 기존 이름을 유지합니다."),
    "译名冲突": ("Conflict", "번역 충돌"),
    "缺少译文": ("Missing", "번역 없음"),
    "超过长度限制": ("Too long", "길이 초과"),
    "需改写": ("Edit required", "수정 필요"),
    "共用键": ("Shared key", "공유 키"),
    "编号 {id} 的名称无效，请填写 1–{limit} 个独立字符": (
        "Invalid name for target {id}. Enter 1–{limit} characters without combining marks.",
        "목표 {id}의 이름이 잘못되었습니다. 결합 부호 없이 1~{limit}자로 입력하세요."),
    "已超出字库容量，请减少不同字符": (
        "Glyph limit exceeded. Use fewer distinct characters.", "표시할 수 있는 글자 종류가 너무 많습니다. 글자 종류를 줄이세요."),
    "翻译文件超过 16 MiB": ("Translation file exceeds 16 MiB.", "번역 파일이 16 MiB를 초과합니다."),
    "没有匹配的游戏 Key，请检查所选翻译表": (
        "No game keys matched. Check the selected files.", "일치하는 게임 키가 없습니다. 선택한 번역 파일을 확인하세요."),
    "缺少 Windows Malgun Gothic，无法切换到韩文": (
        "Install Malgun Gothic in Windows to switch to Korean.", "한국어로 전환하려면 Windows에 맑은 고딕을 설치하세요."),
    "请先核对翻译内容": ("Review the translation first.", "먼저 번역을 확인하세요."),
    "游戏翻译映射表为空或格式错误": (
        "The game key mapping is empty or invalid.", "게임 번역 키 매핑이 비어 있거나 형식이 잘못되었습니다."),
    "请提供 UTF-8 游戏翻译 JSON": ("Use a UTF-8 game translation JSON file.", "UTF-8 게임 번역 JSON 파일을 사용하세요."),
    "游戏翻译文件超过 16 MiB": ("Game translation file exceeds 16 MiB.", "게임 번역 파일이 16 MiB를 초과합니다."),
    "游戏翻译 JSON 嵌套过深": (
        "Too many nesting levels in the translation JSON.", "번역 JSON의 중첩 단계가 너무 많습니다."),
    "翻译对象需要以游戏 Key 为键，内外 Key 必须一致": (
        "Index translations by game key. The inner and outer keys must match.",
        "게임 키를 번역의 키로 사용하세요. 내부 키와 외부 키가 일치해야 합니다."),
    "游戏翻译应为包含 Key 和语言字段的非空 JSON 数组": (
        "Provide a nonempty JSON array with a Key and language fields.",
        "Key와 언어 필드가 포함된 비어 있지 않은 JSON 배열이 필요합니다."),
    "游戏翻译条目超过 65536 条": (
        "The translation file exceeds 65,536 entries.", "번역 항목이 65,536개를 초과합니다."),
}

ERRORS = (
    (r"导航 ID (?P<id>.+) 的游戏翻译映射无效",
     "Invalid game key mapping for target {id}.", "목표 {id}의 게임 키 매핑이 잘못되었습니다."),
    (r"游戏翻译 JSON 无效，第 (?P<line>\d+) 行，第 (?P<col>\d+) 列",
     "Invalid translation JSON at line {line}, column {col}.", "번역 JSON의 {line}행 {col}열이 잘못되었습니다."),
    (r"重复字段 (?P<key>.*)", "Duplicate field “{key}”.", "필드 “{key}”이(가) 중복되었습니다."),
    (r"第 (?P<n>\d+) 条缺少有效的游戏 Key",
     "Entry {n} needs a valid game key.", "{n}번째 항목에 유효한 게임 키가 없습니다."),
    (r"第 (?P<n>\d+) 条游戏字符串 id 无效",
     "Invalid game string ID in entry {n}.", "{n}번째 항목의 게임 문자열 ID가 잘못되었습니다."),
    (r"第 (?P<n>\d+) 条缺少 zhCN、enUS 等语言字段",
     "Entry {n} needs a language field such as zhCN or enUS.", "{n}번째 항목에 koKR 또는 enUS 등의 언어 필드가 필요합니다."),
    (r"第 (?P<n>\d+) 条的 (?P<locale>\w+) 必须是 4096 字以内的文本",
     "Entry {n} needs text of at most 4,096 characters for {locale}.",
     "{n}번째 항목의 {locale} 필드에는 4,096자 이내의 텍스트가 필요합니다."),
    (r"第 (?P<n>\d+) 条的 (?P<locale>\w+) 包含无效字符",
     "Invalid characters in {locale} in entry {n}.", "{n}번째 항목의 {locale} 필드에 잘못된 문자가 있습니다."),
)
