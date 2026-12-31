# -*- coding: utf-8 -*-
r"""Genere les packs de langues optionnels telechargeables dans lang-packs/.

Les packs ne sont PAS embarques dans l'application ni dans le Setup :
ils sont heberges dans lang-packs/ (GitHub / GitHub Pages) et telecharges
a la demande depuis l'application avec verification SHA-256.

Usage :
  python gen_lang_packs.py
"""
import base64
import hashlib
import json
import math
import os

OUT_DIR = 'lang-packs'
BASE_PAGES = 'https://28-create.github.io/convertisseur-clavier/lang-packs'
BASE_RAW = 'https://raw.githubusercontent.com/28-create/convertisseur-clavier/master/lang-packs'

# Equivalence physique QWERTY -> AZERTY (lettres et ponctuation principale).
QW_TO_AZ_PHYS = {
    'q': 'a', 'Q': 'A', 'w': 'z', 'W': 'Z',
    'a': 'q', 'A': 'Q', 'z': 'w', 'Z': 'W',
    'm': ',', 'M': '?', ';': 'm', ':': 'M',
    "'": '\u00f9', '"': '%', ',': ';', '<': '.',
    '.': ':', '>': '/', '/': '!', '?': '\u00a7',
    '[': '^', '{': '\u00a8', ']': '$', '}': '\u00a3',
    '\\': '*', '|': '\u03bc', '`': '\u00b2', '~': '\u00b2',
    '1': '&', '2': '\u00e9', '3': '"', '4': "'", '5': '(',
    '6': '-', '7': '\u00e8', '8': '_', '9': '\u00e7', '0': '\u00e0',
    '!': '1', '@': '2', '#': '3', '$': '4', '%': '5',
    '^': '6', '&': '7', '*': '8', '(': '9', ')': '0',
    '-': ')', '_': '\u00b0', '=': '=', '+': '+',
}


def _invert_map(m):
    inv = {}
    for k, v in m.items():
        if len(v) == 1 and v not in inv:
            inv[v] = k
    return inv


def _from_qw_to_az(qw_to_lang):
    """Derive la table AZERTY -> langue depuis QWERTY -> langue via touches physiques."""
    az = {}
    for qw_ch, target in qw_to_lang.items():
        az_ch = QW_TO_AZ_PHYS.get(qw_ch, qw_ch)
        if az_ch not in az:
            az[az_ch] = target
    return az


def _build_bigram_model(alpha, corpus_text, scale=8, offset=16):
    """Construit un modele de bigrammes quantifie (ordre 2) compatible avec l'appli."""
    v = len(alpha)
    idx = {ch: i for i, ch in enumerate(alpha)}
    text = corpus_text.lower()
    norm = []
    prev_sp = True
    for ch in text:
        if ch in idx and ch != ' ':
            norm.append(ch)
            prev_sp = False
        elif not prev_sp:
            norm.append(' ')
            prev_sp = True
    s = ''.join(norm).strip()
    counts = [[0.0] * v for _ in range(v)]
    totals = [0.0] * v
    for i in range(1, len(s)):
        a = idx.get(s[i - 1])
        b = idx.get(s[i])
        if a is not None and b is not None:
            counts[a][b] += 1.0
            totals[a] += 1.0
    # Lissage add-alpha (Lidstone) pour generaliser sans sur-penaliser les bigrammes rares.
    smooth = 0.25
    out = bytearray(v * v)
    for a in range(v):
        denom = totals[a] + smooth * v
        row_off = a * v
        for b in range(v):
            prob = (counts[a][b] + smooth) / denom
            lp = math.log(prob)
            q = int(round((lp + offset) * scale))
            if q < 0:
                q = 0
            elif q > 255:
                q = 255
            out[row_off + b] = q
    return {
        'alpha': alpha,
        'scale': scale,
        'offset': offset,
        'order': 2,
        'b64': base64.b64encode(bytes(out)).decode('ascii'),
    }


def _pairs_with_upper(pairs):
    out = {}
    for k, v in pairs:
        out[k] = v
        ku = k.upper()
        vu = v.upper()
        if ku != k and ku not in out:
            out[ku] = vu
    return out


