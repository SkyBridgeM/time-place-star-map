"""Labels for generated text only. Never translate personal fields."""

LANGUAGES = ("classic", "zh", "en", "both")
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
DIRECTIONS = dict(
    zip(
        ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
        ["北", "东北", "东", "东南", "南", "西南", "西", "西北"],
    )
)
NAMES = {
    "Sun": "太阳",
    "Moon": "月球",
    "Mercury": "水星",
    "Venus": "金星",
    "Mars": "火星",
    "Jupiter": "木星",
    "Saturn": "土星",
    "Sirius": "天狼星",
    "Canopus": "老人星",
    "Arcturus": "大角星",
    "Vega": "织女一",
    "Capella": "五车二",
    "Rigel": "参宿七",
    "Procyon": "南河三",
    "Betelgeuse": "参宿四",
    "Achernar": "水委一",
    "Hadar": "马腹一",
    "Altair": "河鼓二",
    "Acrux": "十字架二",
    "Aldebaran": "毕宿五",
    "Antares": "心宿二",
    "Spica": "角宿一",
    "Pollux": "北河三",
    "Fomalhaut": "北落师门",
    "Deneb": "天津四",
    "Regulus": "轩辕十四",
    "Adhara": "弧矢七",
    "Castor": "北河二",
    "Bellatrix": "参宿五",
    "Elnath": "五车五",
    "Alnilam": "参宿二",
    "Alioth": "玉衡",
    "Dubhe": "天枢",
    "Alkaid": "摇光",
    "Hamal": "娄宿三",
    "Diphda": "土司空",
    "Alpheratz": "壁宿二",
    "Ursa Major": "大熊座",
    "Cygnus": "天鹅座",
    "Orion": "猎户座",
    "Pegasus": "飞马座",
    "Leo": "狮子座",
    "Lyra": "天琴座",
    "Taurus": "金牛座",
    "Scorpius": "天蝎座",
    "Carina": "船底座",
    "Pavo": "孔雀座",
    "Phoenix": "凤凰座",
    "Dorado": "剑鱼座",
    "Aquila": "天鹰座",
}


def choose(lang, zh, en, classic=None):
    if lang == "classic":
        return en if classic is None else classic
    if lang == "both":
        return zh + " · " + en
    return zh if lang == "zh" else en


def date_label(dt, lang, classic, full=False):
    month = MONTHS[dt.month - 1]
    english = f"{dt.day:02} {month if full else month[:3].upper()} {dt.year}"
    return choose(lang, f"{dt.year}年{dt.month}月{dt.day}日", english, classic)


def direction(lang, key):
    return choose(lang, DIRECTIONS[key], key).replace(" · ", " ")
