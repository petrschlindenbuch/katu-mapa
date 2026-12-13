"""Nastavení mapy zájezdů: destinace na mapě, přiřazení zájezdů podle názvu, „připravujeme“.
Upravuje se ručně (nebo Claude), skript tools/update_data.py ho jen čte."""

FIRST_DAY = '2027-01-01'  # na mapě jsou termíny začínající od tohoto dne

# klíč: popisek, region (eu / svet), souřadnice (lon, lat), ISO kódy zemí k vybarvení, krátký popis pod názvem
DEST = {  # klíč: popisek, region, souřadnice (lon, lat), ISO numeric zemí k vybarvení, krátký popis
 'island':   ('Island', 'eu', (-18.6, 64.9), ['352'], 'Ledovce, sopky a vodopády na hranici polárního kruhu'),
 'lofoty':   ('Lofoty a Vesterály', 'eu', (14.2, 68.4), ['578'], 'Turistika za polárním kruhem, kde v létě slunce nezapadá'),
 'skotsko':  ('Skotsko', 'eu', (-5.4, 57.1), ['826'], 'Vysočina, ostrov Skye a slavná West Highland Way'),
 'madeira':  ('Madeira', 'eu', (-16.95, 32.75), ['620'], 'Turistika ostrovem věčného jara po levádách'),
 'azory':    ('Azorské ostrovy', 'eu', (-27.5, 38.4), ['620'], 'Zelené sopečné ostrovy uprostřed Atlantiku'),
 'rota':     ('Rota Vicentina', 'eu', (-8.8, 37.5), ['620'], 'Pěšky po útesech divokého jihu Portugalska'),
 'menorca':  ('Menorca', 'eu', (4.1, 39.95), ['724'], 'Turistika po pobřežní stezce Camí de Cavalls a koupání'),
 'korfu':    ('Korfu', 'eu', (19.85, 39.6), ['300'], 'Olivové háje a zátoky Jónského moře'),
 'sicilie':  ('Sicílie', 'eu', (14.2, 37.6), ['380'], 'Sopka Etna, antické památky a koupání'),
 'kypr':     ('Kypr', 'eu', (33.0, 34.95), ['196'], 'Pohoří Troodos, památky a teplé moře i v říjnu'),
 'gruzie':   ('Gruzie', 'svet', (42.6, 43.0), ['268'], 'Svanetie pod Kavkazem a Černé moře, jezdíme tam už 10 let'),
 'kapverdy': ('Kapverdy', 'svet', (-24.0, 16.0), ['132'], 'Sopečné ostrovy, horské stezky a kreolská pohoda'),
 'indie':    ('Indie', 'svet', (75.0, 13.0), ['356'], 'Bombaj, Kerala a Goa – procházky, relax a poznávání'),
 'nepal':    ('Nepál', 'svet', (84.3, 28.4), ['524'], 'Treky pod osmitisícovkami Himálaje'),
 'vietnam':  ('Vietnam', 'svet', (106.5, 16.5), ['704'], 'Rýžová pole, zátoka Ha Long a vietnamská kuchyně'),
 'nz':       ('Nový Zéland', 'svet', (172.0, -41.8), ['554'], 'Fjordy, sopky a ledovce na konci světa'),
 'dominikana': ('Dominikánská republika', 'svet', (-70.3, 18.8), ['214'], 'Poznávání, lehká turistika a karibské pláže'),
 'karibik':  ('Karibik', 'svet', (-61.3, 15.5), ['212'], 'Guadeloupe, Dominika a Martinik – deštné pralesy a sopky'),
 'usa':      ('USA', 'svet', (-111.0, 40.0), ['840'], 'Grand Canyon, Yellowstone a parky divokého západu'),
 'havaj':    ('Havajské ostrovy', 'svet', (-157.5, 20.6), [], 'Čtyři ostrovy, sopky a kaňony v Tichém oceánu'),
 'kanada':   ('Kanada', 'svet', (-116.5, 51.8), ['124'], 'Turistika v národních parcích Skalistých hor'),
 'reunion':  ('Réunion a Mauricius', 'svet', (55.5, -21.0), ['480'], 'Sopečné kaldery a tropické pobřeží v Indickém oceánu'),
 'brazilie': ('Brazílie', 'svet', (-46.0, -24.0), ['076'], 'Rio de Janeiro a vodopády Iguaçu'),
 'patagonie': ('Patagonie', 'svet', (-71.0, -49.5), ['032'], 'Fitz Roy, Torres del Paine a Ohňová země'),
 'kostarika': ('Kostarika a Panama', 'svet', (-82.0, 9.5), ['188', '591'], 'Národní parky, pralesy, rafting a dvě moře'),
 'oman':     ('Omán', 'svet', (57.5, 21.5), ['512'], 'Pevnosti, horské kaňony a wádí, poušť a k tomu Dubaj'),
 'jordansko': ('Jordánsko', 'svet', (36.0, 30.8), ['400'], ''),
 'andalusie': ('Andalusie', 'eu', (-4.5, 37.0), ['724'], ''),
 'albanie':  ('Albánie', 'eu', (20.0, 41.2), ['008'], ''),
 'mallorca': ('Mallorca', 'eu', (2.95, 39.62), ['724'], ''),
 'kanary':   ('Kanárské ostrovy', 'eu', (-15.6, 28.3), ['724'], ''),
 'kreta':    ('Kréta', 'eu', (24.9, 35.25), ['300'], ''),
}

