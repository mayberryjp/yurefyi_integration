"""Constants for Yure FYI."""

DOMAIN = "yure_fyi"
API_URL = "http://api.yure.fyi"
CONF_PREFECTURES = "prefectures"
CONF_ANY_PREFECTURE = "any_prefecture"
CONF_LARGE = "large_earthquake"
CONF_THRESHOLD = "large_threshold"
CONF_POLL_INTERVAL = "poll_interval"
DEFAULT_POLL_INTERVAL = 60
MIN_POLL_INTERVAL = 60
MAX_POLL_INTERVAL = 3600
DEFAULT_THRESHOLD = "5"
EVENT_EARTHQUAKE = "yure_fyi_earthquake"
SHINDO = ("0", "1", "2", "3", "4", "5", "6", "7")
PREFECTURES = {
    "hokkaido": "Hokkaido", "aomori": "Aomori", "iwate": "Iwate",
    "miyagi": "Miyagi", "akita": "Akita", "yamagata": "Yamagata",
    "fukushima": "Fukushima", "ibaraki": "Ibaraki", "tochigi": "Tochigi",
    "gunma": "Gunma", "saitama": "Saitama", "chiba": "Chiba",
    "tokyo": "Tokyo", "kanagawa": "Kanagawa", "niigata": "Niigata",
    "toyama": "Toyama", "ishikawa": "Ishikawa", "fukui": "Fukui",
    "yamanashi": "Yamanashi", "nagano": "Nagano", "gifu": "Gifu",
    "shizuoka": "Shizuoka", "aichi": "Aichi", "mie": "Mie",
    "shiga": "Shiga", "kyoto": "Kyoto", "osaka": "Osaka",
    "hyogo": "Hyogo", "nara": "Nara", "wakayama": "Wakayama",
    "tottori": "Tottori", "shimane": "Shimane", "okayama": "Okayama",
    "hiroshima": "Hiroshima", "yamaguchi": "Yamaguchi", "tokushima": "Tokushima",
    "kagawa": "Kagawa", "ehime": "Ehime", "kochi": "Kochi",
    "fukuoka": "Fukuoka", "saga": "Saga", "nagasaki": "Nagasaki",
    "kumamoto": "Kumamoto", "oita": "Oita", "miyazaki": "Miyazaki",
    "kagoshima": "Kagoshima", "okinawa": "Okinawa",
}