# --- Tables de clavier authentiques (QWERTY physique -> langue cible) ---

RU_QW = _pairs_with_upper([
    ('q', '\u0439'), ('w', '\u0446'), ('e', '\u0443'), ('r', '\u043a'),
    ('t', '\u0435'), ('y', '\u043d'), ('u', '\u0433'), ('i', '\u0448'),
    ('o', '\u0449'), ('p', '\u0437'), ('[', '\u0445'), ('{', '\u0425'),
    (']', '\u044a'), ('}', '\u042a'), ('a', '\u0444'), ('s', '\u044b'),
    ('d', '\u0432'), ('f', '\u0430'), ('g', '\u043f'), ('h', '\u0440'),
    ('j', '\u043e'), ('k', '\u043b'), ('l', '\u0434'), (';', '\u0436'),
    (':', '\u0416'), ("'", '\u044d'), ('"', '\u042d'), ('z', '\u044f'),
    ('x', '\u0447'), ('c', '\u0441'), ('v', '\u043c'), ('b', '\u0438'),
    ('n', '\u0442'), ('m', '\u044c'), (',', '\u0431'), ('<', '\u0411'),
    ('.', '\u044e'), ('>', '\u042e'), ('/', '.'), ('?', ','),
    ('`', '\u0451'), ('~', '\u0401'),
])

UK_QW = _pairs_with_upper([
    ('q', '\u0439'), ('w', '\u0446'), ('e', '\u0443'), ('r', '\u043a'),
    ('t', '\u0435'), ('y', '\u043d'), ('u', '\u0433'), ('i', '\u0448'),
    ('o', '\u0449'), ('p', '\u0437'), ('[', '\u0445'), ('{', '\u0425'),
    (']', '\u0457'), ('}', '\u0407'), ('a', '\u0444'), ('s', '\u0456'),
    ('d', '\u0432'), ('f', '\u0430'), ('g', '\u043f'), ('h', '\u0440'),
    ('j', '\u043e'), ('k', '\u043b'), ('l', '\u0434'), (';', '\u0436'),
    (':', '\u0416'), ("'", '\u0454'), ('"', '\u0404'), ('z', '\u044f'),
    ('x', '\u0447'), ('c', '\u0441'), ('v', '\u043c'), ('b', '\u0438'),
    ('n', '\u0442'), ('m', '\u044c'), (',', '\u0431'), ('<', '\u0411'),
    ('.', '\u044e'), ('>', '\u042e'), ('/', '.'), ('?', ','),
    ('`', "'"), ('\\', '\u0491'), ('|', '\u0490'),
])

AR_QW = {
    'q': '\u0636', 'Q': '\u064e', 'w': '\u0635', 'W': '\u064b',
    'e': '\u062b', 'E': '\u064f', 'r': '\u0642', 'R': '\u064c',
    't': '\u0641', 'T': '\u0641', 'y': '\u063a', 'Y': '\u0625',
    'u': '\u0639', 'U': '\u0639', 'i': '\u0647', 'I': '\u0647',
    'o': '\u062e', 'O': '\u062e', 'p': '\u062d', 'P': '\u062d',
    '[': '\u062c', ']': '\u062f',
    'a': '\u0634', 'A': '\u0650', 's': '\u0633', 'S': '\u064d',
    'd': '\u064a', 'D': '\u064a', 'f': '\u0628', 'F': '\u0628',
    'g': '\u0644', 'G': '\u0644', 'h': '\u0627', 'H': '\u0623',
    'j': '\u062a', 'J': '\u0640', 'k': '\u0646', 'K': '\u060c',
    'l': '\u0645', 'L': '\u0645', ';': '\u0643', "'": '\u0637',
    'z': '\u0626', 'Z': '\u0626', 'x': '\u0621', 'X': '\u0621',
    'c': '\u0624', 'C': '\u0624', 'v': '\u0631', 'V': '\u0631',
    'b': '\u0644\u0627', 'B': '\u0644\u0622',
    'n': '\u0649', 'N': '\u0622', 'm': '\u0629', 'M': '\u0629',
    ',': '\u0648', '.': '\u0632', '/': '\u0638', '?': '\u061f',
    '`': '\u0630',
}

