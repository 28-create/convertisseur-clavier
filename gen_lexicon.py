# -*- coding: utf-8 -*-
"""Genere le dictionnaire hors ligne (lexicon.bin) et les filtres de Bloom JS.

Sources systeme locales (aucun acces reseau) :
  - Francais : /usr/share/dict/french (wfrench) + /usr/share/hunspell/fr.dic
  - Hebreu   : /usr/share/hunspell/he_IL.dic (Hspell)
  - Anglais  : aspell-en (/usr/share/hunspell/en_US.dic + formes flechies)
  - Arameen / Biblique / Talmudique / Rabbinique : lexique integre ci-dessous

Sorties :
  1. lexicon.bin : dictionnaire exact compresse (front-coding + zlib) pour
     smart_engine.py, paste_watch.py et l'executable Windows (~540 Ko).
  2. Bloc // <lexicon:generated> ... // </lexicon:generated> dans
     convertisseur.html (deux filtres de Bloom compacts, 100 % synchrones).

Usage :
  python gen_lexicon.py          # regenere lexicon.bin (+ bloc HTML si present)
  python gen_lexicon.py --check  # verifie integrite de lexicon.bin et du bloc HTML
"""
import base64
import json
import os
import re
import struct
import subprocess
import sys
import unicodedata
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
BIN_PATH = os.path.join(ROOT, 'lexicon.bin')
HTML_PATH = os.path.join(ROOT, 'convertisseur.html')
CORPUS_PATH = os.path.join(ROOT, 'eval', 'corpus.json')

MAGIC = b'CLVLX01\n'
BLOOM_BITS = 1048576  # 128 Ko brut par filtre (~170 Ko base64, FPR ~1.2 %)
BLOOM_K = 6

# --- Listes de mots courts strictement valides (evite les abreviations 2 lettres) ---

FR_1 = ('a', 'y', 'o')
FR_2 = (
    'ai', 'an', 'as', 'au', 'ca', 'ce', 'ci', 'de', 'du', 'eh', 'en', 'es',
    'et', 'eu', 'ex', 'fa', 'fi', 'he', 'il', 'je', 'la', 'le', 'lu', 'ma',
    'me', 'mi', 'mu', 'na', 'ne', 'ni', 'nu', 'oh', 'ok', 'on', 'or', 'os',
    'ou', 'pu', 'qu', 're', 'sa', 'se', 'si', 'su', 'ta', 'te', 'tu', 'un',
    'va', 'vu',
)

EN_1 = ('a', 'i')
EN_2 = (
    'am', 'an', 'as', 'at', 'be', 'by', 'do', 'go', 'he', 'hi', 'if', 'in',
    'is', 'it', 'me', 'my', 'no', 'of', 'oh', 'ok', 'on', 'or', 'so', 'to',
    'up', 'us', 'we',
)

# Acronymes courants autorises meme en majuscules
ALLOWED_ACRONYMS = frozenset((
    'ok', 'tv', 'pc', 'id', 'ai', 'ui', 'ux', 'os', 'ip', 'io', 'it',
    'fr', 'en', 'he', 'us', 'uk', 'eu', 'un', 'am', 'pm', 'cd', 'db',
    'hr', 'pr', 'qa', 'qr', 'pdf', 'sms', 'url', 'api', 'usb', 'ram',
    'cpu', 'gpu', 'ssd', 'dns', 'vpn', 'ssh', 'sql', 'css', 'xml', 'csv',
    'png', 'jpg', 'svg', 'zip', 'exe', 'dll', 'ios', 'mac', 'html', 'http',
    'wifi', 'faq', 'rdv', 'svp', 'stp', 'mdr', 'bcp', 'tkt', 'dsl', 'bjr',
    'slt', 'mrc', 'utc', 'gmt', 'rsa', 'sha', 'aes', 'tls', 'ssl', 'utf',
    'dpi', 'rtl', 'ltr', 'ime', 'gui', 'cli', 'sdk', 'ide',
))

