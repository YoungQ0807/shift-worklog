"""发给外部 AI（AI 工作量分析）之前的姓名假名化：本地把人名换成代号（PERSON_01…），
模型只看到代号和数字；报告回来后在本地把代号换回真名。代号和真名的对照只在内存里，不发出去、不存库。

不是加密：加密了模型就读不懂了。假名化之后模型照样能分析「谁的任务多、谁闲着」，只是不知道是谁。
塞语 / 英语报告里中文名写成「张伟 (Zhang Wei)」：拼音在本地用 pypinyin 生成（以前是模型写的）。
"""

import re

from pypinyin import lazy_pinyin

CODE_PREFIX = "PERSON_"
CODE_RE = re.compile(CODE_PREFIX + r"(\d{2,4})")
_CJK = re.compile(r"[㐀-鿿]")
# 复姓：拼音里姓和名分开写（欧阳娜娜 → Ouyang Nana）
_COMPOUND_SURNAMES = ("欧阳", "司马", "诸葛", "上官", "东方", "皇甫", "尉迟", "公孙", "慕容", "令狐",
                      "夏侯", "长孙", "宇文", "司徒", "申屠", "端木", "独孤", "南宫", "西门", "呼延")


def pinyin_name(name: str) -> str:
    """中文名 → 拼音（姓在前，各自首字母大写，不带声调）：张伟 → Zhang Wei。不是中文名原样返回。"""
    name = name.strip()
    if not _CJK.search(name):
        return name
    k = 2 if name.startswith(_COMPOUND_SURNAMES) and len(name) > 2 else 1
    surname, given = name[:k], name[k:]
    parts = ["".join(lazy_pinyin(surname)).capitalize()]
    if given:
        parts.append("".join(lazy_pinyin(given)).capitalize())
    return " ".join(parts)


def display_name(name: str, lang: str) -> str:
    """报告里怎么写这个人：中文报告写原名；塞语 / 英语报告里中文名后面加拼音。"""
    if lang != "zh" and _CJK.search(name):
        return f"{name} ({pinyin_name(name)})"
    return name


class Pseudonyms:
    """一次报告用一个：名字 → 代号，按第一次出现的顺序编号。"""

    def __init__(self, roster: list[str] | None = None):
        self.code_of: dict[str, str] = {}
        # 名册里的人名（用来在任务内容这类自由文字里找人名）：长的先换，免得「张伟」先把「张伟明」换掉一半
        self._roster = sorted({n.strip() for n in (roster or []) if len(n.strip()) >= 2}, key=len, reverse=True)
        self._text_re = None

    def code(self, name: str) -> str:
        name = name.strip()
        if name not in self.code_of:
            self.code_of[name] = f"{CODE_PREFIX}{len(self.code_of) + 1:02d}"
        return self.code_of[name]

    def text(self, s: str) -> str:
        """自由文字（任务内容）里出现的名册人名换成代号。中文名按字串找；拉丁字母的名字按整词找（区分大小写）。"""
        if not s or not self._roster:
            return s
        if self._text_re is None:
            pats = [re.escape(n) if _CJK.search(n) else r"(?<!\w)" + re.escape(n) + r"(?!\w)" for n in self._roster]
            self._text_re = re.compile("|".join(pats))
        return self._text_re.sub(lambda m: self.code(m.group(0)), s)

    def restore(self, s: str, lang: str) -> str:
        """模型写的报告：代号换回真名（塞语 / 英语里中文名带拼音）。模型编出来的、对照表里没有的代号原样留着。"""
        names = {c: n for n, c in self.code_of.items()}
        return CODE_RE.sub(lambda m: display_name(names[m.group(0)], lang) if m.group(0) in names else m.group(0), s)
