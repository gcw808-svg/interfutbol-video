import re
ONES=["nol","bir","ikki","uch","to'rt","besh","olti","yetti","sakkiz","to'qqiz"]
TENS=["","o'n","yigirma","o'ttiz","qirq","ellik","oltmish","yetmish","sakson","to'qson"]
def card(n):
    n=int(n)
    if n<10: return ONES[n]
    if n<100: return (TENS[n//10]+(" "+ONES[n%10] if n%10 else ""))
    if n<1000: return ((ONES[n//100]+" " if n//100>1 else "")+"yuz"+(" "+card(n%100) if n%100 else ""))
    if n<1_000_000: return (card(n//1000)+" ming"+(" "+card(n%1000) if n%1000 else ""))
    return card(n//1_000_000)+" million"+(" "+card(n%1_000_000) if n%1_000_000 else "")
def ordw(n):
    w=card(n); return w+("nchi" if w[-1] in "aeiou" else "inchi")
def score(a,b):
    w=card(a); return w+("yuv" if w[-1] in "aeiou" else "uv")+" "+card(b)
def norm(t):
    t=t.replace("‘","'").replace("’","'").replace("ʻ","'").replace("ʼ","'").replace("“","").replace("”","").replace("«","").replace("»","").replace("—",",")
    # MAVSUM (Bahtiyor aka, 2026-11-20): "2026/27 yilgi mavsum" → "ikki ming yigirma olti, yigirma yettinchi yilgi mavsum" (ikkinchi yil tartib son bilan)
    t=re.sub(r"\b(\d{4})\s*[/–-]\s*(\d{2}|\d{4})(?:-| )?\s*(yilgi|yil|mavsum)", lambda m: card(m[1])+", "+ordw(m[2][-2:])+" "+m[3], t)
    # "N ta" (Bahtiyor aka, 2026-11-20): bir bilan tugaydigan son + "ta" → "bitta": 1 ta → bitta, 11 ta → o'n bitta, 21 ta → yigirma bitta
    t=re.sub(r"\b(\d+)[ -]?ta\b", lambda m: (re.sub(r"\s*bir$", " bitta", card(m[1])).strip() if int(m[1]) % 10 == 1 else card(m[1]) + " ta"), t)
    t=re.sub(r"\b(XIX|XX|XXI)(-| )asr", lambda m: {"XIX":"o'n to'qqizinchi","XX":"yigirmanchi","XXI":"yigirma birinchi"}[m[1]]+" asr", t)
    t=re.sub(r"\b1/(2|4|8|16) final", lambda m: {"2":"yarim","4":"chorak","8":"sakkizdan bir","16":"o'n oltidan bir"}[m[1]]+" final", t)
    t=re.sub(r"\b(\d{1,2}):(\d{1,2})\b", lambda m: score(m[1],m[2]), t)
    t=re.sub(r"\b(\d+)-(yil|yoshli|daqiqa|o'rin|tur|hafta|marta|yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr)", lambda m: ordw(m[1])+" "+m[2] if m[2]!="yoshli" else card(m[1])+" yoshli", t)
    # SON + KELISHIK QO'SHIMCHASI (2026-12-29, "UFC 324 ning" → "uch yuz yigirma to'rt ning" deb ajratib, "324-ning" esa tartib son bo'lib o'qilardi):
    # "324-ning", "324 ning", "324ning" → "uch yuz yigirma to'rtning" (sanoq son, qo'shimcha so'zga qo'shilib)
    t=re.sub(r"\b(\d+)(?:-| )?(ning|ni|ga|da|dan|dagi|gacha)\b", lambda m: card(m[1])+m[2], t)
    t=re.sub(r"\b(\d+)-(?=[A-Za-z'])", lambda m: ordw(m[1])+" ", t)
    t=re.sub(r"\b(\d+)[,.](\d)\b(?![,.]\d)(%?)", lambda m: card(m[1])+" butun o'ndan "+card(m[2])+(" foiz" if m[3] else ""), t)
    t=re.sub(r"\b(\d+)%", lambda m: card(m[1])+" foiz", t)
    t=re.sub(r"\b(\d+)(?=[a-z])", lambda m: card(m[1]), t)
    t=re.sub(r"\b\d+\b", lambda m: card(m[0]), t)
    return re.sub(r"\s+"," ",t).strip()
if __name__=="__main__":
    for s in ["2:1","3:0","2013-yilda","18-yoshli","2025-yil 29-mart kuni","70%","716 sprint"]: print(s,"->",norm(s))