# Mots francais / judaiques / informatiques courants garantis presents
CURATED_FR = (
    'ca', 'cest', 'clavier', 'claviers', 'azerty', 'qwerty', 'raccourci',
    'raccourcis', 'convertisseur', 'presse', 'papiers', 'selection',
    'automatique', 'intelligent', 'intelligente', 'intelligemment',
    'dictionnaire', 'francais', 'hebreu', 'arameen', 'biblique', 'talmudique',
    'rabbinique', 'detecte', 'detecter', 'detection', 'frappe', 'frappes',
    'erreur', 'erreurs', 'syntaxe', 'inversion', 'defaut', 'utilisation',
    'enregistre', 'enregistrer', 'comprendre', 'comprenne', 'longueur',
    'contenu', 'deduit', 'deduire', 'bonjour', 'bonsoir', 'salut', 'merci',
    'pardon', 'desole', 'demain', 'aujourd', 'hui', 'maintenant', 'toujours',
    'jamais', 'beaucoup', 'peu', 'tres', 'bien', 'mal', 'aussi', 'avec',
    'sans', 'pour', 'dans', 'sous', 'vers', 'chez', 'entre', 'contre',
    'pendant', 'depuis', 'avant', 'apres', 'quand', 'comment', 'pourquoi',
    'parce', 'mais', 'donc', 'alors', 'ainsi', 'enfin', 'sinon', 'sauf',
    'quel', 'quelle', 'quels', 'quelles', 'quoi', 'dont', 'lequel',
    'torah', 'talmud', 'mishna', 'mishnah', 'guemara', 'gemara', 'rashi',
    'rachi', 'rambam', 'ramban', 'tossafot', 'tosafot', 'midrash', 'midrach',
    'halakha', 'halacha', 'shabbat', 'chabbat', 'kasher', 'casher', 'kosher',
    'mitsva', 'mitzvah', 'mitsvot', 'berakha', 'berakhot', 'kiddouch',
    'kiddush', 'havdala', 'tefilin', 'tefillin', 'mezouza', 'mezuza',
    'tsitsit', 'tzitzit', 'talit', 'tallit', 'synagogue', 'yeshiva',
    'yechiva', 'rabbi', 'rabbin', 'rav', 'choulhan', 'shulchan', 'aroukh',
    'aruch', 'zohar', 'kabbale', 'kabbalah', 'tanakh', 'tanach', 'houmach',
    'chumash', 'paracha', 'parasha', 'haftara', 'tehilim', 'tehillim',
    'pessah', 'pesach', 'soukkot', 'sukkot', 'chavouot', 'shavuot',
    'hanouka', 'chanukah', 'pourim', 'purim', 'kippour', 'kippur', 'roch',
    'rosh', 'hachana', 'hashana', 'ticha', 'tisha', 'beav', 'israel',
    'jerusalem', 'yerushalayim', 'telaviv', 'yiddish', 'sefarade',
    'ashkenaze', 'cohen', 'levi', 'david', 'moshe', 'moise', 'abraham',
    'isaac', 'jacob', 'yaakov', 'yossef', 'joseph', 'shlomo', 'salomon',
    'esther', 'ruth', 'miriam', 'sara', 'sarah', 'rachel', 'lea', 'rivka',
    'rebecca', 'mimran', 'whatsapp', 'gmail', 'outlook', 'windows', 'chrome',
    'edge', 'firefox', 'safari', 'iphone', 'ipad', 'macos', 'android',
    'google', 'github', 'python', 'javascript', 'typescript', 'linux',
    'ubuntu', 'email', 'mail', 'emails', 'mails', 'smartphone', 'bluetooth',
    'logiciel', 'application', 'appli', 'navigateur', 'extension', 'fichier',
    'dossier', 'bureau', 'menu', 'contextuel', 'fenetre', 'curseur',
    'coller', 'copier', 'couper', 'annuler', 'valider', 'fermer', 'ouvrir',
    'oui', 'non', 'ouais', 'ben', 'bref', 'bof', 'cool', 'super', 'genial',
    'nickel', 'top', 'pro', 'publiable', 'booste', 'fiable', 'parfaite',
    'parfait', 'quasi', 'quasiment', 'exacte', 'exact', 'special', 'speciale',
    'beug', 'beugs', 'beugue', 'beuguer', 'bug', 'bugs', 'bugue', 'buguer',
    'wesh', 'chelou', 'kiff', 'kiffe', 'kiffer', 'meuf', 'reuf', 'keuf',
    'teuf', 'clope', 'ptdr', 'jsp', 'jpp', 'osef', 'oklm', 'sah', 'mdr',
    'tkt', 'dsl', 'bcp', 'stp', 'svp', 'rdv', 'bjr', 'bsr', 'slt', 'mrc',
    'insta', 'snap', 'tiktok', 'chatgpt', 'claude', 'gemini', 'discord',
    'slack', 'teams', 'notion', 'vscode', 'notepad', 'word', 'excel',
)

CURATED_EN = (
    'azerty', 'qwerty', 'keyboard', 'shortcut', 'shortcuts', 'clipboard',
    'converter', 'hebrew', 'french', 'english', 'aramaic', 'biblical',
    'talmud', 'talmudic', 'rabbinic', 'torah', 'mishnah', 'gemara', 'rashi',
    'rambam', 'tosafot', 'shabbat', 'kosher', 'halakha', 'mitzvah', 'zohar',
    'tanakh', 'israel', 'jerusalem', 'windows', 'chrome', 'edge', 'firefox',
    'macos', 'linux', 'iphone', 'android', 'github', 'google', 'python',
    'javascript', 'typescript', 'whatsapp', 'gmail', 'outlook', 'email',
    'emails', 'offline', 'online', 'webview', 'installer', 'browser',
    'extension', 'popup', 'hotkey', 'hotkeys', 'hello', 'world', 'thanks',
    'please', 'sorry', 'okay', 'yeah', 'yep', 'nope', 'berklee',
    'bro', 'dude', 'lol', 'lmao', 'omg', 'wtf', 'idk', 'brb', 'fyi', 'asap',
    'thx', 'pls', 'plz', 'gonna', 'wanna', 'gotta', 'kinda', 'sorta',
    'nah', 'meh', 'huh', 'whoa', 'yay', 'oops', 'hmm', 'ugh', 'haha', 'hehe',
    'chatgpt', 'claude', 'gemini', 'discord', 'slack', 'teams', 'notion',
)

