"""Interface translations and right-to-left text rendering.

Attributes:
    LANGUAGES (dict): Supported language codes and display names.
    TRANSLATIONS (dict): Russian and Arabic translations by English key.
"""

from functools import lru_cache

import arabic_reshaper
from bidi.algorithm import get_display

LANGUAGES = {"en": "English", "ru": "Русский", "ar": "العربية"}
TRANSLATIONS = {
    "JARWAN ARENA": ("АРЕНА ДЖАРВАНА", "ساحة جروان"),
    "Think. Plan. Win.": ("Думай. Планируй. Побеждай.", "فكر. خطط. انتصر."),
    "SINGLE PLAYER": ("ИГРА ПРОТИВ КОМПЬЮТЕРА", "اللعب ضد الكمبيوتر"),
    "TWO PLAYERS": ("ИГРА ВДВОЁМ", "اللعب مع صديق"),
    "SETTINGS": ("НАСТРОЙКИ", "الإعدادات"),
    "STATISTICS": ("СТАТИСТИКА", "الإحصائيات"),
    "EXIT": ("ВЫХОД", "خروج"),
    "BACK": ("НАЗАД", "رجوع"),
    "SELECT DIFFICULTY": ("ВЫБЕРИТЕ СЛОЖНОСТЬ", "اختر مستوى الصعوبة"),
    "Easy": ("Лёгкий", "سهل"),
    "Medium": ("Средний", "متوسط"),
    "Hard": ("Сложный", "صعب"),
    "Language": ("Язык", "اللغة"),
    "Minutes per player": ("Минут на игрока", "دقائق لكل لاعب"),
    "Player color": ("Цвет фигур игрока", "لون قطع اللاعب"),
    "Board theme": ("Цвет доски", "تصميم الرقعة"),
    "Sound": ("Звук", "الصوت"),
    "Fullscreen": ("Полный экран", "ملء الشاشة"),
    "On": ("Вкл.", "تشغيل"),
    "Off": ("Выкл.", "إيقاف"),
    "White": ("Белые", "الأبيض"),
    "Black": ("Чёрные", "الأسود"),
    "Random": ("Случайно", "عشوائي"),
    "Cyber Blue": ("Синий", "أزرق"),
    "Classic Green": ("Зелёный", "أخضر"),
    "Royal Gold": ("Золотой", "ذهبي"),
    "Computer": ("Компьютер", "الكمبيوتر"),
    "Your turn": ("Ваш ход", "دورك"),
    "White to move": ("Ход белых", "دور الأبيض"),
    "Black to move": ("Ход чёрных", "دور الأسود"),
    "Computer thinking...": ("Компьютер думает...", "الكمبيوتر يفكر..."),
    "CHECK": ("ШАХ", "كش"),
    "CHECKMATE": ("МАТ", "كش مات"),
    "Time out": ("Время вышло", "انتهى الوقت"),
    "Draw!": ("Ничья!", "تعادل!"),
    "You win!": ("Вы победили!", "لقد فزت!"),
    "Computer wins!": ("Компьютер победил!", "فاز الكمبيوتر!"),
    "White wins!": ("Белые победили!", "فاز الأبيض!"),
    "Black wins!": ("Чёрные победили!", "فاز الأسود!"),
    "Moves: {}": ("Ходы: {}", "عدد الحركات: {}"),
    "MOVE HISTORY": ("ИСТОРИЯ ХОДОВ", "سجل الحركات"),
    "Captured by white": ("Взято белыми", "أخذ الأبيض"),
    "Captured by black": ("Взято чёрными", "أخذ الأسود"),
    "Choose promotion": ("Выберите фигуру", "اختر قطعة الترقية"),
    "UNDO": ("ОТМЕНИТЬ ХОД", "تراجع"),
    "RESTART": ("НАЧАТЬ ЗАНОВО", "إعادة المباراة"),
    "MAIN MENU": ("ГЛАВНОЕ МЕНЮ", "القائمة الرئيسية"),
    "CLAIM DRAW": ("ЗАЯВИТЬ НИЧЬЮ", "طلب التعادل"),
    "Wins": ("Победы", "الفوز"),
    "Losses": ("Поражения", "الخسارة"),
    "Draws": ("Ничьи", "التعادل"),
    "White wins": ("Победы белых", "فوز الأبيض"),
    "Black wins": ("Победы чёрных", "فوز الأسود"),
    "Local draws": ("Ничьи вдвоём", "تعادل اللاعبين"),
    "Win rate: {}%": ("Процент побед: {}%", "نسبة الفوز: {}%"),
    "Data could not be saved": (
        "Не удалось сохранить данные",
        "تعذر حفظ البيانات",
    ),
    "Data could not be loaded": (
        "Не удалось загрузить данные",
        "تعذر تحميل البيانات",
    ),
    "Computer search failed": (
        "Ошибка поиска хода компьютера",
        "تعذر البحث عن حركة الكمبيوتر",
    ),
    "Press any key or click": (
        "Нажмите клавишу или мышь",
        "اضغط أي زر أو انقر بالماوس",
    ),
    "Version 3.0": ("Версия 3.0", "الإصدار 3.0"),
}


def translate(key, language):
    """Return the interface text for the selected language.

    Args:
        key (str): English translation key or literal text.
        language (str): Language code: en, ru or ar.
    Returns:
        str: Translated text, or the original text if no translation exists.
    """
    if language not in ("ru", "ar") or key not in TRANSLATIONS:
        return key
    return TRANSLATIONS[key][0 if language == "ru" else 1]


@lru_cache(maxsize=512)
def shaped(value):
    """Prepare Arabic text for correct visual order and joined letters.

    Args:
        value (str): Text in logical character order.
    Returns:
        str: Renderable text; non-Arabic text stays unchanged.
    """
    if any("\u0600" <= char <= "\u06ff" for char in value):
        return get_display(arabic_reshaper.reshape(value), base_dir="R")
    return value
