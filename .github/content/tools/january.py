# Writes .github/content/2027-01-11/reels.json: 14 main reels (07:00 and 21:00) and 7 Instagram trial reels (19:30).
# No verse text is typed here: the caption uses {{verse}}/{{ref}}, and the YouTube title takes a slice of the verse's
# words from the quran.com API. Backgrounds are CC0/public-domain Commons files, checked by eye.
import datetime as dt, json, os, re, urllib.request
W = '2027-01-11'
IMG = 'https://upload.wikimedia.org/wikipedia/commons/'
BAS = IMG + 'b/b9/Abdul_Basit_Abd_us-Samad_in_South_Africa_in_1966_%283%29_%28cropped%29.jpg'
# key: name, recitation, label, expect, tag, photo, slug
R = {
    'basj': ('عبد الباسط عبد الصمد', 1, 'مجوّد', ['bas', 'mujawwad'], 'عبد_الباسط_عبد_الصمد', BAS, 'abdulbasit'),
    'bas': ('عبد الباسط عبد الصمد', 2, 'مرتّل', ['bas', 'murattal'], 'عبد_الباسط_عبد_الصمد', BAS, 'abdulbasit'),
    'hus': ('محمود خليل الحصري', 6, 'مرتّل', ['husar', 'murattal'], 'الحصري', IMG + '7/70/Hussary.jpg', 'husary'),
    'min': ('محمد صديق المنشاوي', 9, 'مرتّل', ['minshaw', 'murattal'], 'المنشاوي', IMG + 'e/ee/Elminshwey.jpg', 'minshawi'),
    'afs': ('مشاري راشد العفاسي', 7, 'مرتّل', ['afasy'], 'العفاسي',
            IMG + '2/24/%D0%9C%D0%B8%D1%88%D0%B0%D1%80%D0%B8_%D0%A0%D0%B0%D1%88%D0%B8%D0%B4.jpg', 'alafasy'),
}
SURAH = {2: 'البقرة', 3: 'آل عمران', 6: 'الأنعام', 7: 'الأعراف', 14: 'إبراهيم', 17: 'الإسراء', 18: 'الكهف', 20: 'طه',
         21: 'الأنبياء', 26: 'الشعراء', 27: 'النمل', 35: 'فاطر', 39: 'الزمر', 42: 'الشورى', 50: 'ق', 59: 'الحشر',
         108: 'الكوثر', 114: 'الناس'}