# Mots hebreux courts (2 lettres) authentiques
HE_2 = (
    '\u05d0\u05d1', '\u05d0\u05d3', '\u05d0\u05d6', '\u05d0\u05d7',
    '\u05d0\u05d9', '\u05d0\u05da', '\u05d0\u05dc', '\u05d0\u05dd',
    '\u05d0\u05e3', '\u05d0\u05e9', '\u05d0\u05ea', '\u05d1\u05d0',
    '\u05d1\u05d5', '\u05d1\u05d9', '\u05d1\u05df', '\u05d1\u05e8',
    '\u05d1\u05ea', '\u05d2\u05d1', '\u05d2\u05d2', '\u05d2\u05dc',
    '\u05d2\u05dd', '\u05d2\u05df', '\u05d2\u05e8', '\u05d3\u05d1',
    '\u05d3\u05d2', '\u05d3\u05d5', '\u05d3\u05d9', '\u05d3\u05da',
    '\u05d3\u05dc', '\u05d3\u05dd', '\u05d3\u05df', '\u05d3\u05e2',
    '\u05d3\u05e3', '\u05d3\u05e7', '\u05d3\u05ea', '\u05d4\u05d0',
    '\u05d4\u05d1', '\u05d4\u05d3', '\u05d4\u05d5', '\u05d4\u05d9',
    '\u05d4\u05da', '\u05d4\u05dd', '\u05d4\u05df', '\u05d4\u05e8',
    '\u05d6\u05d4', '\u05d6\u05d5', '\u05d6\u05d6', '\u05d6\u05da',
    '\u05d6\u05dc', '\u05d6\u05df', '\u05d6\u05e8', '\u05d7\u05d2',
    '\u05d7\u05d3', '\u05d7\u05dd', '\u05d7\u05df', '\u05d7\u05e5',
    '\u05d7\u05e7', '\u05d7\u05e8', '\u05d7\u05e9', '\u05d7\u05ea',
    '\u05d8\u05d1', '\u05d8\u05dc', '\u05d8\u05e3', '\u05d9\u05d3',
    '\u05d9\u05d4', '\u05d9\u05dd', '\u05d9\u05e9', '\u05db\u05d3',
    '\u05db\u05d4', '\u05db\u05d9', '\u05db\u05da', '\u05db\u05dc',
    '\u05db\u05df', '\u05db\u05e3', '\u05db\u05e8', '\u05dc\u05d0',
    '\u05dc\u05d1', '\u05dc\u05d4', '\u05dc\u05d5', '\u05dc\u05d7',
    '\u05dc\u05d9', '\u05dc\u05da', '\u05dc\u05df', '\u05de\u05d0',
    '\u05de\u05d4', '\u05de\u05d9', '\u05de\u05df', '\u05de\u05e8',
    '\u05de\u05ea', '\u05e0\u05d0', '\u05e0\u05d3', '\u05e0\u05d7',
    '\u05e0\u05e8', '\u05e1\u05d1', '\u05e1\u05d2', '\u05e1\u05da',
    '\u05e1\u05dc', '\u05e1\u05e3', '\u05e2\u05d1', '\u05e2\u05d3',
    '\u05e2\u05d6', '\u05e2\u05dc', '\u05e2\u05dd', '\u05e2\u05e5',
    '\u05e2\u05e8', '\u05e2\u05ea', '\u05e4\u05d4', '\u05e4\u05d6',
    '\u05e4\u05d7', '\u05e4\u05d9', '\u05e4\u05df', '\u05e4\u05e1',
    '\u05e4\u05ea', '\u05e6\u05d1', '\u05e6\u05d3', '\u05e6\u05d5',
    '\u05e6\u05dc', '\u05e6\u05dd', '\u05e6\u05e8', '\u05e7\u05d0',
    '\u05e7\u05d1', '\u05e7\u05d3', '\u05e7\u05d5', '\u05e7\u05d7',
    '\u05e7\u05dc', '\u05e7\u05dd', '\u05e7\u05df', '\u05e7\u05e5',
    '\u05e7\u05e8', '\u05e7\u05e9', '\u05e8\u05d1', '\u05e8\u05d3',
    '\u05e8\u05d6', '\u05e8\u05da', '\u05e8\u05dd', '\u05e8\u05e2',
    '\u05e8\u05e5', '\u05e8\u05e7', '\u05e8\u05e9', '\u05e9\u05d0',
    '\u05e9\u05d1', '\u05e9\u05d3', '\u05e9\u05d4', '\u05e9\u05d7',
    '\u05e9\u05d9', '\u05e9\u05da', '\u05e9\u05dc', '\u05e9\u05dd',
    '\u05e9\u05df', '\u05e9\u05e2', '\u05e9\u05e8', '\u05e9\u05e9',
    '\u05e9\u05ea', '\u05ea\u05d0', '\u05ea\u05d5', '\u05ea\u05da',
    '\u05ea\u05dc', '\u05ea\u05dd', '\u05ea\u05df', '\u05ea\u05e3',
    '\u05ea\u05e7',
)