EL_QW = _pairs_with_upper([
    ('q', ';'), ('w', '\u03c2'), ('e', '\u03b5'), ('r', '\u03c1'),
    ('t', '\u03c4'), ('y', '\u03c5'), ('u', '\u03b8'), ('i', '\u03b9'),
    ('o', '\u03bf'), ('p', '\u03c0'),
    ('a', '\u03b1'), ('s', '\u03c3'), ('d', '\u03b4'), ('f', '\u03c6'),
    ('g', '\u03b3'), ('h', '\u03b7'), ('j', '\u03be'), ('k', '\u03ba'),
    ('l', '\u03bb'),
    ('z', '\u03b6'), ('x', '\u03c7'), ('c', '\u03c8'), ('v', '\u03c9'),
    ('b', '\u03b2'), ('n', '\u03bd'), ('m', '\u03bc'),
])

DE_QW = {
    'y': 'z', 'Y': 'Z', 'z': 'y', 'Z': 'Y',
    '-': '\u00df', '_': '?', '=': '\u00b4',
    '[': '\u00fc', '{': '\u00dc', ']': '+', '}': '*',
    ';': '\u00f6', ':': '\u00d6', "'": '\u00e4', '"': '\u00c4',
    '\\': '#', '/': '-', '?': '_',
}

ES_QW = {
    ';': '\u00f1', ':': '\u00d1',
    "'": '\u00b4', '[': '`', ']': '+',
    '-': "'", '=': '\u00a1', '/': '-', '?': '_',
    '\\': '\u00e7', '|': '\u00c7',
}


# --- Corpus compacts authentiques pour bigrammes de detection ---

RU_CORPUS = (
    "привет как дела доброе утро добрый вечер спасибо большое пожалуйста "
    "сегодня хорошая погода я работаю дома мы идем в магазин завтра будет встреча "
    "это очень важно для нашей команды нужно проверить документ перед отправкой "
    "привет всем я забыл переключить раскладку клавиатуры на русский язык "
    "хорошо давай созвонимся вечером после работы когда ты будешь свободен "
    "книга лежит на столе в комнате напротив окна весна пришла в город "
    "человек время жизнь день рука работа слово место лицо друг глаз вопрос дом "
    "сторона страна мир случай голова ребенок сила конец вид система часть город "
    "отношение женщина деньги земля машина вода отец проблема час право нога решение "
    "дверь образ история власть закон война бог голос тысяча книга возможность результат "
    "ночь стол имя область статья число компания народ жена группа развитие процесс "
    "суд условие средство начало свет пора путь душа уровень форма связь минута улица "
    "вечер качество мысль дорога мать действие месяц государство язык любовь взгляд "
    "мама век школа цель общество деятельность организация президент комната порядок "
    "момент театр письмо утро помощь ситуация роль рубль смысл состояние квартира "
    "орган внимание тело труд сын мера смерть рынок программа задача предприятие окно "
    "разговор правительство семья производство информация положение центр ответ муж "
    "автор стена интерес федерация правило управление мужчина идея партия совет счет "
    "сердце движение вещь материал неделя чувство глава наука ряд газета причина плечо "
    "цена план речь точка основа товарищ культура данные мнение документ институт ход "
    "проект встреча директор срок палец опыт служба судьба девушка очередь лес состав "
    "член количество событие объект зал создание значение период шаг брат искусство "
    "структура номер пример исследование гражданин игра начальник рост тема принцип "
    "метод тип фильм край гость воздух характер борьба использование размер образование "
    "мальчик кровь район небо армия класс представитель участие девочка политика герой "
    "картина доллар спина территория пол поляна река озеро море гора солнце луна звезда "
    "я ты он она оно мы вы они мой твой наш ваш его ее их этот тот такой который "
    "быть мочь сказать говорить знать стать есть хотеть видеть идти стоять думать "
    "спросить сделать жить смотреть работать понять пойти дать ждать любить писать "
    "читать слушать слышать помнить забыть найти взять положить открыть закрыть начать "
)

