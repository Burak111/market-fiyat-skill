"""Tarım ve Orman Bakanlığı taklit/tağşiş listelerini indirir.

Kaynak: guvenilirgida.tarimorman.gov.tr > Gıda Kamuoyu Duyurusu > Taklit veya Tağşiş Yapılan Gıdalar
Liste 1: aynı değeri taşımayan madde eklenmesi (ListeTurId=304); Liste 2: diğerleri (304 hariç).
Çıktı: <veri klasörü>/data/kalite/taklit_tagsis_YYYY-MM-DD.csv
"""
import sys,re,json,urllib.request,urllib.parse,http.cookiejar,csv,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ortak import KALITE
sys.stdout.reconfigure(encoding="utf-8")
B="https://guvenilirgida.tarimorman.gov.tr"
cj=http.cookiejar.CookieJar(); op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
UA={"User-Agent":"Mozilla/5.0 (kisisel fiyat karsilastirma)"}
COLS=["DuyuruTarihi","FirmaAdi","Marka","UrunAdi","Uygunsuzluk","PartiSeriNo","FirmaIlce","FirmaIl","UrunGrupAdi"]
def fetch_list(n, liste, haric):
    page=op.open(urllib.request.Request(f"{B}/GuvenilirGida/gkd/TaklitVeyaTagsisListe{n}?siteYayinDurumu=True",headers=UA),timeout=40).read().decode("utf-8","ignore")
    tok=re.search(r'name="__RequestVerificationToken" type="hidden" value="([^"]+)"',page).group(1)
    f={"draw":"1","start":"0","length":"5000","search[value]":"","search[regex]":"false",
       "order[0][column]":"0","order[0][dir]":"desc","__RequestVerificationToken":tok,
       "KamuoyuDuyuruAra.HaricTut":haric,"KamuoyuDuyuruAra.ListeTurId":liste,
       "KamuoyuDuyuruAra.IdariYaptirimYasalDayanakIdler":"","KamuoyuDuyuruAra.IdariYaptirimYasalDayanakId":"",
       "SiteYayinDurumu":"True","KamuoyuDuyuruAra.DuyuruTarihi":"","KamuoyuDuyuruAra.UrunGrupId":""}
    for i,c in enumerate(COLS):
        f[f"columns[{i}][data]"]=c; f[f"columns[{i}][name]"]=c; f[f"columns[{i}][searchable]"]="true"; f[f"columns[{i}][orderable]"]="true"
        f[f"columns[{i}][search][value]"]=""; f[f"columns[{i}][search][regex]"]="false"
    req=urllib.request.Request(f"{B}/GuvenilirGida/GKD/DataTablesList",data=urllib.parse.urlencode(f).encode(),
        headers={**UA,"Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","X-Requested-With":"XMLHttpRequest",
                 "Referer":f"{B}/GuvenilirGida/gkd/TaklitVeyaTagsisListe{n}?siteYayinDurumu=True"},method="POST")
    d=json.loads(op.open(req,timeout=60).read().decode("utf-8","ignore"))
    return d.get("recordsTotal"), d.get("data") or []
allrows=[]
for n,liste,haric,tur in [(1,"304","","Aynı değeri taşımayan madde eklenmesi"),(2,"","304","Diğer taklit/tağşiş")]:
    tot,data=fetch_list(n,liste,haric); print(tur,tot,len(data))
    for r in data: allrows.append({"liste":tur,**{c:r.get(c) for c in COLS}})
out=KALITE/f"taklit_tagsis_{dt.date.today().isoformat()}.csv"
out.parent.mkdir(parents=True,exist_ok=True)
for r in allrows:  # /Date(1793120033253)/ -> 2026-10-27
    m=re.search(r"\d+",r["DuyuruTarihi"] or "")
    if m: r["DuyuruTarihi"]=dt.datetime.fromtimestamp(int(m.group())/1000).strftime("%Y-%m-%d")
with open(out,"w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f,fieldnames=["liste"]+COLS); w.writeheader(); w.writerows(allrows)
print(f"Bitti: {len(allrows)} kayıt -> {out}")
