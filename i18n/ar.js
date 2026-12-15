/* Cairo Quran · Arabic strings.
   Every language is one file like this one: window.I18N.<code> = { ... }.
   Text that lives in index.html as markup (data-i18n="key") needs no entry here for Arabic: the page keeps the
   Arabic it was written with and uses it when switching back. This file holds the strings built by the script.
   To add a language, copy en.js to <code>.js, translate it, list the code in LANGS (index.html, <head>) and load the file.
   Anything missing in a language falls back to English, then Arabic. */
(function () {
  var D = window.I18N = window.I18N || {};
  D.ar = {
    name: 'العربية',                       // shown on the language button of the other languages
    langAria: 'تغيير اللغة',
    dir: 'rtl',
    numLocale: 'ar-EG', dateLocale: 'ar-EG', hijriLocale: 'ar-EG-u-ca-islamic-umalqura',
    title: 'Cairo Quran · قرآن وأذان وأذكار',
    description: 'Cairo Quran: إذاعة القرآن الكريم من القاهرة وإذاعات كبار القرّاء، مع مواقيت الصلاة وتنبيه بموعدها وأذكار الصباح والمساء.',

    prayer: { fajr: 'الفجر', sunrise: 'الشروق', dhuhr: 'الظهر', asr: 'العصر', maghrib: 'المغرب', isha: 'العشاء' },
    prayerOf: function (name) { return 'صلاة ' + name; },
    am: 'صباحًا', pm: 'مساءً',
    cityLabel: function (name) { return 'مواقيت الصلاة · ' + name; },
    countdown: function (name, hm) { return 'باقٍ على ' + name + ' ' + hm; },

    occasion: { arafah: 'يوم عرفة', eidAdha: 'عيد الأضحى', hijriNewYear: 'رأس السنة الهجرية', ashura: 'يوم عاشوراء' },
    daysWord: function (n, nf) {
      if (n === 1) return 'يوم واحد';
      if (n === 2) return 'يومان';
      if (n <= 10) return nf(n) + ' أيام';
      return nf(n) + ' يومًا';
    },
    ramadanDay: function (d) { return 'رمضان كريم 🌙 · اليوم ' + d + ' من رمضان'; },
    eidFitr: 'عيد فطر مبارك 🌙',
    arafahToday: 'يوم عرفة · خير الدعاء دعاء يوم عرفة',
    eidAdhaToday: 'عيد أضحى مبارك 🌙',
    newYearToday: 'كل عام وأنتم بخير · سنة هجرية مباركة',
    ashuraToday: 'يوم عاشوراء',
    nextOccasion: function (days, name) { return 'باقٍ ' + days + ' على ' + name + ' تقريبًا'; },
    rcdTomorrow: '🌙 رمضان غدًا إن شاء الله',
    rcdInTwo: '🌙 رمضان بعد يومين إن شاء الله',
    rcdUntil: '🌙 باقٍ على رمضان',
    rcdUnit: function (n) { return n <= 10 ? 'أيام' : 'يومًا'; },
    imsak: function (t) { return ' · الإمساك ' + t; },
    iftarIn: function (t) { return ' · الإفطار بعد ' + t; },

    pickerStation: 'ماذا تحب أن تسمع؟',
    autoGroup: 'تلقائي', autoCity: 'موقعي الحالي',
    pickerCity: 'اختر مدينتك',
    pickerCitySub: 'تُحدَّد مدينتك تلقائيًا من موقعك، ويمكنك اختيار غيرها',
    settings: 'الإعدادات',
    // side menu (website)
    alertsTitle: 'تنبيهات الصلاة على الهاتف', alertsOn: 'التنبيهات مفعّلة على هذا الهاتف، وتصل حتى والموقع مغلق. اضغط على التنبيه لسماع الأذان.',
    alertsIos: 'على آيفون: أضف الموقع إلى الشاشة الرئيسية أولًا (زر المشاركة ثم «إضافة إلى الشاشة الرئيسية»)، ثم فعّل التنبيهات من هناك.',
    alertsNo: 'هذا المتصفح لا يدعم التنبيهات. جرّب Chrome على أندرويد، أو Safari على آيفون بعد إضافة الموقع إلى الشاشة الرئيسية.',
    alertsBlocked: 'التنبيهات محظورة لهذا الموقع. اسمح بها من إعدادات المتصفح، ثم أعد المحاولة.',
    alertsAsk: 'لم يُسمح بالتنبيهات بعد. اختر «سماح» عند السؤال.', alertsFail: 'تعذّر التفعيل الآن. تأكد من الاتصال وحاول مرة أخرى.',
    menuTitle: 'القائمة', menuClose: 'إغلاق القائمة', menuShow: 'الظاهر على الشاشة', menuSaved: 'تُحفظ اختياراتك على هذا الجهاز',
    mSound: 'صوت الأذان', snd_chime: 'نغمة', snd_takbir: 'تكبير فقط', snd_makkah: 'الحرم المكي', snd_madinah: 'المسجد النبوي', snd_refaat: 'الشيخ محمد رفعت', snd_abdulbaset: 'الشيخ عبد الباسط', snd_tablawi: 'الشيخ الطبلاوي', snd_naqshbandi: 'الشيخ النقشبندي', snd_alafasy: 'الشيخ مشاري العفاسي',
    adhanTapPlay: 'اضغط لتشغيل الأذان',
    sCountry: 'تعريف البلد', ctyAbout: 'عن البلد', ctyCap: 'العاصمة', ctyPop: 'السكان', ctyLang: 'اللغة', ctyCur: 'العملة',
    ctyAboutN: function (s) { return 'نحو ' + s; },
    mCity: 'المدينة', mQibla: 'القبلة', mPhotos: 'مكتبة الصور', mAdhan: 'الأذان', mSleep: 'المؤقّت', mLang: 'اللغة',
    mOff: 'متوقف', mMinutes: function (n) { return n + ' دقيقة'; },
    mPause: 'إيقاف مؤقت', mPlay: 'تشغيل', menuHintTv: '▲ ▼ للتنقل · OK للاختيار · Back للإغلاق',
    sPrayers: 'مواقيت الصلاة', sWeather: 'الطقس', sHijri: 'التاريخ الهجري', sRamadan: 'عدّاد رمضان', sAdhkar: 'الأذكار', sCaption: 'نبذة الصورة',
    adhanItem: function (on) { return on ? 'تنبيه الصلاة: مفعّل ✓' : 'تنبيه الصلاة: متوقف'; },
    adhkarItem: function (on) { return on ? 'شريط الأذكار: ظاهر ✓' : 'شريط الأذكار: مخفي'; },
    sleepItem: function (n) { return n ? 'مؤقّت الإيقاف: ' + n + ' دقيقة ✓' : 'مؤقّت الإيقاف: متوقف'; },
    sleepLeft: function (s) { return 'يتوقف بعد ' + s; },
    sleepShort: 'المؤقت', sleepAria: 'مؤقت الإيقاف: كل ضغطة تنقل بين ١٥ و٣٠ و٦٠ و٩٠ دقيقة ثم الإلغاء',
    photosItem: function (name) { return 'صور الخلفية: ' + name; },
    pickerPhotos: 'صور البلدان',
    qiblaChip: 'القبلة',
    qiblaItem: 'اتجاه القبلة', qiblaTitle: 'اتجاه القبلة',
    qiblaFrom: function (name) { return 'من ' + name; },
    qiblaMine: 'من موقعك الحالي',
    qiblaDeg: function (deg, dir) { return deg + '° من الشمال · ' + dir; },
    qiblaDist: function (km) { return 'المسافة إلى الكعبة المشرفة نحو ' + km + ' كم'; },
    qiblaDirs: ['الشمال', 'الشمال الشرقي', 'الشرق', 'الجنوب الشرقي', 'الجنوب', 'الجنوب الغربي', 'الغرب', 'الشمال الغربي'],
    qiblaCardinal: ['ش', 'ق', 'ج', 'غ'],
    qiblaLive: 'تفعيل البوصلة', qiblaGps: 'حدّد موقعي بدقة', qiblaLocating: 'جارٍ تحديد موقعك…',
    qiblaTurn: 'ضع الهاتف أفقيًا، ثم استدر حتى يشير السهم إلى أعلى الشاشة.',
    qiblaOn: 'أنت الآن متجه إلى القبلة.',
    qiblaHint: 'ضع الهاتف أفقيًا، وابتعد عن المعادن. إن لم يتحرك القرص، فالزاوية محسوبة من الشمال الجغرافي.',
    qiblaStatic: 'الزاوية محسوبة من الشمال الجغرافي. وجّه علامة الشمال في القرص نحو الشمال لترى اتجاه القبلة.',
    qiblaNoSensor: 'لا يوفّر هذا الجهاز بوصلة، فاستعن بالزاوية المكتوبة من الشمال.',
    qiblaNoGps: 'تعذّر تحديد موقعك، فالاتجاه محسوب من المدينة المختارة.',
    photosDone: 'تم',
    nCountries: function (n, s) { return n === 2 ? 'بلدان مختاران' : n <= 10 ? s + ' بلدان مختارة' : s + ' بلدًا مختارًا'; },
    pickerPhotosSub: 'اختر بلدًا أو أكثر لتعرض الخلفية صور معالمها وحدها، أو عُد إلى كل البلدان',
    allGroup: 'الكل', allCountries: 'كل البلدان',
    countryItem: function (name, n) { return name + ' (' + n + ')'; },
    regions: { arab: 'العالم العربي', asia: 'آسيا', europe: 'أوروبا', africa: 'أفريقيا', americas: 'الأمريكتان', oceania: 'أوقيانوسيا' },
    langItem: function (nextName) { return 'اللغة: العربية · ' + nextName; },
    tvChipStation: '▲ تغيير المحطة', tvChipCity: '▼ تغيير المدينة',

    adhkarLabel: { morning: 'أذكار الصباح', evening: 'أذكار المساء', sleep: 'أذكار النوم' },
    counter: function (pass, reps, nf) { return nf(pass) + ' من ' + nf(reps); },

    st: {
      ready: 'جاهز للتشغيل', connecting: 'جارٍ الاتصال بالبث…', live: 'على الهواء مباشرة', loading: 'جارٍ التحميل…',
      paused: 'متوقف مؤقتًا', prayerTime: function (name) { return 'موعد صلاة ' + name; }
    },
    reconnect: function (code) { return 'انقطع البث، إعادة المحاولة…' + (code ? ' (' + code + ')' : ''); },
    appVersion: function (v) { return 'نسخة التطبيق ' + v; },
    mediaArtist: 'Cairo Quran · بث مباشر',
    playLabel: 'تشغيل', stopLabel: 'إيقاف', playAria: 'تشغيل البث', stopAria: 'إيقاف البث',
    gateHintTouch: 'اضغط زر التشغيل لبدء البث',
    gateResumeTouch: 'اضغط زر التشغيل لاستئناف البث', gateResumeTv: 'اضغط OK لاستئناف البث',
    adhanHintTv: 'اضغط OK للإخفاء', adhanHintWeb: 'اضغط في أي مكان للإخفاء',

    wx: { clear: 'صافٍ', partly: 'غائم جزئيًا', cloudy: 'غائم', fog: 'ضباب', drizzle: 'رذاذ', rain: 'أمطار', snow: 'ثلوج', storm: 'عاصفة رعدية' },
    shareText: 'Cairo Quran 📻 إذاعة القرآن الكريم وإذاعات كبار القرّاء، مع مواقيت الصلاة لمدينتك وتنبيه بموعدها وأذكار الصباح والمساء.',
    copied: 'تم النسخ ✓', copyManual: 'انسخه يدويًا', copyLink: 'نسخ الرابط', contactCopied: 'تم ✓', contactCopy: 'نسخ',
    appAdded: 'تمت الإضافة ✓ هتلاقي Cairo Quran على الشاشة الرئيسية.',
    updCodeHint: function (alt, code) { return (alt ? 'أو ' : 'للتحديث: ') + 'افتح تطبيق Downloader واكتب <span class="code">' + code + '</span>'; },
    updDownloading: function (pct) { return 'جارٍ تحميل التحديث… ' + pct + '٪'; },
    updDownloadingNoPct: 'جارٍ تحميل التحديث…',
    updDone: 'اكتمل التحميل، جارٍ فتح شاشة التثبيت…',
    updPermission: 'مرة واحدة فقط: فعّل السماح لهذا التطبيق بالتثبيت، ثم اضغط رجوع',
    updInstall: 'اضغط «تثبيت» في الشاشة التالية',
    updFailed: function (hint) { return 'تعذّر التحديث الآن. حاول مرة أخرى، ' + hint; },
    updInstallBtn: 'تثبيت', updNotDone: 'لم يكتمل التثبيت بعد. اضغط «تثبيت» لفتح شاشة التثبيت مرة أخرى',
    updRetry: 'حاول مرة أخرى',

    photoCredit: function (by, lic) { return 'صورة: ' + (by ? by + ' · ' : '') + lic + ' · ويكيميديا كومنز'; },
    licenses: { PD: 'ملكية عامة' },
    digits: true                              // show the facts under photos with Arabic-Indic digits
  };
})();
