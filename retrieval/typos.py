"""Conservative corrections for common coffee-domain typos before retrieval."""
import re

_COMMON = {
    "coffe": "coffee", "cofee": "coffee", "coffie": "coffee", "kop": "kopi", "koip": "kopi",
    "koppi": "kopi", "copi": "kopi", "arabicaa": "arabika", "arabkia": "arabika", "robusta": "robusta",
    "espressso": "espresso", "expresso": "espresso", "espreso": "espresso", "esprezzo": "espresso",
    "sangrai": "sangrai", "sangray": "sangrai", "gilinggan": "gilingan", "gilingn": "gilingan",
    "penyimpananan": "penyimpanan", "pascapanen": "pascapanen", "pascaapen": "pascapanen",
    "sebanere": "sebenarnya", "sebenernyaa": "sebenarnya", "sebenarya": "sebenarnya", "tentnag": "tentang", "tentagn": "tentang", "arabica": "arabika", "knapa": "kenapa", "kenapaa": "kenapa",
    "fermentasii": "fermentasi", "grinderer": "grinder", "kafeinne": "kafein",
}
_ALIASES = {"arabica": "arabika"}
_DOMAIN = {"arabika","robusta","espresso","espresso","seduh","gilingan","grinder","sangrai","pascapanen","fermentasi","kafein","rasio","ekstraksi","arabika","varietas","kultivar","washed","natural","honey","roasting","brew","kopi","coffee","espresso","grind","barista","manual","v60"}
_WORD = re.compile(r"[\wÀ-ÿ]+",re.UNICODE)


def correct_typos(text: str) -> tuple[str, list[tuple[str,str]]]:
    corrections=[]
    def replace(match):
        word=match.group(0)
        key=word.casefold()
        corrected=_COMMON.get(key) or _ALIASES.get(key)
        is_alias=key in _ALIASES
        if not corrected and len(key)>=5:
            # A one-character edit is safe for this small, explicit domain lexicon.
            candidates=[term for term in _DOMAIN if abs(len(term)-len(key))<=1 and _edit_distance_at_most_one(key,term)]
            if len(candidates)==1:
                corrected=candidates[0]
        if corrected and corrected!=key:
            if not is_alias:
                corrections.append((word,corrected))
            return corrected.capitalize() if word[:1].isupper() else corrected
        return word
    return _WORD.sub(replace,text),corrections


def _edit_distance_at_most_one(a: str,b: str) -> bool:
    if a==b: return False
    if abs(len(a)-len(b))>1: return False
    i=j=errors=0
    while i<len(a) and j<len(b):
        if a[i]==b[j]: i+=1; j+=1; continue
        errors+=1
        if errors>1: return False
        if len(a)==len(b): i+=1; j+=1
        elif len(a)>len(b): i+=1
        else: j+=1
    if i<len(a) or j<len(b): errors+=1
    return errors<=1