UK_CORPUS = (
    "привіт як справи добрий ранок добрий вечір дякую дуже будь ласка "
    "сьогодні гарна погода я працюю вдома ми йдемо до магазину завтра буде зустріч "
    "це дуже важливо для нашої команди потрібно перевірити документ перед відправкою "
    "привіт усім я забув перемкнути розкладку клавіатури на українську мову "
    "добре давай зідзвонимося ввечері після роботи коли ти будеш вільний "
    "україна київ львів одеса харків дніпро карпати море річка сонце небо земля "
    "людина час життя день рука робота слово місце друг питання дім країна світ "
    "голова дитина сила кінець система частина місто гроші машина вода батько "
    "проблема година право рішення двері історія закон голос книга можливість результат "
    "ніч стіл ім'я стаття число компанія народ родина розвиток процес умова початок "
    "світло шлях душа рівень форма зв'язок хвилина вулиця вечір думка дорога мати "
    "місяць держава мова любов погляд мама школа мета суспільство кімната порядок "
    "лист ранок допомога ситуація стан квартира увага праця син ринок програма "
    "завдання вікно розмова сім'я інформація центр відповідь автор стіна інтерес "
    "правило управління ідея рада серце рух річ тиждень почуття наука газета причина "
    "ціна план мовлення точка основа культура думка документ проект зустріч досвід "
    "служба доля дівчина черга ліс склад кількість подія зал значення період крок "
    "брат мистецтво номер приклад дослідження гра ріст тема принцип метод фільм "
    "гість повітря характер розмір освіта хлопчик район небо клас політика картина "
    "я ти він вона воно ми ви вони мій твій наш ваш його її їхній цей той який "
    "бути могти сказати говорити знати стати хотіти бачити йти стояти думати "
    "запитати зробити жити дивитися працювати зрозуміти піти дати чекати любити "
    "писати читати слухати чути пам'ятати забути знайти взяти відкрити закрити "
)

AR_CORPUS = (
    "مرحبا كيف حالك صباح الخير مساء الخير شكرا جزيلا من فضلك عفوا اهلا وسهلا "
    "اليوم الطقس جميل جدا انا اعمل في المنزل نحن نذهب الى السوق غدا لدينا اجتماع "
    "هذا مهم جدا لفريق العمل يجب مراجعة المستند قبل الارسال عبر البريد الالكتروني "
    "السلام عليكم ورحمة الله وبركاته كيف الامور اتمنى لك يوما سعيدا وموفقا "
    "نسيت تغيير لغة لوحة المفاتيح الى اللغة العربية اثناء الكتابة على الحاسوب "
    "الكتاب على الطاولة في الغرفة امام النافذة المدينة جميلة في فصل الربيع "
    "انسان وقت حياة يوم يد عمل كلمة مكان وجه صديق عين سؤال بيت بلد عالم "
    "راس طفل قوة نهاية نظام جزء مدينة مال سيارة ماء اب مشكلة ساعة حق قرار "
    "باب تاريخ قانون صوت الف كتاب فرصة نتيجة ليل طاولة اسم مقال عدد شركة شعب "
    "اسرة تطور عملية شرط بداية نور طريق روح مستوى شكل اتصال دقيقة شارع مساء "
    "جودة فكرة ام شهر دولة لغة حب نظرة مدرسة هدف مجتمع منظمة غرفة ترتيب لحظة "
    "رسالة صباح مساعدة وضع حالة شقة انتباه جسم جهد ابن سوق برنامج مهمة نافذة "
    "حديث عائلة معلومات مركز جواب كاتب جدار اهتمام قاعدة ادارة قلب حركة شيء "
    "اسبوع شعور علم صحيفة سبب سعر خطة كلام نقطة اساس ثقافة راي وثيقة مشروع "
    "لقاء مدير خبرة خدمة نصيب غابة كمية حدث قاعة معنى فترة خطوة اخ فن رقم "
    "مثال دراسة لعبة نمو موضوع مبدأ اسلوب نوع فيلم ضيف هواء طبيعة حجم تعليم "
    "سماء بحر نهر جبل شمس قمر نجمة ارض انا انت هو هي نحن انتم هم هذا هذه ذلك "
    "كان يكون قال يقول علم يعلم اراد يريد راى يرى ذهب يذهب عمل يعمل فهم يفهم "
    "كتب يكتب قرا يقرا سمع يسمع تذكر نسي وجد اخذ فتح اغلق بدا انتهى ساعد "
)