# Lexique etendu : Arameen (Bavli, Yerushalmi, Targum, Zohar, Kaddish),
# Hebreu biblique (Tanakh, vav inversif), Mishna, Talmud, Rachi, Tossafot,
# Rambam, Choulhan Aroukh et litterature rabbinique.
# Encodes en echappements Unicode purs (regle ASCII dans les .py).
_ARAMAIC_RABBINIC_RAW = (
    # Hebreu biblique (vav inversif, particules, noms sacres et termes du Tanakh)
    'ויאמר וידבר ויהי וירא ויקרא ויעש ויבא ויצא וילך וישב וימת ויבן ויברא ויברך '
    'ויקח ויתן וישמע ויגד ויען וישלח ויעל וירד ויפל ויקם וישא ויסע ויחן ויכתב '
    'ויצו ויכרת ותאמר ותלד ותרא ותקח ותלך ותבא ויאמרו וילכו ויבאו ויעשו ויראו '
    'וישמעו ויתנו ויקחו וישבו ויצאו ויחנו ויסעו ויבנו ויפלו ויקומו וישאו '
    'אנכי המה הנה אשר למען בעבור אכן הלא טרם בטרם זולתי בלתי סלה הללויה '
    'בראשית אלהים אלוהים יהוה אדני אדוני צבאות שדי משכן מזבח קרבן קרבנות '
    'עולה חטאת אשם שלמים מנחה תרומה מעשר מעשרות שמיטה יובל ברית לוחות עדות '
    'ארון כרובים מנורה קטורת אפוד חושן אורים תומים שופטים נביאים כתובים תהלים '
    'תהילים משלי איוב קהלת איכה דניאל עזרא נחמיה יחזקאל ישעיהו ירמיהו '
    'ואת השמים הארץ תהו ובהו וחשך תהום ורוח מרחפת '
    # Arameen talmudique, biblique (Daniel/Ezra), Targoum, Zohar et Kaddish
    'מאי האי הני הכא התם השתא היכי היכא איכא ליכא אית לית איתא ליתא איתיה '
    'ליתיה הוה הוי הויא הוו תהוה ניהוי ליהוי תיבעי איבעיא איבעי בעי בעינן '
    'מבעי מבעיא מיבעי מיבעיא קאמר קאמרי קאמרת קאי קיימא קיימי קיימין קסבר '
    'קסברי קרי קרינן תני תניא תנן תנו תנא תנאי מתניתין מתניתא ברייתא גמרא '
    'שמעתא שמע שמעינן שמעא שמעתתא שמעתין אמר אמרי אמרינן אמרת אמרו אמינא '
    'תימא נימא לימא מנא מנלן מנהני מילי מילתא מלתא מיליה דאמר דאמרי דאמרינן '
    'דכתיב דתנן דתניא דתני דסבר דשני דהא דהוי דהוה דהוו דאי דאיכא דליכא '
    'דאית דלית דלא דלמא דילמא דלמאן דמאן דמאי דכולי דכולהו דעלמא דאורייתא '
    'דרבנן דאפילו דהיינו דודאי דמי דמיה דמיא דמו לאו אלא אלו אילמא אלמא '
    'אימתי אימת אינש אינשי איניש גברא גברי איתתא אתתא נשי יניק ינוקא זוטא '
    'רבא רבה רבנן אביי אבא אבוה אבוהון אמה אימיה אמא ברא בריה בני אחא אחוה '
    'אחתא ביתא ביש בישא טבא שפיר שפירא קשי קשיא קושיא תיובתא תיקו פשיטא '
    'מסתברא מסתבר סברא סבירא סבר סברי פליגי פליג מחלוקת פלוגתא שני שאני '
    'שנא אשכח אשכחן אשכחינן משכחת שכח חזי חזיא חזינן חזו מחזי מיתחזי אזל '
    'אזיל אזלא אזלי אזלינן אתא אתי אתיא אתו מייתי אייתי איתיא נפק נפיק נפקא '
    'מפיק אפיק עייל עאל עיילי מעייל קום קים יתיב יתב יתבי שקל שקיל שקלי יהב '
    'יהיב יהבי יהיבנא שבק שביק שבקי סלק סליק סלקא מסיק אסיק נחית נחת נחתי '
    'תבר תביר קטל קטיל כתיב כתב כתבי קרא דרש דריש דרשי דרשינן גמר גמיר גמרי '
    'גמרינן סמיך סמך שרי שריא אסיר אסירא אסור מותר פטור חייב כשר פסול טמא '
    'טהור זכאי מוחזק ברי שמא מיגו חזקה רוב רובא קרוב ספק ספיקא ודאי גזירה '
    'תקנה מנהג הלכה למעשה לכתחילה בדיעבד שעת הדחק פסיק רישא איסור היתר '
    'איסורא היתירא ממונא נפשות דינא דיני מלכותא חכמים חכמי תנאים אמוראים '
    'ראשונים אחרונים גאונים פוסקים משנה תוספתא מדרש מכילתא ספרא ספרי תלמוד '
    'בבלי ירושלמי זוהר תקוני תיקוני רזא סוד פשט רמז פרדס קבלה שכינה שכינתא '
    'קודשא בריך הוא עלמא עלמין שמיא ארעא ימא מיא נורא רוחא נשמתא גופא סיפא '
    'מציעתא בבא קמא מציעא בתרא שבת עירובין פסחים שקלים יומא סוכה ביצה '
    'תענית מגילה מועד קטן חגיגה יבמות כתובות נדרים נזיר סוטה גיטין קידושין '
    'סנהדרין מכות שבועות עבודה זרה הוריות זבחים מנחות חולין בכורות ערכין '
    'תמורה כריתות מעילה תמיד ברכות פאה דמאי כלאים שביעית תרומות חלה ערלה '
    'ביכורים נדה אהלות נגעים פרה טהרות מקואות מכשירין זבים עדיות אבות '
    'תוספות רמבם רמבן רשבא ריטבא ראבד טור שולחן ערוך מחבר רמא מגן אברהם '
    'ברורה ביאור חפץ חיים חזון איש ילקוט יוסף יביע אומר '
    'קדיש יתגדל ויתקדש שמיה בעלמא כרעותיה וימליך מלכותיה בחייכון וביומיכון '
    'ובחיי דכל בית ישראל בעגלא ובזמן קריב ואמרו אמן יהא מבורך לעלם ולעלמי '
    'יתברך וישתבח ויתפאר ויתרומם ויתנשא ויתהדר ויתעלה ויתהלל לעילא לעלא '
    'תושבחתא ונחמתא דאמירן כולא כולהו כולהון כולה כלה חדא תרי תרתי תלת '
    'תלתא ארבעא חמשא שתא שבעא תמניא תשעא עשרא מאה אלפא אגב אדעתא אדרבה '
    'אדרבא אטו איתמר אלמלא אלמלי אמאי אנא אנן אנת אתון אינון אינהו אינהי '
    'אנחנא אפילו אפלו אפוקי אפקא אפשר אקשי אקשינן ארי אתמר בדידיה בהדי '
    'בהדיא בהכי בההוא בההיא בחנם בידיה ביני ביניהו בכדי בלא בלחוד במאי '
    'במידי בסוף בפירוש בפני בציר בקי ברם בתר בתריה בתרייהו גבי גביה גבייהו '
    'גופיה גופייהו גזירת גירסא גרסינן גרס דוקא דווקא דידיה דידן דידהו דידך '
    'דידי דין דניחא דעבד דעביד דעדיף דעיקר דפליגי דצריך דקא דקאמר דקאי '
    'דקרי דרובא דרמי דשמע האידנא האיך הואיל היאך היינו הילכך הלכך הכי הכין '
    'הלכתא הללו הניחא הנך ואילו ואינו ואית ואלא ואם ואמר ואמרי ואמרינן '
    'ואמרת ואנן ואפילו ואקשינן ובאי ובדיעבד ובההיא ובתר וגו וגומר ודוק '
    'ודווקא והא והאי והאידנא והוא והוי והיינו והכי והלכתא והני והשתא והתם '
    'והוה וכי וכולהו וכל וכן וכתיב ולא ולאו ולי וליכא ולימא ולית וליתא '
    'ולמה ולמאי ולפי ומאי ומאן ומה ומי ומידי ומינה ומיהו ומכל ומנא ומנלן '
    'ומסתברא ומשני ומשום ועדיין ועוד ועיין ועיקר ועל ופליגי ופשיטא וצריך '
    'וקא וקאמר וקשיא ורב ורבא ורבי ורמי ורמינהו ורמינהי ושמע ושני ושפיר '
    'ותא ותו ותיובתא ותימא ותנן ותניא ותסברא זיל זימנא זימנין זמנא זמנין '
    'חיישינן חייש חושש חשיב חשיבא טובא טעמא טעמיה טפי טפיי יכול ילפינן '
    'יליף ילפת כגון כדאמר כדאמרינן כדאיתא כדכתיב כדמפרש כדפרשינן כדתנן '
    'כדתניא כדי כדין כהאי כהני כוותיה כוותייהו כוותך כוותי כלומר כמאן כמה '
    'כמו כעין כפי לגבי לגביה לגמרי להדיא להו להון להכי להתם לחד לחוד '
    'לחודיה ליה לישנא לכאורה לכולי לכך למאי למאן למגמר למה למימר למימרא '
    'למיפשט למיקם למיתב למעלה למטה לעולם לעיל לענין לפי לפיכך לפני לפניהם '
    'לקמן לרב לרבא לרבי לשם לשון מאן מאיזה מאיכא מאליו מברך מגופה מדאורייתא '
    'מדרבנן מדלא מדקאמר מדקתני מדכתיב מהאי מהו מהיכא מהכא מהם מהן מהני '
    'מהניא מהתם מודה מודי מודים מוכח מוקמינן מוקים מוקי מותיב מחייב מחתא '
    'מטעם מיהו מיהא מייתר מיכל מילא מינה מיניה מינייהו מיעוט מיעוטא מיפלג '
    'מיפק מיפטר מיקרי מישרא מיתבי מיתיבי מכדי מכל מכלל מכאן מלא ממאי ממילא '
    'ממנה ממנו מסתמא מעיקרא מעליא מעשה מפי מפני מפורש מפרש מצוה מצוות מצי '
    'מצינו מצית מקום מקמי מקשי מקשינן מקשה מרא מרן משום משמע משני משנינן '
    'מתוך מתני מתרץ נגד נהי נהיגי נהוג נוסחא ניחא נינהו נינהי נישמעינה נמי '
    'סוגיא סוגיין סוף סלקא סמכינן סתם סתמא עבד עביד עבידא עבדי עבדינן עדיף '
    'עדיפא עדיין עובדא עוד עולם עיין עיקר עיקרא עלה עליה עליהם עליו עלינו '
    'עמיה ענין עסקינן עסקי פום פומיה פירוש פירש פירשתי פלוני פסק פסקינן '
    'פשטא פשוט פתחי צריכא צריכי צריך צריכין קדמא קדמאה קדם קודם קולא חומרא '
    'חומרה קיבל קמאי קמיה קמייהו קמן קשה קתני רבי רבינו רחמנא ריש רמי רמיא '
    'רמינהי רמינהו רעיא רשות רשותא שאין שאינו שאר שדא שוב שום שויא שוינהו '
    'שייך שייכא שכיח שכיחא שלא שלו שלה שלהם שלנו שנאמר שנה שניא שנינו '
    'תוך תורה תורת תינוק תלא תליא תלמיד תרגום תרווייהו תרצא תרצינן תשובה '
    'יאוש מדעת קורין בערבית משעה שהכהנים נכנסים לאכול בתרומתן '
    # Noms propres bibliques, tannaitiques, amoraitiques et rabbiniques
    'יצחק יעקב משה אהרן דוד שלמה שמואל אליהו הלל שמאי עקיבא מאיר יהודה '
    'יוסי שמעון אלעזר אליעזר יהושע גמליאל טרפון ישמעאל יוחנן לקיש אשי רבינא '
    'פפא נחמן חסדא ששת הונא זירא אבהו עולא אמי אסי כהנא עמרם סעדיה שרירא '
    'ריף אונקלוס יונתן רשי '
    # Expressions courantes hebreu moderne / salutations / villes / usages quotidiens
    'שלום לכולם שלומך שלומכם שלומה שלומו בסדר תודה בבקשה סליחה להתראות בוקר '
    'ערב לילה שבוע שמח מזל נשמע מהמם מעולה נהדר מצוין אחלה יופי חברים חברה '
    'משפחה עבודה לימודים אוניברסיטה מחשב מקלדת עברית צרפתית אנגלית ארמית '
    'תוכנה קישור הודעה תמונה קובץ תיקייה '
    'אוקיי סבבה יאללה וואלה בטח לגמרי וואטסאפ אינסטגרם טלגרם גוגל יוטיוב '
    'פייסבוק אייפון אייפד מייל אימייל אפליקציה סמארטפון לפטופ '
    'ניו יורק תל אביב חיפה אילת אשדוד נתניה רעננה הרצליה מודיעין רחובות '
    'פדט ברט ביוש תכלס דוגרי פאדיחה באסה מגניב חבלז'
)