# přiřazení zájezdu k destinaci podle části názvu (malými písmeny), první shoda vyhrává
DEST_MATCH = [
    ('island', ['island']), ('lofoty', ['lofoty']), ('skotsko', ['skye', 'west highland', 'skotsk']), ('madeira', ['madeira']),
    ('azory', ['azor']), ('rota', ['rota vicentina']), ('menorca', ['menorca']), ('mallorca', ['mallorc', 'malork']),
    ('kanary', ['kanár', 'tenerif', 'la palma', 'gran canaria']), ('kreta', ['krét']), ('korfu', ['korfu']), ('sicilie', ['sicíl']),
    ('kypr', ['kypr']), ('andalusie', ['andalus']), ('albanie', ['albán']), ('gruzie', ['gruzie']), ('kapverdy', ['kapverd']),
    ('indie', ['indie']), ('nepal', ['nepál']), ('vietnam', ['vietnam']), ('nz', ['zéland']), ('dominikana', ['dominikán']),
    ('karibik', ['karibik']), ('havaj', ['havaj']), ('usa', ['usa']), ('kanada', ['kanada']), ('reunion', ['réunion']),
    ('brazilie', ['rio de']), ('patagonie', ['patagon']), ('kostarika', ['kostarik']), ('oman', ['omán']), ('jordansko', ['jordán']),
]

# „připravujeme“: destinace, název, orientační doba, část názvu zájezdu – jakmile je takový zájezd na webu, položka se skryje sama
PLAN = [
    ('island', 'Zimní Island za polární září', '', 'polární zář'),
    ('oman', 'Omán', '', 'omán'),
    ('jordansko', 'Jordánsko', '', 'jordán'),
    ('andalusie', 'Andalusie', '', 'andalus'),
    ('mallorca', 'Mallorca', '', 'mallorc'),
    ('kanary', 'Kanárské ostrovy', '', 'kanár'),
    ('kreta', 'Kréta', '', 'krét'),
    ('albanie', 'Albánie – turistika balkánským skvostem', 'červen 2027', 'albán'),
]

# krátký popis jednotlivého zájezdu (klíč = začátek názvu); uživatel 1. 12. 2026 zvolil bez popisů zájezdů
TRIP_POPIS = {}

# zájezdy, které na veřejné mapě nechceme (uzavřené skupiny); klíč = IDzajezdu z XML exportu
VYNECHAT = {
    '434',  # Irsko 21.–30. 5. 2027 – uzavřená skupina Ivy Nyklové (uživatel 13. 12. 2026)
}
