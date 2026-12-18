"""Distinguish the IDX ticker CUAN from the Indonesian word for profit."""
import re

NAME = re.compile(r'\bpetrindo\b', re.I)
TOKEN = re.compile(r'\bcuan\b', re.I)
MARKER = re.compile(r'(?:\b(?:idx|bei)\s*:\s*|\$|\(\s*)$', re.I)
PROFIT = re.compile(r'\b(?:raih|meraih|panen|cari|mencari|potensi|peluang|bisa|dapat|dapatkan|mendulang|mengejar|kejar|jadi|bikin|berburu|cetak|incar|sumber)\s+$', re.I)
ISSUER = re.compile(r'\b(?:saham|emiten|ticker|kode|ipo|laba(?: bersih)?|dividen|harga|kinerja|profil|direksi|dirut|komut|anak usaha|milik|pendapatan|investasi di|di|oleh|cecar|depak|mengupas)\s+$', re.I)
ACTION = re.compile(r'^\s+(?:naik|turun|anjlok|jatuh|melemah|menguat|merosot|melonjak|melesat|terjun|terkoreksi|meroket|stagnan|disuspensi|catat|bukukan|gelar|akuisisi|negosiasi|buyback|bagi|bagikan|bidik|perbesar|berniat|habiskan|umumkan|terbitkan|laporkan|ekspansi|perluas|menguasai|bersiap|siap|resmi|bakal|rups|rights issue|merah|hijau)\b', re.I)
MARKET = re.compile(r'\b(?:prajogo|pengendali|lq45|ojk|buyback|rups|msci|saham|akuisisi|negosiasi|perdagangan|suspensi)\b', re.I)


TICKER_LIST = re.compile(r'\b[A-Z]{4}(?:,\s*|\s+dan\s+|,\s+dan\s+|-)$')
PROFIT_DETAIL = re.compile(r'^\s+(?:dari|dengan|hingga|lewat|dalam|tanpa|maksimal|besar)\b',re.I)


def sentiment_text(title):
    """Replace issuer tokens only in model input, never in displayed titles."""
    def replace(m):
        left,right=title[:m.start()],title[m.end():]
        if title.strip()=='CUAN' or right.upper().startswith('.JK'):
            return 'Petrindo'
        if MARKER.search(left) and (not left.rstrip().endswith('(') or m.group()=='CUAN' or NAME.search(left)):
            return 'Petrindo'
        if m.group()!='CUAN' or PROFIT.search(left):
            return m.group()
        if ISSUER.search(left) or TICKER_LIST.search(left) or ACTION.search(right):
            return 'Petrindo'
        if not PROFIT_DETAIL.search(right) and (NAME.search(title) or MARKET.search(title)):
            return 'Petrindo'
        return m.group()
    return TOKEN.sub(replace,title)


def is_petrindo(title):
    return bool(NAME.search(title) or sentiment_text(title)!=title)
