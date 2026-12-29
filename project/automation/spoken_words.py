"""Text as a list of spoken words: \"$80\" and \"eighty dollars\" come out the same. Used by voice_qwen.py and choice/nm.py."""
import re

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()


def spell(n):
    """80 -> eighty, 3000 -> three thousand, so digits and spoken numbers count as the same words."""
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else "")
    if n < 1000: return ONES[n // 100] + " hundred" + (" " + spell(n % 100) if n % 100 else "")
    return spell(n // 1000) + " thousand" + (" " + spell(n % 1000) if n % 1000 else "") if n < 1000000 else str(n)


def words(s):
    s = re.sub(r"\$\s?([\d,]*\d)", r"\1 dollars", s.lower().replace("-", " "))
    s = re.sub(r"\d[\d,]*", lambda m: spell(int(m[0].replace(",", ""))), s)
    return re.sub(r"[^a-z0-9' ]", " ", s).split()