M, T, D, Q, F, Z = 'آية الصباح', 'آية وتدبّر', 'دعاء من القرآن', 'قارئ الأسبوع', 'جمعة مباركة', 'من أذكار المساء'
# style, reciter, chapter, first ayah, last ayah, title words [from, to), series, hook, note, question, English line, background
P = [
    ('modern', 'hus', 39, 53, 53, (6, 11), M, 'لمن أثقلته *ذنوبه*', 'باب التوبة مفتوح لكل من رجع إلى الله.',
     'ما أول خطوة في رجوعك إلى الله اليوم؟', "Never lose hope in Allah's mercy.", 'Sunrise May Radès.jpg'),
    ('night', 'afs', 20, 25, 28, (1, 8), D, 'قبل *موقف* تخشاه', 'دعاء موسى عليه السلام حين أرسله الله إلى فرعون.',
     'ما الأمر الذي تسأل الله أن ييسّره لك؟', 'The prayer of Moses: ease my task for me.', 'Alhambra at dusk.jpg'),
    ('modern', 'basj', 108, 1, 3, (0, 3), Q, 'تذكّر *عطاء الله* لك', 'أقصر سورة في القرآن، وفيها بشارة للنبي ﷺ بالكوثر.',
     'ما العطاء الذي تحمد الله عليه الليلة؟', 'Al-Kawthar, recited by Abdul Basit in mujawwad style.', 'Blue Mosque in the northern Afghan city in 2012.jpg'),
    ('modern', 'min', 50, 16, 16, (8, 14), M, 'لست *وحدك* هذا الصباح', 'يعلم الله ما تحدّثك به نفسك، فلا يخفى عليه شيء من أمرك.',
     'ما الذي يتغيّر في يومك حين تستشعر قرب الله؟', 'Allah is closer to you than you think.', 'Wadi rum desert.jpg'),
    ('night', 'hus', 21, 83, 83, (4, 10), D, 'لمن طال به *البلاء*', 'نداء أيوب عليه السلام، فاستجاب الله له وكشف ما به من ضرّ.',
     'ما الدعاء الذي تلجأ إليه في المرض؟', 'The prayer of Job in his hardship.', 'Minaret of Juma Mosque (Khiva).jpg'),
    ('night', 'afs', 2, 255, 255, (0, 7), Z, 'نم في *حفظ الله*', 'آية الكرسي أعظم آية في كتاب الله، ومن قرأها حين يأوي إلى فراشه لم يزل عليه من الله حافظ.',
     'هل تقرأ آية الكرسي قبل نومك؟', 'Ayat al-Kursi, the greatest verse in the Quran.', 'Minaret mosque of Paris.jpg'),
    ('modern', 'hus', 14, 7, 7, (3, 6), M, 'ابدأ يومك بـ*الشكر*', 'وعد الله الشاكرين بالمزيد من فضله.',
     'ما النعمة التي تشكر الله عليها اليوم؟', 'Gratitude brings more. What are you grateful for today?', 'Rangamati Shuvolong Waterfall natural Bangladesh.jpg'),
    ('night', 'min', 7, 23, 23, (1, 4), D, 'حين *تزلّ* وتريد الرجوع', 'دعاء آدم وحواء عليهما السلام، فتاب الله عليهما.',
     'ما الدعاء الذي تستغفر الله به؟', 'The prayer of Adam and Eve: forgive us and have mercy on us.', 'Matterhorn sunset 2016 (Unsplash).jpg'),
    ('night', 'afs', 17, 82, 82, (0, 7), T, 'لقلبٍ يبحث عن *الشفاء*', 'القرآن شفاء لما في القلوب، ورحمة لمن آمن به وعمل بما فيه.',
     'ما السورة التي يطمئن بها قلبك؟', 'The Quran: a healing and a mercy for the believers.', 'Kalan Minaret 04.jpg'),
    ('modern', 'min', 18, 46, 46, (5, 10), M, 'ما الذي *يبقى* لك؟', 'المال والبنون زينة تزول، والأعمال الصالحة يبقى ثوابها عند الله.',
     'ما العمل الصالح الذي تبدأ به يومك؟', 'Wealth fades. Good deeds remain.', 'Fairy Chimneys, Cappadocia region, Turkey.jpg'),
    ('night', 'bas', 14, 40, 40, (0, 6), D, 'لمن يرجو *صلاح* أبنائه', 'دعاء إبراهيم عليه السلام لنفسه ولذريته بإقامة الصلاة.',
     'ما الدعاء الذي تدعو به لأبنائك؟', 'The prayer of Abraham for his children.', 'Sunset in Ladthlaboh, Jowai , Meghalaya India.jpg'),
    ('night', 'afs', 114, 1, 6, (0, 4), Z, 'حين تكثر *الوساوس* ليلًا', 'كان النبي ﷺ يقرأ الإخلاص والمعوّذتين كل ليلة حين يأوي إلى فراشه.',
     'ما الأذكار التي تختم بها يومك؟', 'An-Nas, a nightly protection.', 'Crescent moon 2025.jpg'),
    ('modern', 'bas', 18, 109, 109, (1, 7), F, 'جمعة مع *سورة الكهف*', 'علم الله وكلامه لا نفاد لهما، ولو كان البحر حبرًا.',
     'هل قرأت سورة الكهف اليوم؟', "If the sea were ink, it would run out before the words of my Lord.", 'Ocean waves rippling (Unsplash).jpg'),
    ('night', 'afs', 3, 173, 173, (13, 17), T, 'حين *يخوّفك* الناس', 'قالها إبراهيم عليه السلام حين أُلقي في النار، وقالها محمد ﷺ وأصحابه.',
     'متى كانت هذه الكلمة سندًا لك؟', 'Allah is enough for us.', 'Juan Griego Sunset.jpg'),
    ('night', 'hus', 2, 285, 285, (21, 25), F, 'اختم جمعتك بـ*الإيمان*', 'أولى الآيتين من آخر سورة البقرة، ومن قرأهما في ليلة كفتاه.',
     'ما الآيات التي تقرؤها كل ليلة؟', 'We hear and we obey. Grant us Your forgiveness, our Lord.', 'Full moon in Sagittarius.jpg'),
    ('modern', 'afs', 35, 34, 34, (1, 7), M, 'سيأتي يوم يزول فيه *الحزن*', 'هذا قول أهل الجنة حين يدخلونها، فلا حزن بعدها.',
     'ما الحزن الذي تحمد الله على زواله؟', 'What the people of Paradise say: all sorrow is gone.', 'Sunrise in Jammu.jpg'),
    ('night', 'bas', 27, 62, 62, (0, 7), T, 'حين تنقطع بك *الأسباب*', 'لا يجيب المضطرّ ولا يكشف السوء إلا الله.',
     'متى دعوت الله مضطرًّا ففرّج عنك؟', 'Who answers the desperate when they call upon Him?', 'Waxing half moon over Brofjorden 1.jpg'),
    ('night', 'bas', 26, 78, 80, (8, 12), T, 'لكل *مريض* ينتظر العافية', 'قالها إبراهيم عليه السلام: الهداية والرزق والشفاء من الله وحده.',
     'لمن تدعو بالشفاء الليلة؟', 'When I am ill, it is He who heals me.', 'Dune footprints at Great Sand Dunes National Park.jpg'),
    ('modern', 'hus', 6, 162, 162, (1, 9), M, 'اجعل يومك *لله*', 'العبادة والحياة والموت لله وحده، فتصير الأعمال كلها طاعة بالنية.',
     'ما العمل الذي تنويه لله اليوم؟', 'My prayer, my life and my death are for Allah.', 'The Caucasus Mountains, Georgia - CaucasusMts7990.jpg'),
    ('modern', 'afs', 42, 28, 28, (1, 8), T, 'لمن أوشك أن *ييأس*', 'ينزل الله الغيث بعد انقطاع الرجاء، وينشر رحمته.',
     'ما الفرج الذي جاءك بعد طول انتظار؟', 'He sends down the rain after they have lost hope.', 'Rain over Grand Canyon.jpg'),
    ('night', 'min', 59, 10, 10, (5, 12), D, 'دعاء لمن *سبقونا*', 'دعاء بالمغفرة لمن سبقنا بالإيمان، وبسلامة القلب للمؤمنين.',
     'لمن تدعو بالمغفرة الليلة؟', 'Our Lord, forgive us and those who came before us in faith.', 'Moving stars above Fryeburg (Unsplash).jpg'),
]
AR = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'الجمعة', 'السبت', 'الأحد']
SLOT = [('am', '07:00', '7:00 صباحًا'), ('trial', '19:30', '7:30 مساءً'), ('pm', '21:00', '9:00 مساءً')]