EL_CORPUS = (
    "γεια σου τι κανεις καλημερα καλησπερα καληνυχτα ευχαριστω πολυ παρακαλω "
    "σημερα ο καιρος ειναι πολυ καλος δουλευω απο το σπιτι παμε στο καταστημα "
    "αυριο εχουμε συναντηση αυτο ειναι πολυ σημαντικο για την ομαδα μας "
    "ξεχασα να αλλαξω τη γλωσσα του πληκτρολογιου στα ελληνικα ενω εγραφα "
    "ενταξει ας μιλησουμε το βραδυ μετα τη δουλεια οταν θα εισαι ελευθερος "
    "το βιβλιο βρισκεται πανω στο τραπεζι στο δωματιο απεναντι απο το παραθυρο "
    "ανθρωπος χρονος ζωη μερα χερι δουλεια λεξη μερος προσωπο φιλος ματι ερωτηση "
    "σπιτι χωρα κοσμος κεφαλι παιδι δυναμη τελος συστημα πολη χρηματα αυτοκινητο "
    "νερο πατερας προβλημα ωρα δικαιωμα αποφαση πορτα ιστορια νομος φωνη βιβλιο "
    "αποτελεσμα νυχτα τραπεζι ονομα αρθρο αριθμος εταιρεια λαος οικογενεια αναπτυξη "
    "διαδικασια αρχη φως δρομος ψυχη επιπεδο μορφη σχεση λεπτο βραδυ σκεψη μητερα "
    "μηνας κρατος γλωσσα αγαπη βλεμμα σχολειο στοχος κοινωνια οργανωση δωματιο ταξη "
    "στιγμη γραμμα πρωι βοηθεια κατασταση ρολος νοημα διαμερισμα προσοχη σωμα "
    "αγορα προγραμμα εργασια παραθυρο συζητηση πληροφορια κεντρο απαντηση συγγραφεας "
    "τοιχος ενδιαφερον κανονας διοικηση ιδεα συμβουλιο καρδια κινηση πραγμα εβδομαδα "
    "αισθημα επιστημη εφημεριδα αιτια τιμη σχεδιο σημειο βαση πολιτισμος γνωμη "
    "εγγραφο συναντηση διευθυντης εμπειρια υπηρεσια δασος ποσοτητα γεγονος αιθουσα "
    "σημασια περιοδος βημα αδελφος τεχνη παραδειγμα ερευνα παιχνιδι θεμα αρχη "
    "μεθοδος ταινια επισκεπτης αερας χαρακτηρας μεγεθος εκπαιδευση ουρανος θαλασσα "
    "εγω εσυ αυτος αυτη αυτο εμεις εσεις αυτοι ειμαι εχω κανω λεω ξερω θελω "
    "βλεπω παω σκεφτομαι ρωταω ζω δουλευω καταλαβαινω δινω περιμενω αγαπω γραφω "
    "διαβαζω ακουω θυμαμαι ξεχναω βρισκω παιρνω ανοιγω κλεινω αρχιζω τελειωνω "
)