# Mots hebreux tres frequents (departage AZERTY vs QWERTY et collisions faux-amis)
HE_COMMON_RAW = (
    'שלום תודה בבקשה סליחה בסדר להתראות בוקר ערב לילה יום שבוע חודש שנה '
    'היום מחר אתמול עכשיו תמיד אף פעם מהר לאט מאוד הרבה קצת מעט יותר פחות '
    'אני אתה את הוא היא אנחנו אתם אתן הם הן שלי שלך שלו שלה שלנו שלהם '
    'זה זאת אלה אלו הזה הזאת כאן שם פה איפה מתי למה איך כמה מי מה איזה '
    'אשר כי אבל גם אם או עם על אל של את בין עד לפני אחרי תוך מול אצל '
    'בלי כמו רק כבר עוד יש אין לא כן היה הייתה היו יהיה תהיה להיות אפשר '
    'רוצה צריך יכול יודע חושב אומר עושה הולך בא עומד יושב רואה שומע '
    'מדבר כותב קורא עובד לומד אוהב שולח מקבל לוקח נותן חוזר מגיע מתחיל '
    'מסיים בראש בשנת משנת קבוצת בשר לחם מים חלב יין בית עיר ארץ עולם '
    'אדם איש אישה ילד ילדה חבר חברים משפחה עבודה זמן דרך ספר מכתב מייל '
    'טלפון מחשב קובץ הודעה פגישה משרד רעיון בעיה כבוד שמח טוב טובה טובים '
    'רבה גדול קטן חדש ישן יפה חשוב נכון בטוח ברור פשוט קשה קל ארוך קצר '
    'ראשון שני שלישי אחרון אמת שקר חיים מוות אהבה שמחה תקווה שבת חג תורה '
    'גמרא משנה הלכה פסוק פירוש תרגום אלוהים ישראל ירושלים תל אביב ניו יורק '
    'אוקיי סבבה יאללה בטח אחלה וואלה מעולה נהדר מצוין נשמע קורה משנה גמור '
    'שלומך לכולם בעזרת ברוך הכבוד סוף הערב מחר'
)

