import sys
sys.stdout.reconfigure(encoding='utf-8')
from app.utils.i18n import tr

tests = [
    "Salom, dunyo!",
    "Qayerdan qayerga ketasiz?",
    "POPUTI TOPISH",
    "E'lon berish",
    "Yo'lovchi olaman",
    "Bo'sh joylar",
    "Urganch",
    "Hazorasp",
    "Mening buyurtmalarim",
    "Bekor qilish",
    "Yo'nalishni tanlang:",
    "Haydovchi",
    "Mashina",
    "Shoshiling!",
    "Chiqish",
    "Taxi kerak",
    "Aktiv e'lonim",
]

for t in tests:
    print(f"{t:30s} -> {tr(t, 'uz-Cyrl')}")