DE_CORPUS = (
    "hallo guten morgen guten abend vielen dank bitte schön wie geht es dir "
    "heute ist das wetter sehr schön ich arbeite zu hause wir gehen einkaufen "
    "morgen haben wir ein treffen das ist sehr wichtig für unser team "
    "ich habe vergessen die tastatur auf deutsch umzustellen während ich schrieb "
    "können wir heute abend nach der arbeit telefonieren wenn du zeit hast "
    "das buch liegt auf dem tisch im zimmer gegenüber dem fenster der frühling "
    "mensch zeit leben tag hand arbeit wort ort gesicht freund auge frage haus "
    "land welt kopf kind kraft ende system teil stadt geld auto wasser vater "
    "problem stunde recht entscheidung tür geschichte gesetz stimme buch ergebnis "
    "nacht tisch name artikel zahl unternehmen volk familie entwicklung prozess "
    "bedingung anfang licht weg seele ebene form verbindung minute straße abend "
    "gedanke mutter monat staat sprache liebe blick schule ziel gesellschaft "
    "zimmer ordnung moment brief morgen hilfe situation rolle zustand wohnung "
    "aufmerksamkeit körper markt programm aufgabe fenster gespräch information "
    "zentrum antwort autor wand interesse regel verwaltung idee rat herz bewegung "
    "sache woche gefühl wissenschaft zeitung grund preis plan punkt basis kultur "
    "meinung dokument projekt treffen leiter erfahrung dienst wald menge ereignis "
    "saal bedeutung schritt bruder kunst nummer beispiel forschung spiel thema "
    "prinzip methode film gast luft charakter größe bildung himmel meer berg "
    "sonne mond stern erde ich du er sie es wir ihr mein dein unser euer dieser "
    "sein haben können sagen sprechen wissen werden wollen sehen gehen stehen "
    "denken fragen machen leben arbeiten verstehen geben warten lieben schreiben "
    "lesen hören erinnern vergessen finden nehmen öffnen schließen beginnen "
    "über können müssen dürfen möchten größer schöner älter wärmer kälter häuser "
    "straße weiß heißen fuß gruß maß groß süß spaß fleißig mädchen brötchen "
    "natürlich plötzlich häufig täglich jährlich möglich nötig wichtig richtig "
    "österreich zürich münchen köln düsseldorf nürnberg würzburg lübeck "
    "entschuldigung bitte prüfen sie die anhänge vor dem versenden der nachricht "
)

ES_CORPUS = (
    "hola buenos días buenas tardes buenas noches muchas gracias por favor cómo estás "
    "hoy hace muy buen tiempo trabajo desde casa vamos a la tienda mañana tenemos reunión "
    "esto es muy importante para nuestro equipo hay que revisar el documento antes de enviar "
    "se me olvidó cambiar el idioma del teclado a español mientras estaba escribiendo "
    "podemos hablar esta noche después del trabajo cuando estés libre en casa "
    "el libro está sobre la mesa en la habitación frente a la ventana la primavera "
    "persona tiempo vida día mano trabajo palabra lugar cara amigo ojo pregunta casa "
    "país mundo cabeza niño fuerza fin sistema parte ciudad dinero coche agua padre "
    "problema hora derecho decisión puerta historia ley voz libro resultado noche "
    "mesa nombre artículo número empresa pueblo familia desarrollo proceso condición "
    "principio luz camino alma nivel forma relación minuto calle tarde pensamiento "
    "madre mes estado idioma amor mirada escuela objetivo sociedad organización "
    "habitación orden momento carta mañana ayuda situación papel sentido apartamento "
    "atención cuerpo esfuerzo hijo mercado programa tarea ventana conversación "
    "información centro respuesta autor pared interés regla gestión idea consejo "
    "corazón movimiento cosa semana sentimiento ciencia periódico causa precio plan "
    "punto base cultura opinión documento proyecto reunión director experiencia "
    "servicio bosque cantidad evento sala significado período paso hermano arte "
    "ejemplo estudio juego crecimiento tema principio método película invitado aire "
    "españa español niño niña año mañana sueño pequeño señor señora compañía montaña "
    "cielo mar río sol luna estrella tierra yo tú él ella nosotros vosotros ellos "
    "ser estar tener poder decir hablar saber querer ver ir pensar preguntar hacer "
    "vivir mirar trabajar entender dar esperar amar escribir leer escuchar recordar "
    "olvidar encontrar tomar abrir cerrar empezar terminar ayudar llegar salir "
    "también además después todavía así aquí allí quizás según través único público "
    "música página teléfono código rápido fácil difícil próximo último sábado miércoles "
)