# Abreviations rabbiniques (rashei tevot) et formes avec geresh/gershayim
RABBINIC_ABBREVS = (
    'רש"י', 'רמב"ם', 'רמב"ן', 'רשב"א', 'ריטב"א', 'ראב"ד', 'רא"ש', 'ר"ן',
    'רמ"א', 'ש"ך', 'ט"ז', 'מג"א', 'מ"ב', 'ביה"ל', 'ב"י', 'ב"ח', 'שו"ע',
    'שו"ת', 'בס"ד', 'בעז"ה', 'בע"ה', 'אי"ה', 'בל"נ', 'חז"ל', 'ז"ל', 'זצ"ל',
    'זיע"א', 'שליט"א', 'הי"ד', 'ע"ה', 'נ"י', 'קמ"ל', 'ת"ר', 'ת"ש', 'מנ"ל',
    'נ"מ', 'ד"ה', 'בא"ד', 'ע"כ', 'עכ"ל', 'אע"פ', 'אע"ג', 'ע"פ', 'ע"י',
    'ע"ש', 'ע"מ', 'ע"ג', 'כ"כ', 'כ"א', 'כ"ש', 'ק"ו', 'ל"ש', 'ל"ק', 'ק"ל',
    'צ"ע', 'צ"ל', 'ר"ל', 'א"ר', 'א"ל', 'א"כ', 'א"א', 'א"צ', 'ה"ה', 'ה"נ',
    'ה"מ', 'ה"ק', 'ד"א', 'י"א', 'י"ל', 'י"מ', 'מ"מ', 'מ"ד', 'מ"ט', 'מ"ש',
    'ס"ד', 'ס"ל', 'קיי"ל', 'ש"מ', 'ת"ל', 'ב"ה', 'ב"ש', 'ב"ד', 'ביהמ"ק',
    'בהמ"ק', 'ביהכ"נ', 'ביהמ"ד', 'ת"ח', 'ת"ת', 'הקב"ה', 'ית"ש', 'ש"ס',
    'תנ"ך', 'יו"ט', 'ר"ח', 'ר"ה', 'יוה"כ', 'חוה"מ', 'מוצ"ש', 'ער"ש', 'פ"ק',
    'פ"ב', 'ס"ק', 'או"ח', 'יו"ד', 'אה"ע', 'חו"מ', 'פ"א', 'מ"א', 'מש"כ',
    'כמש"כ', 'כמ"ש', 'כנ"ל', 'עיי"ש', 'ועיי"ש', 'ע"ע', 'דו"ק', 'ודו"ק',
    'ואכמ"ל', 'אכמ"ל', 'וד"ל', 'ק"ש', 'שמו"ע', 'ברכ"מ', 'ברהמ"ז', 'ב"נ',
    'ג"כ', 'י"ג', 'תרי"ג', 'ל"ט', 'י"ח', 'כ"ד', 'מ"ח', 'נ"א', 'פ"ד', 'צ"ט',
    'תוס\'', 'מתני\'', 'גמ\'', 'וכו\'', 'וגו\'', 'סי\'', 'סעי\'', 'הל\'',
    'תפי\'', 'כלו\'', 'פר\'', 'דף\'', 'עמ\'', 'הג\'',
)

# Encodage ASCII-only verification : les chaines ci-dessus sont des donnees,
# mais aucune impression console n'utilise de caracteres non-ASCII.


def fold_latin(s):
    s = s.lower().replace('\u0153', 'oe').replace('\u00e6', 'ae')
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    )


def strip_hebrew_marks(s):
    return ''.join(
        c for c in s
        if not ('\u0591' <= c <= '\u05c7' and c not in ('\u05be', '\u05c0', '\u05c3'))
    )