def words(ch, a, b):
    out = []
    for v in range(a, b + 1):
        u = f'https://api.quran.com/api/v4/verses/by_key/{ch}:{v}?words=true&word_fields=text_imlaei'
        q = urllib.request.Request(u, headers={'User-Agent': 'CairoQuran-Reels/1.0 (https://cairoquran.com)'})
        out += [w['text_imlaei'] for w in json.load(urllib.request.urlopen(q))['verse']['words'] if w['char_type_name'] == 'word']
    return [re.sub(r'[\u064B-\u065F\u0670\u06D6-\u06ED\s]+$', '', re.sub(r'[\u064B-\u065F\u0670\u06D6-\u06ED]', '', w)).strip() for w in out]


out = []
for n, (style, rk, ch, a, b, (i, j), series, hook, note, q, en, bg) in enumerate(P):
    slot, hh, htxt = SLOT[n % 3]
    d = dt.date.fromisoformat(W) + dt.timedelta(days=n // 3)
    name, rid, label, expect, rtag, photo, slug = R[rk]
    s = SURAH[ch]
    part = ' '.join(words(ch, a, b)[i:j])
    tags = [series.replace(' ', '_'), 'سورة_' + s.replace(' ', '_'), rtag, 'قرآن_كريم', 'CairoQuran']
    x = dict(id=f'{n + 1}-{slot}-{slug}-{ch}-{a}', at=f'{d}T{hh}:00+03:00', when=f'{AR[d.weekday()]} {d.day} يناير · {htxt}',
             type='reel', platforms=['instagram'] if slot == 'trial' else ['facebook', 'instagram', 'youtube'], style=style,
             series=series, reciter=name, label=label, recitation=rid, expect=expect,
             verses=[f'{ch}:{v}' for v in range(a, b + 1)], surah='سورة ' + s, photo=photo,
             title=f'﴿{part}﴾ | {series} | Cairo Quran',
             caption='{{verse}}\n\n{{ref}}\nبصوت الشيخ ' + name + f'\n\n{note}\n\n{q}\n{en}\n\n' + ' '.join('#' + t for t in tags),
             hook=hook, question=q, background='file:' + bg)
    if slot == 'trial':
        x['trial'] = True
    out.append(x)
os.makedirs(f'.github/content/{W}', exist_ok=True)
json.dump(out, open(f'.github/content/{W}/reels.json', 'w'), ensure_ascii=False, indent=2)
assert len({x['background'] for x in out}) == 21 == len({x['hook'] for x in out})
for x in out:
    print(x['id'], x['title'], '|', x['background'])