PACK_SPECS = [
    {
        'id': 'ru',
        'version': '1.0.0',
        'name': {'fr': 'Russe (JCUKEN)', 'en': 'Russian (JCUKEN)', 'he': '\u05e8\u05d5\u05e1\u05d9\u05ea (JCUKEN)'},
        'nativeName': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439',
        'badge': 'RU',
        'script': 'cyrillic',
        'scriptRegex': r'[\u0400-\u04FF]',
        'rtl': False,
        'qwToLang': RU_QW,
        'alpha': '\u0430\u0431\u0432\u0433\u0434\u0435\u0451\u0436\u0437\u0438\u0439\u043a\u043b\u043c\u043d\u043e\u043f\u0440\u0441\u0442\u0443\u0444\u0445\u0446\u0447\u0448\u0449\u044a\u044b\u044c\u044d\u044e\u044f .,!?',
        'corpus': RU_CORPUS,
        'examples': [
            {'in': 'ghbdtn rfr ltkf', 'out': '\u043f\u0440\u0438\u0432\u0435\u0442 \u043a\u0430\u043a \u0434\u0435\u043b\u0430', 'layout': 'qwerty'},
            {'in': '\u0444\u044b\u0432\u0430', 'out': 'asdf', 'layout': 'qwerty'},
        ],
    },
    {
        'id': 'ar',
        'version': '1.0.0',
        'name': {'fr': 'Arabe (101)', 'en': 'Arabic (101)', 'he': '\u05e2\u05e8\u05d1\u05d9\u05ea (101)'},
        'nativeName': '\u0627\u0644\u0639\u0631\u0628\u064a\u0629',
        'badge': 'AR',
        'script': 'arabic',
        'scriptRegex': r'[\u0600-\u06FF]',
        'rtl': True,
        'qwToLang': AR_QW,
        'alpha': '\u0621\u0622\u0623\u0624\u0625\u0626\u0627\u0628\u0629\u062a\u062b\u062c\u062d\u062e\u062f\u0630\u0631\u0632\u0633\u0634\u0635\u0636\u0637\u0638\u0639\u063a\u0641\u0642\u0643\u0644\u0645\u0646\u0647\u0648\u0649\u064a .,!?',
        'corpus': AR_CORPUS,
        'examples': [
            {'in': 'lvpfh', 'out': '\u0645\u0631\u062d\u0628\u0627', 'layout': 'qwerty'},
            {'in': 'ahghl', 'out': '\u0634\u0627\u0644\u0627\u0645', 'layout': 'qwerty'},
        ],
    },
    {
        'id': 'el',
        'version': '1.0.0',
        'name': {'fr': 'Grec (Standard)', 'en': 'Greek (Standard)', 'he': '\u05d9\u05d5\u05d5\u05e0\u05d9\u05ea'},
        'nativeName': '\u0395\u03bb\u03bb\u03b7\u03bd\u03b9\u03ba\u03ac',
        'badge': 'EL',
        'script': 'greek',
        'scriptRegex': r'[\u0370-\u03FF]',
        'rtl': False,
        'qwToLang': EL_QW,
        'alpha': '\u03b1\u03b2\u03b3\u03b4\u03b5\u03b6\u03b7\u03b8\u03b9\u03ba\u03bb\u03bc\u03bd\u03be\u03bf\u03c0\u03c1\u03c3\u03c2\u03c4\u03c5\u03c6\u03c7\u03c8\u03c9 .,!?',
        'corpus': EL_CORPUS,
        'examples': [
            {'in': 'geia sou', 'out': '\u03b3\u03b5\u03b9\u03b1 \u03c3\u03bf\u03c5', 'layout': 'qwerty'},
            {'in': 'kalhmera', 'out': '\u03ba\u03b1\u03bb\u03b7\u03bc\u03b5\u03c1\u03b1', 'layout': 'qwerty'},
        ],
    },
    {
        'id': 'uk',
        'version': '1.0.0',
        'name': {'fr': 'Ukrainien', 'en': 'Ukrainian', 'he': '\u05d0\u05d5\u05e7\u05e8\u05d0\u05d9\u05e0\u05d9\u05ea'},
        'nativeName': '\u0423\u043a\u0440\u0430\u0457\u043d\u0441\u044c\u043a\u0430',
        'badge': 'UK',
        'script': 'cyrillic',
        'scriptRegex': r'[\u0400-\u04FF]',
        'rtl': False,
        'qwToLang': UK_QW,
        'alpha': "\u0430\u0431\u0432\u0433\u0491\u0434\u0435\u0454\u0436\u0437\u0438\u0456\u0457\u0439\u043a\u043b\u043c\u043d\u043e\u043f\u0440\u0441\u0442\u0443\u0444\u0445\u0446\u0447\u0448\u0449\u044c\u044e\u044f' .,!?",
        'corpus': UK_CORPUS,
        'examples': [
            {'in': 'ghbdsn', 'out': '\u043f\u0440\u0438\u0432\u0456\u0442', 'layout': 'qwerty'},
        ],
    },
    {
        'id': 'de',
        'version': '1.0.0',
        'name': {'fr': 'Allemand (QWERTZ)', 'en': 'German (QWERTZ)', 'he': '\u05d2\u05e8\u05de\u05e0\u05d9\u05ea (QWERTZ)'},
        'nativeName': 'Deutsch',
        'badge': 'DE',
        'script': 'latin',
        'scriptRegex': '',
        'rtl': False,
        'qwToLang': DE_QW,
        'alpha': 'abcdefghijklmnopqrstuvwxyz\u00e4\u00f6\u00fc\u00df .,!?',
        'corpus': DE_CORPUS,
        'examples': [
            {'in': 'qwertz', 'out': 'qwerty', 'layout': 'qwerty'},
        ],
    },
    {
        'id': 'es',
        'version': '1.0.0',
        'name': {'fr': 'Espagnol (QWERTY ES)', 'en': 'Spanish (QWERTY ES)', 'he': '\u05e1\u05e4\u05e8\u05d3\u05d9\u05ea'},
        'nativeName': 'Espa\u00f1ol',
        'badge': 'ES',
        'script': 'latin',
        'scriptRegex': '',
        'rtl': False,
        'qwToLang': ES_QW,
        'alpha': 'abcdefghijklmnopqrstuvwxyz\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa\u00fc .,!?',
        'corpus': ES_CORPUS,
        'examples': [
            {'in': 'espa;ol', 'out': 'espa\u00f1ol', 'layout': 'qwerty'},
        ],
    },
]