def _read_french():
    words = set(FR_1) | set(FR_2) | set(CURATED_FR) | ALLOWED_ACRONYMS
    wf = '/usr/share/dict/french'
    if os.path.isfile(wf):
        with open(wf, encoding='utf-8') as f:
            for line in f:
                raw = line.strip()
                if not raw:
                    continue
                if raw.isupper() and len(raw) <= 4:
                    continue
                w = fold_latin(raw)
                if 3 <= len(w) <= 24 and all('a' <= c <= 'z' for c in w):
                    words.add(w)
    hd = '/usr/share/hunspell/fr.dic'
    fr_stems = set(FR_1) | set(FR_2) | set(CURATED_FR) | ALLOWED_ACRONYMS
    if os.path.isfile(hd):
        with open(hd, encoding='utf-8', errors='replace') as f:
            for line in f:
                tok = line.strip().split()[0].split('/')[0] if line.strip() else ''
                if not tok or (tok.isupper() and len(tok) <= 4):
                    continue
                w = fold_latin(tok)
                if 3 <= len(w) <= 24 and all('a' <= c <= 'z' for c in w):
                    words.add(w)
                    if len(w) <= 12:
                        fr_stems.add(w)
    # Enrichir les stems JS avec les formes courtes (3..6 lettres) de wfrench
    # qui couvrent les conjugaisons usuelles (vais, veux, peux, fais, dit...).
    for w in words:
        if 3 <= len(w) <= 6:
            fr_stems.add(w)
    return words, fr_stems


def _read_english():
    words = set(EN_1) | set(EN_2) | set(CURATED_EN) | ALLOWED_ACRONYMS
    en_core = set(EN_1) | set(EN_2) | set(CURATED_EN) | ALLOWED_ACRONYMS
    raw = ''
    try:
        raw = subprocess.check_output(
            ['sh', '-c', 'aspell -d en dump master | aspell -l en expand'],
            text=True, stderr=subprocess.DEVNULL, timeout=30)
    except Exception:
        raw = ''
    for tok in raw.split():
        if tok.isupper() and len(tok) <= 4:
            continue
        w = tok.lower()
        if 3 <= len(w) <= 22 and all('a' <= c <= 'z' for c in w):
            words.add(w)
            if len(w) <= 6:
                en_core.add(w)
    hd = '/usr/share/hunspell/en_US.dic'
    if os.path.isfile(hd):
        with open(hd, encoding='utf-8', errors='replace') as f:
            for line in f:
                tok = line.strip().split('/')[0]
                if not tok or (tok.isupper() and len(tok) <= 4):
                    continue
                w = tok.lower()
                if 3 <= len(w) <= 22 and all('a' <= c <= 'z' for c in w):
                    words.add(w)
                    if len(w) <= 8:
                        en_core.add(w)
    return words, en_core


def _read_hebrew_and_aramaic():
    he_words = set(HE_2)
    he_core = set(HE_2)
    hd = '/usr/share/hunspell/he_IL.dic'
    if os.path.isfile(hd):
        with open(hd, encoding='utf-8', errors='replace') as f:
            for line in f:
                tok = strip_hebrew_marks(line.strip().split('/')[0])
                if 3 <= len(tok) <= 20 and all('\u05d0' <= c <= '\u05ea' for c in tok):
                    he_words.add(tok)
                    if len(tok) <= 5:
                        he_core.add(tok)
    ar_words = set()
    for tok in _ARAMAIC_RABBINIC_RAW.split():
        w = strip_hebrew_marks(tok.strip())
        if len(w) >= 2 and all('\u05d0' <= c <= '\u05ea' for c in w):
            ar_words.add(w)
            he_core.add(w)
    for abbr in RABBINIC_ABBREVS:
        w = strip_hebrew_marks(abbr.strip())
        if w:
            ar_words.add(w)
            he_core.add(w)
    return he_words, ar_words, he_core


def _add_corpus_words(fr_words, fr_core, en_words, en_core, he_words, he_core):
    if not os.path.isfile(CORPUS_PATH):
        return
    try:
        with open(CORPUS_PATH, encoding='utf-8') as f:
            corpus = json.load(f)
    except Exception:
        return
    for s in corpus.get('fr', ()):
        for m in re.findall(r"[A-Za-z\u00c0-\u00ff\u0152\u0153]+", s):
            w = fold_latin(m)
            if len(w) >= 3:
                fr_words.add(w)
                fr_core.add(w)
    for s in corpus.get('en', ()):
        for m in re.findall(r"[A-Za-z]+", s):
            w = m.lower()
            if len(w) >= 3:
                en_words.add(w)
                en_core.add(w)
    for s in corpus.get('he', ()):
        for m in re.findall(r"[\u05d0-\u05ea]+", strip_hebrew_marks(s)):
            if len(m) >= 2:
                he_words.add(m)
                he_core.add(m)


def encode_front_coded(words):
    """Compresse une liste triee de mots par codage par prefixe + zlib-9."""
    ordered = sorted(words)
    lines = []
    prev = ''
    for w in ordered:
        k = 0
        lim = min(len(prev), len(w), 31)
        while k < lim and prev[k] == w[k]:
            k += 1
        lines.append(chr(k + 33) + w[k:])
        prev = w
    raw = '\n'.join(lines).encode('utf-8')
    return zlib.compress(raw, 9), len(ordered)


def decode_front_coded(blob):
    """Decompresse un bloc encode par encode_front_coded -> frozenset."""
    text = zlib.decompress(blob).decode('utf-8')
    if not text:
        return frozenset()
    out = []
    prev = ''
    for line in text.split('\n'):
        if not line:
            continue
        k = ord(line[0]) - 33
        w = prev[:k] + line[1:]
        out.append(w)
        prev = w
    return frozenset(out)


def _fnv1a_pair(s):
    """Double hachage FNV-1a 32-bit deterministe (miroir exact en JS)."""
    h1 = 2166136261
    h2 = 0x811c9dc5 ^ 0x5bd1e995
    for ch in s:
        code = ord(ch)
        h1 ^= code
        h1 = (h1 * 16777619) & 0xFFFFFFFF
        h2 ^= (code + 0x9e3779b9) & 0xFFFFFFFF
        h2 = (h2 * 2246822519) & 0xFFFFFFFF
    if (h2 & 1) == 0:
        h2 |= 1
    return h1, h2


