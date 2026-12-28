"""设备测点建议。编号只编译一次，各文字字段独立匹配。"""

import re

# 连续拉丁字母、连续数字各为一词，汉字逐字处理，保留位置判断边界。
_WORD = re.compile(r"[a-zčćžšđ]+|[0-9]+|[^\W_]")
_FAULT = re.compile(r"故障|跳闸|kvar|fault|trip|alarm", re.I)
_RUN = re.compile(r"运行|(?<![a-z])run|\brad\b|radi\b|u radu", re.I)
_SIGNALS = {"run", "fault", "trip", "alarm", "rad", "radi", "kvar"}


def guess_role(kind: str, texts: list[str]) -> str:
    if kind != "bool":
        return "other"
    text = " ".join(texts).replace("_", " ")
    return "fault" if _FAULT.search(text) else "run" if _RUN.search(text) else "other"


def _tokens(text):
    for match in _WORD.finditer(text):
        word = match[0]
        if word.isdecimal():
            word = word.lstrip("0") or "0"
        yield word, match.start(), match.end()


def _identifier(c):
    return (c.isascii() and c.isalnum()) or c in "čćžšđ"


def _boundary(text, start, end):
    if start and _identifier(text[start - 1]):
        return False
    if end == len(text):
        return True
    if _identifier(text[end]):
        # 数字紧跟完整信号词才放行。P1RUN 可以，P1ARUN 有歧义。
        tail = _WORD.match(text, end)
        return text[end - 1].isdecimal() and tail[0] in _SIGNALS
    if text[end - 1].isdecimal() and text[end] in "-._":
        tail = _WORD.match(text, end + 1)
        # 编号分词不区分分隔符，P-1-2、P-1_2、P-1.2 都可能是分级编号，避免给 P-1 误报。
        if tail and tail[0].isdecimal():
            return False
        if tail and len(tail[0]) == 1 and tail[0].isascii() and tail[0].isalpha():
            # 单字母默认属于设备（P-1-A），仅 .I 和 _I 约定为电流，-I 仍算设备。
            return text[end] in "._" and tail[0] == "i"
    return True


class CodePattern:
    def __init__(self, words):
        self.words = words
        # KMP 前缀表：重复编号也只需线性扫描，不从每个候选起点重试。
        self.prefix = [0] * len(words)
        for i in range(1, len(words)):
            self.prefix[i] = self._advance(self.prefix[i - 1], words[i])

    def _advance(self, n, word):
        while n and self.words[n] != word:
            n = self.prefix[n - 1]
        return n + (self.words[n] == word)

    def search(self, text: str) -> bool:
        text = text.lower()
        tokens = list(_tokens(text))
        n = 0
        for i, (word, _, end) in enumerate(tokens):
            n = self._advance(n, word)
            if n == len(self.words):
                if _boundary(text, tokens[i + 1 - n][1], end):
                    return True
                n = self.prefix[n - 1]
        return False


def code_pattern(code: str) -> CodePattern | None:
    words = [word for word, _, _ in _tokens(code.lower())]
    return CodePattern(words) if sum(map(len, words)) >= 2 else None