def build_pack(spec):
    qw_to_lang = spec['qwToLang']
    lang_to_qw = _invert_map(qw_to_lang)
    az_to_lang = _from_qw_to_az(qw_to_lang)
    lang_to_az = _invert_map(az_to_lang)
    model = _build_bigram_model(spec['alpha'], spec['corpus'])
    return {
        'id': spec['id'],
        'version': spec['version'],
        'name': spec['name'],
        'nativeName': spec['nativeName'],
        'badge': spec['badge'],
        'script': spec['script'],
        'scriptRegex': spec['scriptRegex'],
        'rtl': spec['rtl'],
        'maps': {
            'qwToLang': qw_to_lang,
            'langToQw': lang_to_qw,
            'azToLang': az_to_lang,
            'langToAz': lang_to_az,
        },
        'model': model,
        'examples': spec['examples'],
    }


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    catalog = {'version': '1.0.0', 'packs': []}
    for spec in PACK_SPECS:
        pack = build_pack(spec)
        raw = (json.dumps(pack, ensure_ascii=True, separators=(',', ':')) + '\n').encode('utf-8')
        sha = hashlib.sha256(raw).hexdigest()
        fname = '%s.json' % spec['id']
        path = os.path.join(OUT_DIR, fname)
        with open(path, 'wb') as f:
            f.write(raw)
        entry = {
            'id': spec['id'],
            'version': spec['version'],
            'name': spec['name'],
            'nativeName': spec['nativeName'],
            'badge': spec['badge'],
            'script': spec['script'],
            'rtl': spec['rtl'],
            'size': len(raw),
            'sha256': sha,
            'urls': [
                '%s/%s' % (BASE_PAGES, fname),
                '%s/%s' % (BASE_RAW, fname),
            ],
        }
        catalog['packs'].append(entry)
        print('OK %s (%d o, sha256=%s)' % (fname, len(raw), sha[:16]))
    cat_raw = (json.dumps(catalog, ensure_ascii=True, indent=2) + '\n').encode('utf-8')
    with open(os.path.join(OUT_DIR, 'catalog.json'), 'wb') as f:
        f.write(cat_raw)
    print('OK catalog.json (%d packs)' % len(catalog['packs']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