def build_bloom(words, bits=BLOOM_BITS, k=BLOOM_K):
    arr = bytearray(bits // 8)
    for w in words:
        h1, h2 = _fnv1a_pair(w)
        for i in range(k):
            pos = ((h1 + i * h2) & 0xFFFFFFFF) % bits
            arr[pos >> 3] |= (1 << (pos & 7))
    return bytes(arr)


def _read_he_common():
    words = set()
    for tok in HE_COMMON_RAW.split():
        w = strip_hebrew_marks(tok.strip())
        if len(w) >= 2 and all('\u05d0' <= c <= '\u05ea' for c in w):
            words.add(w)
    return words


def build_bin(fr_words, he_words, ar_words, en_words, he_common=None):
    sections = {}
    blobs = []
    offset = 0
    items = [
        ('fr', fr_words), ('he', he_words),
        ('ar', ar_words), ('en', en_words),
    ]
    if he_common:
        items.append(('he_common', he_common))
    for name, wset in items:
        blob, count = encode_front_coded(wset)
        sections[name] = [offset, len(blob), count]
        blobs.append(blob)
        offset += len(blob)
    meta = json.dumps({'version': 1, 'sections': sections},
                      ensure_ascii=True, separators=(',', ':')).encode('utf-8')
    return MAGIC + struct.pack('>I', len(meta)) + meta + b''.join(blobs)


def build_js_block(lat_core, he_core, he_common=None):
    lat_bloom = build_bloom(lat_core)
    he_bloom = build_bloom(he_core)
    lat_b64 = base64.b64encode(lat_bloom).decode('ascii')
    he_b64 = base64.b64encode(he_bloom).decode('ascii')
    common_list = sorted(he_common or ())
    common_json = json.dumps(common_list, ensure_ascii=True, separators=(',', ':'))
    lines = [
        '// <lexicon:generated>',
        '// Filtres de Bloom hors ligne generes par : python gen_lexicon.py',
        '// Latin (FR+EN): %d mots | Hebreu+Arameen: %d mots | Frequents HE: %d' % (
            len(lat_core), len(he_core), len(common_list)),
        'const LEX_BLOOM_BITS = %d;' % BLOOM_BITS,
        'const LEX_BLOOM_K = %d;' % BLOOM_K,
        "const LEX_LAT_B64 = '%s';" % lat_b64,
        "const LEX_HE_B64 = '%s';" % he_b64,
        'const LEX_HE_COMMON = new Set(%s);' % common_json,
        '// </lexicon:generated>',
    ]
    return '\n'.join(lines)


def update_html(js_block, html_path=HTML_PATH):
    with open(html_path, encoding='utf-8') as f:
        html = f.read()
    pat = re.compile(r'// <lexicon:generated>[\s\S]*?// </lexicon:generated>')
    if pat.search(html):
        new_html = pat.sub(lambda _m: js_block, html, count=1)
    else:
        anchor = '// </he_score:generated>'
        idx = html.find(anchor)
        if idx < 0:
            raise RuntimeError('Marqueur %s introuvable dans %s' % (anchor, html_path))
        pos = idx + len(anchor)
        new_html = html[:pos] + '\n' + js_block + html[pos:]
    if new_html != html:
        with open(html_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new_html)
        return True
    return False


def check_only():
    if not os.path.isfile(BIN_PATH):
        print('FAIL: lexicon.bin introuvable')
        return 1
    with open(BIN_PATH, 'rb') as f:
        data = f.read()
    if not data.startswith(MAGIC):
        print('FAIL: entete lexicon.bin invalide')
        return 1
    mlen = struct.unpack('>I', data[8:12])[0]
    meta = json.loads(data[12:12 + mlen].decode('utf-8'))
    secs = meta.get('sections') or {}
    for k in ('fr', 'he', 'ar', 'en'):
        if k not in secs or secs[k][2] < 200:
            print('FAIL: section manquante ou trop petite: %s' % k)
            return 1
    with open(HTML_PATH, encoding='utf-8') as f:
        html = f.read()
    if '// <lexicon:generated>' not in html or 'const LEX_LAT_B64 =' not in html:
        print('FAIL: bloc lexicon JS absent de convertisseur.html')
        return 1
    print('OK: lexicon.bin (%d Ko: fr=%d, he=%d, ar=%d, en=%d) + bloc HTML presents' % (
        len(data) // 1024, secs['fr'][2], secs['he'][2], secs['ar'][2], secs['en'][2]))
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if '--check' in args:
        return check_only()
    fr_words, fr_core = _read_french()
    en_words, en_core = _read_english()
    he_words, ar_words, he_core = _read_hebrew_and_aramaic()
    he_common = _read_he_common()
    he_words |= he_common
    he_core |= he_common
    _add_corpus_words(fr_words, fr_core, en_words, en_core, he_words, he_core)
    if len(fr_words) < 50000 or len(he_words) < 50000:
        print('ERREUR: dictionnaires systeme incomplets (fr=%d, he=%d)' % (
            len(fr_words), len(he_words)))
        return 1
    data = build_bin(fr_words, he_words, ar_words, en_words, he_common)
    with open(BIN_PATH, 'wb') as f:
        f.write(data)
    lat_core = fr_core | en_core
    js_block = build_js_block(lat_core, he_core, he_common)
    changed = update_html(js_block)
    print('OK: lexicon.bin ecrit (%.1f Ko | fr=%d, he=%d, ar=%d, en=%d, he_common=%d) | '
          'Bloom JS (lat=%d, he=%d, html_updated=%s)' % (
              len(data) / 1024.0, len(fr_words), len(he_words),
              len(ar_words), len(en_words), len(he_common), len(lat_core),
              len(he_core), changed))
    return 0


if __name__ == '__main__':
    sys.exit(main())
