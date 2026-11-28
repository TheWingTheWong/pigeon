import type {
  BuildingPart,
  HazardKey,
  Lift,
  MedicalKey,
  Mobility,
  NeedKey,
  SenderLang,
  SparseLevel,
  Urgency,
} from "@pigeon/codec";

export const RENDER_LANGS = ["de", "en", "uk", "tr", "ar"] as const;
export type RenderLang = (typeof RENDER_LANGS)[number];

export interface LangTemplate {
  code: RenderLang;
  nativeName: string;
  shortLabel: string;
  dir: "ltr" | "rtl";
  crcErrorTitle: string;
  crcErrorHint: string;
  ui: {
    urgencyPrefix: string;
    confirmed: string;
    unconfirmed: string;
    didntFitAlert: string;
    callbackAvailable: string;
    ackRequested: string;
    lowConfidence: string;
    sections: {
      medical: string;
      hazards: string;
      needs: string;
      location: string;
      confirmedAbsent: string;
    };
    peopleLabel: string;
    peopleFormat: (n: number) => string;
    floorLabel: string;
    floorBasement: string;
    floorGround: string;
    floorNumber: (n: number) => string;
    ukrainianFloorNote: string;
    mobilityLabel: string;
    buildingPartLabel: string;
    liftLabel: string;
    senderLangLabel: string;
    noTime: string;
    noGps: string;
    notSaid: string;
  };
  urgency: Record<Urgency, { title: string; subtitle: string }>;
  levelTag: Record<SparseLevel, string>;
  medical: Record<MedicalKey, Record<SparseLevel, string>>;
  medicalShort: Record<MedicalKey, string>;
  hazards: Record<HazardKey, Record<SparseLevel, string>>;
  hazardsShort: Record<HazardKey, string>;
  needs: Record<NeedKey, Record<SparseLevel, string>>;
  needsShort: Record<NeedKey, string>;
  mobility: Record<Mobility, string>;
  buildingPart: Record<BuildingPart, string>;
  lift: Record<Lift, string>;
  senderLangNames: Record<SenderLang, string>;
}

export const TEMPLATES: Record<RenderLang, LangTemplate> = {
  de: {
    code: "de",
    nativeName: "Deutsch",
    shortLabel: "DE",
    dir: "ltr",
    crcErrorTitle: "Prüfsumme falsch. Nicht verwenden.",
    crcErrorHint: "Mindestens ein Zeichen wurde beschädigt. Bitte erneut scannen oder anfordern.",
    ui: {
      urgencyPrefix: "Dringlichkeit",
      confirmed: "Vom Absender bestätigt",
      unconfirmed: "Noch nicht bestätigt",
      didntFitAlert: "Weitere wichtige Angaben passten nicht ins Schema — Rückfrage erforderlich.",
      callbackAvailable: "Rückkanal verfügbar",
      ackRequested: "Empfangsbestätigung gewünscht",
      lowConfidence: "Geringe Erkennungssicherheit — prüfen",
      sections: {
        medical: "Medizinische Lage",
        hazards: "Gefahren vor Ort",
        needs: "Bedarf",
        location: "Zugang & Haushalt",
        confirmedAbsent: "Ausdrücklich verneint",
      },
      peopleLabel: "Personen",
      peopleFormat: (n) => (n >= 15 ? "15 oder mehr Personen" : n === 1 ? "1 Person" : `${n} Personen`),
      floorLabel: "Stockwerk",
      floorBasement: "Keller (-1)",
      floorGround: "Erdgeschoss (0)",
      floorNumber: (n) => `${n}. Stock`,
      ukrainianFloorNote: "(ukr. Zählung: EG = 1)",
      mobilityLabel: "Mobilität",
      buildingPartLabel: "Gebäudeteil",
      liftLabel: "Aufzug",
      senderLangLabel: "Sprache Absender",
      noTime: "Zeit unbekannt",
      noGps: "GPS unbekannt",
      notSaid: "nicht angegeben",
    },
    urgency: {
      0: { title: "Statusmeldung / Information", subtitle: "Keine akute Gefahr gemeldet" },
      1: { title: "Heute unterstützen", subtitle: "Bedarf ohne akute Lebensgefahr" },
      2: { title: "Innerhalb weniger Stunden", subtitle: "Zeitkritische Lage oder schutzbedürftige Person" },
      3: { title: "Sofort / Lebensgefahr", subtitle: "Akuter medizinischer oder Gefahren-Notfall" },
    },
    levelTag: { no: "Nein", yes: "Ja", critical: "Kritisch" },
    medical: {
      insulin: {
        no: "Kein Insulinbedarf gemeldet",
        yes: "Insulinpflichtige Person (Vorrat vorhanden)",
        critical: "Insulinvorrat laut Meldung aufgebraucht",
      },
      dialysis: {
        no: "Keine Dialysepflicht",
        yes: "Dialysepflichtige Person",
        critical: "Dialyse dringend überfällig / gefährdet",
      },
      oxygen: {
        no: "Kein Sauerstoffbedarf",
        yes: "Sauerstofftherapie erforderlich",
        critical: "Sauerstoffversorgung laut Meldung kritisch knapp",
      },
      powered_device: {
        no: "Kein stromabhängiges Medizingerät",
        yes: "Stromabhängiges Medizingerät im Haushalt",
        critical: "Stromabhängiges Medizingerät droht auszufallen",
      },
      cardiac: {
        no: "Keine Herzbeschwerden gemeldet",
        yes: "Bekannte Herzerkrankung / Beschwerden",
        critical: "Akute Herzbeschwerden / Brustschmerz gemeldet",
      },
      breathing: {
        no: "Atmung unauffällig",
        yes: "Atembeschwerden gemeldet",
        critical: "Schwere Atemnot gemeldet",
      },
      unconscious: {
        no: "Person bei Bewusstsein",
        yes: "Bewusstsein eingetrübt",
        critical: "Person laut Meldung bewusstlos",
      },
      bleeding: {
        no: "Keine Blutung gemeldet",
        yes: "Blutung / Verletzung gemeldet",
        critical: "Starke Blutung gemeldet",
      },
      fracture: {
        no: "Kein Knochenbruch gemeldet",
        yes: "Verdacht auf Knochenbruch",
        critical: "Schwerer Bruch / offene Fraktur gemeldet",
      },
      burns: {
        no: "Keine Verbrennungen gemeldet",
        yes: "Verbrennungen gemeldet",
        critical: "Schwere Verbrennungen gemeldet",
      },
      hypothermia: {
        no: "Keine Anzeichen von Unterkühlung",
        yes: "Anzeichen von Unterkühlung gemeldet",
        critical: "Schwere Unterkühlung gemeldet",
      },
      pregnancy: {
        no: "Keine Schwangerschaft",
        yes: "Schwangere Person im Haushalt",
        critical: "Akute Schwangerschaftskomplikation / Wehen",
      },
      infant: {
        no: "Kein Säugling im Haushalt",
        yes: "Säugling im Haushalt",
        critical: "Säugling in akuter Gefahr",
      },
      elderly_frail: {
        no: "Keine gebrechliche ältere Person",
        yes: "Gebrechliche ältere Person im Haushalt",
        critical: "Gebrechliche ältere Person akut gefährdet",
      },
      medication_other: {
        no: "Sonstige Medikamente vorhanden",
        yes: "Sonstige Dauermedikation erforderlich",
        critical: "Wichtige sonstige Medikation laut Meldung aufgebraucht",
      },
      mental_crisis: {
        no: "Keine psychische Krise gemeldet",
        yes: "Starke psychische Belastung",
        critical: "Akute psychische Krise / Eigen- oder Fremdgefährdung",
      },
    },
    medicalShort: {
      insulin: "Insulin",
      dialysis: "Dialyse",
      oxygen: "Sauerstoff",
      powered_device: "Medizingerät (Strom)",
      cardiac: "Herz",
      breathing: "Atmung",
      unconscious: "Bewusstlos",
      bleeding: "Blutung",
      fracture: "Bruch",
      burns: "Verbrennung",
      hypothermia: "Unterkühlung",
      pregnancy: "Schwangerschaft",
      infant: "Säugling",
      elderly_frail: "Älter / gebrechlich",
      medication_other: "Andere Med.",
      mental_crisis: "Psych. Krise",
    },
    hazards: {
      cold: {
        no: "Wohnung warm / keine Kältegefahr",
        yes: "Unbeheizte kalte Wohnung",
        critical: "Extreme Kälte / Frostgefahr in der Wohnung",
      },
      fire: {
        no: "Kein Feuer",
        yes: "Brandgefahr / kleines Feuer gemeldet",
        critical: "Akutes Feuer in Wohnung oder Gebäude",
      },
      smoke_co: {
        no: "Kein Rauch / kein CO",
        yes: "Rauch oder Abgase wahrnehmbar",
        critical: "Starker Rauch / Verdacht auf CO-Vergiftung",
      },
      gas: {
        no: "Kein Gasgeruch",
        yes: "Gasgeruch gemeldet",
        critical: "Starker Gasaustritt / Explosionsgefahr",
      },
      water: {
        no: "Kein Wasserschaden",
        yes: "Wassereinbruch / Rohrbruch",
        critical: "Schwere Überflutung im Gebäude",
      },
      structural: {
        no: "Gebäude unbeschädigt",
        yes: "Bauschaden / herabfallende Teile",
        critical: "Einsturzgefahr / Gebäudeschaden akut",
      },
      electrical: {
        no: "Keine Stromgefahr",
        yes: "Offene Kabel / elektrische Gefahr",
        critical: "Akute Stromschlag- oder Kurzschlussgefahr",
      },
      violence: {
        no: "Keine Gewalt / Bedrohung",
        yes: "Bedrohungslage gemeldet",
        critical: "Akute Gewalt / unmittelbare Gefahr",
      },
    },
    hazardsShort: {
      cold: "Kälte",
      fire: "Feuer",
      smoke_co: "Rauch / CO",
      gas: "Gas",
      water: "Wasser",
      structural: "Einsturz / Bau",
      electrical: "Elektrik",
      violence: "Gewalt",
    },
    needs: {
      heat: {
        no: "Wärmeversorgung vorhanden",
        yes: "Wärme / Decken benötigt",
        critical: "Dringende Wärmeversorgung erforderlich",
      },
      water: {
        no: "Trinkwasser ausreichend vorhanden",
        yes: "Trinkwasser benötigt",
        critical: "Kein Trinkwasser mehr vorhanden",
      },
      food: {
        no: "Lebensmittel ausreichend vorhanden",
        yes: "Lebensmittel / Babynahrung benötigt",
        critical: "Akuter Lebensmittel- oder Nahrungsmangel",
      },
      power: {
        no: "Stromversorgung / Akku ausreichend",
        yes: "Strom / Akku-Ladung benötigt",
        critical: "Dringende Notstromversorgung erforderlich",
      },
      medication: {
        no: "Medikamente ausreichend vorhanden",
        yes: "Medikamente benötigt",
        critical: "Dringender Medikamentenbedarf gemeldet",
      },
      evacuation: {
        no: "Keine Evakuierung erforderlich",
        yes: "Evakuierung aus Wohnung benötigt",
        critical: "Sofortige Rettung / Evakuierung erforderlich",
      },
      transport: {
        no: "Kein Transport benötigt",
        yes: "Transport zu Hilfeleistung benötigt",
        critical: "Dringender medizinischer Transport erforderlich",
      },
      information: {
        no: "Keine Rückinfo benötigt",
        yes: "Informationen zur Lage erbeten",
        critical: "Dringende Rückmeldung / Anweisung erbeten",
      },
    },
    needsShort: {
      heat: "Wärme",
      water: "Wasser",
      food: "Essen",
      power: "Strom",
      medication: "Medikamente",
      evacuation: "Evakuierung",
      transport: "Transport",
      information: "Information",
    },
    mobility: {
      unknown: "Unbekannt",
      ok: "Selbstständig mobil",
      needs_help: "Benötigt Hilfe beim Gehen / Treppen",
      wheelchair: "Rollstuhlpflichtig",
      bedbound: "Bettlägerig",
      trapped: "Eingeschlossen / kann nicht hinaus",
    },
    buildingPart: {
      unknown: "Unbekannt",
      front: "Vorderhaus",
      rear: "Hinterhaus",
      side_wing: "Seitenflügel",
      courtyard: "Quergebäude / Hof",
      other: "Anderer Gebäudeteil",
    },
    lift: {
      unknown: "Unbekannt",
      working: "Funktioniert",
      broken: "Defekt / außer Betrieb",
      none: "Kein Aufzug vorhanden",
    },
    senderLangNames: {
      unknown: "Unbekannt",
      de: "Deutsch",
      en: "Englisch",
      uk: "Ukrainisch",
      tr: "Türkisch",
      ar: "Arabisch",
      other: "Andere",
    },
  },

  en: {
    code: "en",
    nativeName: "English",
    shortLabel: "EN",
    dir: "ltr",
    crcErrorTitle: "Checksum failed. Do not use.",
    crcErrorHint: "At least one character was corrupted in transit. Re-scan or request again.",
    ui: {
      urgencyPrefix: "Urgency",
      confirmed: "Confirmed by sender",
      unconfirmed: "Not yet confirmed",
      didntFitAlert: "Important details did not fit the structured fields — follow-up required.",
      callbackAvailable: "Reply channel available",
      ackRequested: "Receipt acknowledgement requested",
      lowConfidence: "Low extraction confidence — verify",
      sections: {
        medical: "Medical status",
        hazards: "Hazards on site",
        needs: "Needs",
        location: "Access & household",
        confirmedAbsent: "Explicitly ruled out",
      },
      peopleLabel: "People",
      peopleFormat: (n) => (n >= 15 ? "15 or more people" : n === 1 ? "1 person" : `${n} people`),
      floorLabel: "Floor",
      floorBasement: "Basement (-1)",
      floorGround: "Ground floor (0)",
      floorNumber: (n) => `Floor ${n}`,
      ukrainianFloorNote: "(Ukrainian counting: ground = 1)",
      mobilityLabel: "Mobility",
      buildingPartLabel: "Building wing",
      liftLabel: "Lift",
      senderLangLabel: "Sender language",
      noTime: "Time unknown",
      noGps: "GPS unknown",
      notSaid: "not stated",
    },
    urgency: {
      0: { title: "Check-in / information only", subtitle: "No acute danger reported" },
      1: { title: "Support today", subtitle: "Non-acute need reported" },
      2: { title: "Within hours", subtitle: "Time-sensitive need or vulnerable person" },
      3: { title: "Immediate / life-threatening", subtitle: "Acute medical or safety emergency" },
    },
    levelTag: { no: "No", yes: "Yes", critical: "Critical" },
    medical: {
      insulin: {
        no: "No insulin need reported",
        yes: "Insulin-dependent person (supply available)",
        critical: "Insulin supply reported depleted",
      },
      dialysis: {
        no: "No dialysis required",
        yes: "Dialysis patient in household",
        critical: "Dialysis urgently overdue / at risk",
      },
      oxygen: {
        no: "No oxygen therapy needed",
        yes: "Supplemental oxygen in use",
        critical: "Oxygen supply reported critically low",
      },
      powered_device: {
        no: "No powered medical device",
        yes: "Powered medical device in household",
        critical: "Powered medical device losing power",
      },
      cardiac: {
        no: "No cardiac symptoms reported",
        yes: "Cardiac condition / symptoms reported",
        critical: "Acute cardiac symptoms / chest pain reported",
      },
      breathing: {
        no: "Breathing normal",
        yes: "Breathing difficulty reported",
        critical: "Severe breathing distress reported",
      },
      unconscious: {
        no: "Person conscious",
        yes: "Altered consciousness reported",
        critical: "Person reported unconscious",
      },
      bleeding: {
        no: "No bleeding reported",
        yes: "Bleeding / injury reported",
        critical: "Severe bleeding reported",
      },
      fracture: {
        no: "No fracture reported",
        yes: "Suspected fracture",
        critical: "Severe / open fracture reported",
      },
      burns: {
        no: "No burns reported",
        yes: "Burns reported",
        critical: "Severe burns reported",
      },
      hypothermia: {
        no: "No signs of hypothermia",
        yes: "Signs of hypothermia reported",
        critical: "Severe hypothermia reported",
      },
      pregnancy: {
        no: "No pregnancy",
        yes: "Pregnant person in household",
        critical: "Acute pregnancy complication / labour",
      },
      infant: {
        no: "No infant in household",
        yes: "Infant in household",
        critical: "Infant in acute danger",
      },
      elderly_frail: {
        no: "No frail elderly person",
        yes: "Frail elderly person in household",
        critical: "Frail elderly person in acute danger",
      },
      medication_other: {
        no: "Other medication available",
        yes: "Other regular medication needed",
        critical: "Essential other medication reported depleted",
      },
      mental_crisis: {
        no: "No mental health crisis",
        yes: "Severe psychological distress",
        critical: "Acute mental health crisis",
      },
    },
    medicalShort: {
      insulin: "Insulin",
      dialysis: "Dialysis",
      oxygen: "Oxygen",
      powered_device: "Powered device",
      cardiac: "Cardiac",
      breathing: "Breathing",
      unconscious: "Unconscious",
      bleeding: "Bleeding",
      fracture: "Fracture",
      burns: "Burns",
      hypothermia: "Hypothermia",
      pregnancy: "Pregnancy",
      infant: "Infant",
      elderly_frail: "Elderly frail",
      medication_other: "Other med",
      mental_crisis: "Mental crisis",
    },
    hazards: {
      cold: {
        no: "Flat warm / no cold hazard",
        yes: "Unheated cold apartment",
        critical: "Extreme freezing cold inside apartment",
      },
      fire: {
        no: "No fire",
        yes: "Fire risk / small fire reported",
        critical: "Active fire in apartment or building",
      },
      smoke_co: {
        no: "No smoke or CO",
        yes: "Smoke or fumes present",
        critical: "Heavy smoke / suspected CO poisoning",
      },
      gas: {
        no: "No gas smell",
        yes: "Gas smell reported",
        critical: "Active gas leak / explosion risk",
      },
      water: {
        no: "No flooding",
        yes: "Water leak / pipe burst",
        critical: "Severe flooding inside building",
      },
      structural: {
        no: "Building intact",
        yes: "Structural damage reported",
        critical: "Collapse risk / severe structural damage",
      },
      electrical: {
        no: "No electrical hazard",
        yes: "Exposed wiring / electrical risk",
        critical: "Acute electrocution or short-circuit hazard",
      },
      violence: {
        no: "No violence or threat",
        yes: "Threatening situation reported",
        critical: "Active violence / immediate danger",
      },
    },
    hazardsShort: {
      cold: "Cold",
      fire: "Fire",
      smoke_co: "Smoke / CO",
      gas: "Gas",
      water: "Water",
      structural: "Structural",
      electrical: "Electrical",
      violence: "Violence",
    },
    needs: {
      heat: {
        no: "Heating / warmth sufficient",
        yes: "Heat / blankets needed",
        critical: "Urgent heating required",
      },
      water: {
        no: "Drinking water sufficient",
        yes: "Drinking water needed",
        critical: "Out of drinking water",
      },
      food: {
        no: "Food sufficient",
        yes: "Food / baby formula needed",
        critical: "Acute food / formula shortage",
      },
      power: {
        no: "Power / battery sufficient",
        yes: "Power / charging needed",
        critical: "Urgent backup power required",
      },
      medication: {
        no: "Medication sufficient",
        yes: "Medication needed",
        critical: "Urgent medication supply needed",
      },
      evacuation: {
        no: "No evacuation needed",
        yes: "Evacuation assistance needed",
        critical: "Immediate rescue / evacuation needed",
      },
      transport: {
        no: "No transport needed",
        yes: "Transport needed",
        critical: "Urgent medical transport needed",
      },
      information: {
        no: "No update needed",
        yes: "Situation update requested",
        critical: "Urgent instructions requested",
      },
    },
    needsShort: {
      heat: "Heat",
      water: "Water",
      food: "Food",
      power: "Power",
      medication: "Medication",
      evacuation: "Evacuation",
      transport: "Transport",
      information: "Info",
    },
    mobility: {
      unknown: "Unknown",
      ok: "Independently mobile",
      needs_help: "Needs assistance with stairs / walking",
      wheelchair: "Wheelchair user",
      bedbound: "Bedbound",
      trapped: "Trapped / unable to exit",
    },
    buildingPart: {
      unknown: "Unknown",
      front: "Front building",
      rear: "Rear building",
      side_wing: "Side wing",
      courtyard: "Courtyard building",
      other: "Other wing",
    },
    lift: {
      unknown: "Unknown",
      working: "Working",
      broken: "Out of service",
      none: "No lift",
    },
    senderLangNames: {
      unknown: "Unknown",
      de: "German",
      en: "English",
      uk: "Ukrainian",
      tr: "Turkish",
      ar: "Arabic",
      other: "Other",
    },
  },

  uk: {
    code: "uk",
    nativeName: "Українська",
    shortLabel: "UK",
    dir: "ltr",
    crcErrorTitle: "Контрольна сума не збігається. Не використовувати.",
    crcErrorHint: "Щонайменше один символ пошкоджено під час передачі. Проскануйте ще раз.",
    ui: {
      urgencyPrefix: "Терміновість",
      confirmed: "Підтверджено відправником",
      unconfirmed: "Ще не підтверджено",
      didntFitAlert: "Важливі деталі не вмістилися у поля — потрібне уточнення.",
      callbackAvailable: "Є зворотний зв'язок",
      ackRequested: "Потрібне підтвердження отримання",
      lowConfidence: "Низька впевненість розпізнавання — перевірте",
      sections: {
        medical: "Медичний стан",
        hazards: "Небезпеки",
        needs: "Потреби",
        location: "Доступ та домогосподарство",
        confirmedAbsent: "Явно заперечено",
      },
      peopleLabel: "Людей",
      peopleFormat: (n) => (n >= 15 ? "15 або більше осіб" : n === 1 ? "1 особа" : `${n} особи`),
      floorLabel: "Поверх",
      floorBasement: "Підвал (-1)",
      floorGround: "Перший / цокольний поверх (0)",
      floorNumber: (n) => `${n}-й поверх`,
      ukrainianFloorNote: "(укр. лічба: 1-й поверх = нім. EG)",
      mobilityLabel: "Мобільність",
      buildingPartLabel: "Частина будинку",
      liftLabel: "Ліфт",
      senderLangLabel: "Мова відправника",
      noTime: "Час невідомий",
      noGps: "GPS невідомий",
      notSaid: "не зазначено",
    },
    urgency: {
      0: { title: "Інформація / перевірка зв'язку", subtitle: "Гострої загрози не вказано" },
      1: { title: "Допомога сьогодні", subtitle: "Є потреби без негайної загрози життю" },
      2: { title: "Протягом кількох годин", subtitle: "Невідкладна потреба або вразлива особа" },
      3: { title: "Негайно / загроза життю", subtitle: "Гостра медична або небезпечна ситуація" },
    },
    levelTag: { no: "Ні", yes: "Так", critical: "Критично" },
    medical: {
      insulin: {
        no: "Потреби в інсуліні немає",
        yes: "Людина на інсуліні (запас є)",
        critical: "За повідомленням, запас інсуліну вичерпано",
      },
      dialysis: {
        no: "Діаліз не потрібен",
        yes: "Людина потребує діалізу",
        critical: "Діаліз критично прострочений",
      },
      oxygen: {
        no: "Кисень не потрібен",
        yes: "Потрібна киснева підтримка",
        critical: "За повідомленням, кисень закінчується",
      },
      powered_device: {
        no: "Немає медприладів від мережі",
        yes: "Є медприлад із живленням від мережі",
        critical: "Медприлад ризикує вимкнутися без живлення",
      },
      cardiac: {
        no: "Скарг на серце немає",
        yes: "Є серцеві симптоми / хвороба",
        critical: "Гострий серцевий стан / біль у грудях",
      },
      breathing: {
        no: "Дихання в нормі",
        yes: "Утруднене дихання",
        critical: "Тяжка задишка",
      },
      unconscious: {
        no: "Людина при тямі",
        yes: "Порушення свідомості",
        critical: "Людина без свідомості",
      },
      bleeding: {
        no: "Кровотечі немає",
        yes: "Є кровотеча / поранення",
        critical: "Сильна кровотеча",
      },
      fracture: {
        no: "Переломів немає",
        yes: "Підозра на перелом",
        critical: "Тяжкий / відкритий перелом",
      },
      burns: {
        no: "Опіків немає",
        yes: "Є опіки",
        critical: "Тяжкі опіки",
      },
      hypothermia: {
        no: "Ознак переохолодження немає",
        yes: "Ознаки переохолодження",
        critical: "Тяжке переохолодження",
      },
      pregnancy: {
        no: "Вагітних немає",
        yes: "Вагітна жінка в квартирі",
        critical: "Гостре ускладнення вагітності / пологи",
      },
      infant: {
        no: "Немовляти немає",
        yes: "У квартирі є немовля",
        critical: "Немовля у критичній небезпеці",
      },
      elderly_frail: {
        no: "Немає немічної літньої людини",
        yes: "Літня ослаблена людина в квартирі",
        critical: "Літня ослаблена людина в гострій небезпеці",
      },
      medication_other: {
        no: "Інші ліки є в наявності",
        yes: "Потрібні інші постійні ліки",
        critical: "За повідомленням, закінчились важливі ліки",
      },
      mental_crisis: {
        no: "Психічної кризи немає",
        yes: "Сильний психологічний стрес",
        critical: "Гостра психічна криза",
      },
    },
    medicalShort: {
      insulin: "Інсулін",
      dialysis: "Діаліз",
      oxygen: "Кисень",
      powered_device: "Медприлад",
      cardiac: "Серце",
      breathing: "Дихання",
      unconscious: "Без свідомості",
      bleeding: "Кровотеча",
      fracture: "Перелом",
      burns: "Опіки",
      hypothermia: "Переохолодження",
      pregnancy: "Вагітність",
      infant: "Немовля",
      elderly_frail: "Літня людина",
      medication_other: "Інші ліки",
      mental_crisis: "Псих. криза",
    },
    hazards: {
      cold: {
        no: "У квартирі тепло",
        yes: "Холодна неопалювана квартира",
        critical: "Критичний холод / мороз у квартирі",
      },
      fire: {
        no: "Пожежі немає",
        yes: "Ризик займання / невеликий вогонь",
        critical: "Активна пожежа в квартирі чи будинку",
      },
      smoke_co: {
        no: "Диму та чадного газу немає",
        yes: "Є дим або випари",
        critical: "Сильний дим / підозра на чадний газ",
      },
      gas: {
        no: "Запаху газу немає",
        yes: "Відчувається запах газу",
        critical: "Витік газу / загроза вибуху",
      },
      water: {
        no: "Затоплення немає",
        yes: "Протікання води / прорив труби",
        critical: "Сильне затоплення",
      },
      structural: {
        no: "Будинок не пошкоджений",
        yes: "Пошкодження конструкцій",
        critical: "Загроза обвалу",
      },
      electrical: {
        no: "Електронебезпеки немає",
        yes: "Оголені дроти / небезпека струму",
        critical: "Критична загроза ураження струмом",
      },
      violence: {
        no: "Загрози насильства немає",
        yes: "Повідомлено про загрозу",
        critical: "Активне насильство / негайна небезпека",
      },
    },
    hazardsShort: {
      cold: "Холод",
      fire: "Вогонь",
      smoke_co: "Дим / CO",
      gas: "Газ",
      water: "Вода",
      structural: "Руйнування",
      electrical: "Електрика",
      violence: "Насильство",
    },
    needs: {
      heat: {
        no: "Тепло забезпечено",
        yes: "Потрібне тепло / ковдри",
        critical: "Терміново потрібне обігрівання",
      },
      water: {
        no: "Питної води достатньо",
        yes: "Потрібна питна вода",
        critical: "Питна вода повністю закінчилась",
      },
      food: {
        no: "Їжі достатньо",
        yes: "Потрібна їжа / дитяче харчування",
        critical: "Критична нестача їжі / суміші",
      },
      power: {
        no: "Живлення достатньо",
        yes: "Потрібна електроенергія / зарядка",
        critical: "Терміново потрібне резервне живлення",
      },
      medication: {
        no: "Ліків достатньо",
        yes: "Потрібні медикаменти",
        critical: "Терміново потрібні медикаменти",
      },
      evacuation: {
        no: "Евакуація не потрібна",
        yes: "Потрібна допомога з евакуацією",
        critical: "Негайна евакуація / порятунок",
      },
      transport: {
        no: "Транспорт не потрібен",
        yes: "Потрібен транспорт",
        critical: "Терміново потрібен медичний транспорт",
      },
      information: {
        no: "Інформація не потрібна",
        yes: "Потрібна інформація про ситуацію",
        critical: "Терміново потрібні інструкції",
      },
    },
    needsShort: {
      heat: "Тепло",
      water: "Вода",
      food: "Їжа",
      power: "Світло / струм",
      medication: "Ліки",
      evacuation: "Евакуація",
      transport: "Транспорт",
      information: "Інформація",
    },
    mobility: {
      unknown: "Невідомо",
      ok: "Пересувається самостійно",
      needs_help: "Потрібна допомога на сходах / при ходьбі",
      wheelchair: "Користується кріслом колісним",
      bedbound: "Лежача людина",
      trapped: "Заблоковані / не можуть вийти",
    },
    buildingPart: {
      unknown: "Невідомо",
      front: "Фасадний корпус",
      rear: "Задній корпус",
      side_wing: "Бічне крило",
      courtyard: "Корпус у дворі",
      other: "Інша частина будинку",
    },
    lift: {
      unknown: "Невідомо",
      working: "Працює",
      broken: "Зламаний / не працює",
      none: "Ліфта немає",
    },
    senderLangNames: {
      unknown: "Невідомо",
      de: "Німецька",
      en: "Англійська",
      uk: "Українська",
      tr: "Турецька",
      ar: "Арабська",
      other: "Інша",
    },
  },

  tr: {
    code: "tr",
    nativeName: "Türkçe",
    shortLabel: "TR",
    dir: "ltr",
    crcErrorTitle: "Sağlama toplamı hatalı. Kullanmayın.",
    crcErrorHint: "İletimde en az bir karakter bozuldu. Lütfen yeniden tarayın.",
    ui: {
      urgencyPrefix: "Aciliyet",
      confirmed: "Gönderen tarafından onaylandı",
      unconfirmed: "Henüz onaylanmadı",
      didntFitAlert: "Önemli bilgiler forma sığmadı — geri dönüş gerekli.",
      callbackAvailable: "Geri dönüş kanalı mevcut",
      ackRequested: "Alındı onayı isteniyor",
      lowConfidence: "Düşük çıkarım güveni — doğrulayın",
      sections: {
        medical: "Tıbbi durum",
        hazards: "Tehlikeler",
        needs: "İhtiyaçlar",
        location: "Erişim ve hane",
        confirmedAbsent: "Açıkça olumsuz bildirildi",
      },
      peopleLabel: "Kişi sayısı",
      peopleFormat: (n) => (n >= 15 ? "15 veya daha fazla kişi" : `${n} kişi`),
      floorLabel: "Kat",
      floorBasement: "Bodrum (-1)",
      floorGround: "Zemin kat (0)",
      floorNumber: (n) => `${n}. kat`,
      ukrainianFloorNote: "(Ukrayna sayımı: zemin = 1)",
      mobilityLabel: "Hareketlilik",
      buildingPartLabel: "Bina bölümü",
      liftLabel: "Asansör",
      senderLangLabel: "Gönderen dili",
      noTime: "Zaman bilinmiyor",
      noGps: "GPS bilinmiyor",
      notSaid: "belirtilmedi",
    },
    urgency: {
      0: { title: "Durum bildirimi / bilgi", subtitle: "Acil tehlike bildirilmedi" },
      1: { title: "Bugün destek", subtitle: "Acil olmayan ihtiyaç" },
      2: { title: "Saatler içinde", subtitle: "Zaman açısından hassas veya kırılgan kişi" },
      3: { title: "Derhal / hayati tehlike", subtitle: "Acil tıbbi veya güvenlik durumu" },
    },
    levelTag: { no: "Hayır", yes: "Evet", critical: "Kritik" },
    medical: {
      insulin: {
        no: "İnsülin ihtiyacı bildirilmedi",
        yes: "İnsülin kullanan kişi (stok mevcut)",
        critical: "Bildirime göre insülin stoğu tükenmiş",
      },
      dialysis: {
        no: "Diyaliz gerekmiyor",
        yes: "Diyaliz hastası mevcut",
        critical: "Diyaliz acilen gecikmiş / risk altında",
      },
      oxygen: {
        no: "Oksijen gerekmiyor",
        yes: "Oksijen desteği kullanılıyor",
        critical: "Bildirime göre oksijen kritik seviyede az",
      },
      powered_device: {
        no: "Elektrikli tıbbi cihaz yok",
        yes: "Hanede elektrikli tıbbi cihaz var",
        critical: "Elektrikli tıbbi cihazın gücü tükeniyor",
      },
      cardiac: {
        no: "Kalp şikayeti bildirilmedi",
        yes: "Kalp rahatsızlığı / şikayeti",
        critical: "Akut kalp şikayeti / göğüs ağrısı",
      },
      breathing: {
        no: "Solunum normal",
        yes: "Nefes darlığı bildirildi",
        critical: "Şiddetli solunum sıkıntısı",
      },
      unconscious: {
        no: "Kişi bilinci açık",
        yes: "Bilinç bulanıklığı",
        critical: "Kişi bilincini kaybetmiş",
      },
      bleeding: {
        no: "Kanama yok",
        yes: "Kanama / yaralanma",
        critical: "Şiddetli kanama",
      },
      fracture: {
        no: "Kırık bildirilmedi",
        yes: "Kırık şüphesi",
        critical: "Ağır / açık kırık",
      },
      burns: {
        no: "Yanık yok",
        yes: "Yanık bildirildi",
        critical: "Ağır yanıklar",
      },
      hypothermia: {
        no: "Hipotermi belirtisi yok",
        yes: "Hipotermi belirtileri",
        critical: "Ağır hipotermi",
      },
      pregnancy: {
        no: "Gebelik yok",
        yes: "Hanede hamile kişi var",
        critical: "Acil gebelik komplikasyonu / doğum",
      },
      infant: {
        no: "Bebek yok",
        yes: "Hanede bebek var",
        critical: "Bebek akut tehlikede",
      },
      elderly_frail: {
        no: "Kırılgan yaşlı kişi yok",
        yes: "Hanede kırılgan yaşlı kişi var",
        critical: "Kırılgan yaşlı kişi acil tehlikede",
      },
      medication_other: {
        no: "Diğer ilaçlar mevcut",
        yes: "Diğer düzenli ilaç gerekiyor",
        critical: "Bildirime göre önemli ilaçlar tükenmiş",
      },
      mental_crisis: {
        no: "Psikolojik kriz yok",
        yes: "Yoğun psikolojik sıkıntı",
        critical: "Akut psikolojik kriz",
      },
    },
    medicalShort: {
      insulin: "İnsülin",
      dialysis: "Diyaliz",
      oxygen: "Oksijen",
      powered_device: "Tıbbi cihaz",
      cardiac: "Kalp",
      breathing: "Solunum",
      unconscious: "Bilinç kaybı",
      bleeding: "Kanama",
      fracture: "Kırık",
      burns: "Yanık",
      hypothermia: "Hipotermi",
      pregnancy: "Gebelik",
      infant: "Bebek",
      elderly_frail: "Yaşlı / kırılgan",
      medication_other: "Diğer ilaç",
      mental_crisis: "Ruhsal kriz",
    },
    hazards: {
      cold: {
        no: "Daire sıcak",
        yes: "Isıtmasız soğuk daire",
        critical: "Dairede aşırı don tehlikesi",
      },
      fire: {
        no: "Yangın yok",
        yes: "Yangın riski / küçük yangın",
        critical: "Dairede veya binada aktif yangın",
      },
      smoke_co: {
        no: "Duman / CO yok",
        yes: "Duman veya gaz kokusu",
        critical: "Yoğun duman / CO zehirlenmesi şüphesi",
      },
      gas: {
        no: "Gaz kokusu yok",
        yes: "Gaz kokusu bildirildi",
        critical: "Aktif gaz kaçağı / patlama riski",
      },
      water: {
        no: "Su baskını yok",
        yes: "Su sızıntısı / boru patlaması",
        critical: "Şiddetli su baskını",
      },
      structural: {
        no: "Bina sağlam",
        yes: "Yapısal hasar bildirildi",
        critical: "Çökme tehlikesi",
      },
      electrical: {
        no: "Elektrik tehlikesi yok",
        yes: "Açık kablo / elektrik riski",
        critical: "Akut elektrik çarpması tehlikesi",
      },
      violence: {
        no: "Şiddet / tehdit yok",
        yes: "Tehdit durumu bildirildi",
        critical: "Aktif şiddet / acil tehlike",
      },
    },
    hazardsShort: {
      cold: "Soğuk",
      fire: "Yangın",
      smoke_co: "Duman / CO",
      gas: "Gaz",
      water: "Su",
      structural: "Yapısal",
      electrical: "Elektrik",
      violence: "Şiddet",
    },
    needs: {
      heat: {
        no: "Isınma yeterli",
        yes: "Isı / battaniye gerekiyor",
        critical: "Acil ısınma desteği gerekiyor",
      },
      water: {
        no: "İçme suyu yeterli",
        yes: "İçme suyu gerekiyor",
        critical: "İçme suyu tükendi",
      },
      food: {
        no: "Yiyecek yeterli",
        yes: "Gıda / bebek maması gerekiyor",
        critical: "Acil gıda / mama eksikliği",
      },
      power: {
        no: "Elektrik / pil yeterli",
        yes: "Elektrik / şarj gerekiyor",
        critical: "Acil yedek güç gerekiyor",
      },
      medication: {
        no: "İlaçlar yeterli",
        yes: "İlaç gerekiyor",
        critical: "Acil ilaç temini gerekiyor",
      },
      evacuation: {
        no: "Tahliye gerekmiyor",
        yes: "Tahliye desteği gerekiyor",
        critical: "Derhal kurtarma / tahliye gerekiyor",
      },
      transport: {
        no: "Ulaşım gerekmiyor",
        yes: "Ulaşım desteği gerekiyor",
        critical: "Acil tıbbi nakil gerekiyor",
      },
      information: {
        no: "Bilgi gerekmiyor",
        yes: "Durum bilgisi isteniyor",
        critical: "Acil yönlendirme isteniyor",
      },
    },
    needsShort: {
      heat: "Isı",
      water: "Su",
      food: "Gıda",
      power: "Elektrik",
      medication: "İlaç",
      evacuation: "Tahliye",
      transport: "Ulaşım",
      information: "Bilgi",
    },
    mobility: {
      unknown: "Bilinmiyor",
      ok: "Bağımsız hareket edebiliyor",
      needs_help: "Merdiven / yürüyüş desteği gerekiyor",
      wheelchair: "Tekerlekli sandalye kullanıyor",
      bedbound: "Yatağa bağımlı",
      trapped: "Mahsur kalmış / çıkamıyor",
    },
    buildingPart: {
      unknown: "Bilinmiyor",
      front: "Ön bina",
      rear: "Arka bina",
      side_wing: "Yan kanat",
      courtyard: "Avlu binası",
      other: "Diğer bölüm",
    },
    lift: {
      unknown: "Bilinmiyor",
      working: "Çalışıyor",
      broken: "Bozuk / çalışmıyor",
      none: "Asansör yok",
    },
    senderLangNames: {
      unknown: "Bilinmiyor",
      de: "Almanca",
      en: "İngilizce",
      uk: "Ukraynaca",
      tr: "Türkçe",
      ar: "Arapça",
      other: "Diğer",
    },
  },

  ar: {
    code: "ar",
    nativeName: "العربية",
    shortLabel: "AR",
    dir: "rtl",
    crcErrorTitle: "فشل فحص السلامة. لا تستخدم هذا البلاغ.",
    crcErrorHint: "تعرّض حرف واحد على الأقل للتلف أثناء النقل. أعد المسح أو الطلب.",
    ui: {
      urgencyPrefix: "الأولوية",
      confirmed: "مؤكّد من المُرسل",
      unconfirmed: "غير مؤكّد بعد",
      didntFitAlert: "تفاصيل مهمة لم تتسع في الحقول — يلزم التواصل للمتابعة.",
      callbackAvailable: "قناة رد متاحة",
      ackRequested: "مطلوب تأكيد الاستلام",
      lowConfidence: "ثقة استخلاص منخفضة — يُرجى التحقق",
      sections: {
        medical: "الحالة الطبية",
        hazards: "المخاطر في الموقع",
        needs: "الاحتياجات",
        location: "الوصول والأسرة",
        confirmedAbsent: "مُستبعد صراحةً",
      },
      peopleLabel: "عدد الأشخاص",
      peopleFormat: (n) => (n >= 15 ? "15 شخصاً أو أكثر" : n === 1 ? "شخص واحد" : `${n} أشخاص`),
      floorLabel: "الطابق",
      floorBasement: "القبو (-1)",
      floorGround: "الطابق الأرضي (0)",
      floorNumber: (n) => `الطابق ${n}`,
      ukrainianFloorNote: "(الترقيم الأوكراني: الطابق الأرضي = 1)",
      mobilityLabel: "القدرة على الحركة",
      buildingPartLabel: "جزء المبنى",
      liftLabel: "المصعد",
      senderLangLabel: "لغة المُرسل",
      noTime: "الوقت غير معروف",
      noGps: "الموقع غير معروف",
      notSaid: "غير مذكور",
    },
    urgency: {
      0: { title: "تطمين / معلومات فقط", subtitle: "لا يوجد خطر حاد مُبلّغ عنه" },
      1: { title: "دعم اليوم", subtitle: "احتياج غير عاجل" },
      2: { title: "خلال ساعات", subtitle: "احتياج حساس للوقت أو شخص ضعيف" },
      3: { title: "فوري / خطر على الحياة", subtitle: "حالة طبية أو خطر فوري" },
    },
    levelTag: { no: "لا", yes: "نعم", critical: "حرج" },
    medical: {
      insulin: {
        no: "لا حاجة للأنسولين",
        yes: "شخص يعتمد على الأنسولين (المخزون متوفر)",
        critical: "نفاد مخزون الأنسولين بحسب البلاغ",
      },
      dialysis: {
        no: "لا حاجة لغسيل الكلى",
        yes: "مريض غسيل كلى في المنزل",
        critical: "تأخّر حرج في جلسة غسيل الكلى",
      },
      oxygen: {
        no: "لا حاجة للأكسجين",
        yes: "يستخدم أكسجين طبي",
        critical: "نقص حرج في الأكسجين بحسب البلاغ",
      },
      powered_device: {
        no: "لا يوجد جهاز طبي كهربائي",
        yes: "جهاز طبي يعمل بالكهرباء في المنزل",
        critical: "جهاز طبي كهربائي يوشك على التوقف",
      },
      cardiac: {
        no: "لا توجد أعراض قلبية",
        yes: "حالة أو أعراض قلبية",
        critical: "أعراض قلبية حادة / ألم في الصدر",
      },
      breathing: {
        no: "التنفس طبيعي",
        yes: "صعوبة في التنفس",
        critical: "ضيق تنفس شديد",
      },
      unconscious: {
        no: "الشخص واعٍ",
        yes: "اضطراب في الوعي",
        critical: "الشخص فاقد للوعي بحسب البلاغ",
      },
      bleeding: {
        no: "لا يوجد نزيف",
        yes: "نزيف / إصابة",
        critical: "نزيف شديد",
      },
      fracture: {
        no: "لا يوجد كسر",
        yes: "اشتباه بكسر",
        critical: "كسر شديد / مفتوح",
      },
      burns: {
        no: "لا توجد حروق",
        yes: "حروق",
        critical: "حروق شديدة",
      },
      hypothermia: {
        no: "لا توجد علامات انخفاض حرارة الجسم",
        yes: "علامات انخفاض حرارة الجسم",
        critical: "انخفاض حاد في حرارة الجسم",
      },
      pregnancy: {
        no: "لا يوجد حمل",
        yes: "امرأة حامل في المنزل",
        critical: "مضاعفات حمل حادة / مخاض",
      },
      infant: {
        no: "لا يوجد رضيع",
        yes: "يوجد رضيع في المنزل",
        critical: "رضيع في خطر حرج",
      },
      elderly_frail: {
        no: "لا يوجد مُسن ضعيف",
        yes: "مُسن ضعيف في المنزل",
        critical: "مُسن ضعيف في خطر حرج",
      },
      medication_other: {
        no: "الأدوية الأخرى متوفرة",
        yes: "يحتاج أدوية منتظمة أخرى",
        critical: "نفاد أدوية أساسية أخرى بحسب البلاغ",
      },
      mental_crisis: {
        no: "لا توجد أزمة نفسية",
        yes: "ضغط نفسي شديد",
        critical: "أزمة نفسية حادة",
      },
    },
    medicalShort: {
      insulin: "أنسولين",
      dialysis: "غسيل كلى",
      oxygen: "أكسجين",
      powered_device: "جهاز طبي",
      cardiac: "القلب",
      breathing: "التنفس",
      unconscious: "فقدان الوعي",
      bleeding: "نزيف",
      fracture: "كسر",
      burns: "حروق",
      hypothermia: "انخفاض الحرارة",
      pregnancy: "حمل",
      infant: "رضيع",
      elderly_frail: "مُسن ضعيف",
      medication_other: "أدوية أخرى",
      mental_crisis: "أزمة نفسية",
    },
    hazards: {
      cold: {
        no: "الشقة دافئة",
        yes: "شقة باردة بدون تدفئة",
        critical: "برد قارس وخطر تجمّد داخل الشقة",
      },
      fire: {
        no: "لا يوجد حريق",
        yes: "خطر حريق / حريق محدود",
        critical: "حريق نشط في الشقة أو المبنى",
      },
      smoke_co: {
        no: "لا يوجد دخان أو أول أكسيد الكربون",
        yes: "دخان أو أبخرة",
        critical: "دخان كثيف / اشتباه بتسمم CO",
      },
      gas: {
        no: "لا توجد رائحة غاز",
        yes: "رائحة غاز",
        critical: "تسرب غاز نشط / خطر انفجار",
      },
      water: {
        no: "لا يوجد فيضان",
        yes: "تسرب مياه / انفجار أنبوب",
        critical: "فيضان شديد داخل المبنى",
      },
      structural: {
        no: "المبنى سليم",
        yes: "أضرار إنشائية",
        critical: "خطر انهيار المبنى",
      },
      electrical: {
        no: "لا يوجد خطر كهربائي",
        yes: "أسلاك مكشوفة / خطر كهربائي",
        critical: "خطر صعق كهربائي فوري",
      },
      violence: {
        no: "لا يوجد عنف أو تهديد",
        yes: "وضع تهديد مُبلّغ عنه",
        critical: "عنف نشط / خطر مباشر",
      },
    },
    hazardsShort: {
      cold: "برد",
      fire: "حريق",
      smoke_co: "دخان / CO",
      gas: "غاز",
      water: "مياه",
      structural: "إنشائي",
      electrical: "كهرباء",
      violence: "عنف",
    },
    needs: {
      heat: {
        no: "التدفئة كافية",
        yes: "بحاجة لتدفئة / بطانيات",
        critical: "حاجة عاجلة للتدفئة",
      },
      water: {
        no: "مياه الشرب كافية",
        yes: "بحاجة لمياه شرب",
        critical: "نفاد مياه الشرب",
      },
      food: {
        no: "الطعام كافٍ",
        yes: "بحاجة لطعام / حليب أطفال",
        critical: "نقص حاد في الطعام أو الحليب",
      },
      power: {
        no: "الكهرباء / البطارية كافية",
        yes: "بحاجة لكهرباء / شحن",
        critical: "حاجة عاجلة لطاقة احتياطية",
      },
      medication: {
        no: "الأدوية كافية",
        yes: "بحاجة لأدوية",
        critical: "حاجة عاجلة لإمدادات دوائية",
      },
      evacuation: {
        no: "لا حاجة للإخلاء",
        yes: "بحاجة لمساعدة في الإخلاء",
        critical: "حاجة لإخلاء وإنقاذ فوري",
      },
      transport: {
        no: "لا حاجة للنقل",
        yes: "بحاجة لوسيلة نقل",
        critical: "حاجة لنقل طبي عاجل",
      },
      information: {
        no: "لا حاجة لمعلومات",
        yes: "طلب معلومات عن الوضع",
        critical: "طلب تعليمات عاجلة",
      },
    },
    needsShort: {
      heat: "تدفئة",
      water: "مياه",
      food: "طعام",
      power: "كهرباء",
      medication: "أدوية",
      evacuation: "إخلاء",
      transport: "نقل",
      information: "معلومات",
    },
    mobility: {
      unknown: "غير معروف",
      ok: "يتحرك بمفرده",
      needs_help: "يحتاج مساعدة على الدرج / المشي",
      wheelchair: "يستخدم كرسياً متحركاً",
      bedbound: "طريح الفراش",
      trapped: "محاصر / لا يستطيع الخروج",
    },
    buildingPart: {
      unknown: "غير معروف",
      front: "المبنى الأمامي",
      rear: "المبنى الخلفي",
      side_wing: "الجناح الجانبي",
      courtyard: "مبنى الفناء",
      other: "جزء آخر",
    },
    lift: {
      unknown: "غير معروف",
      working: "يعمل",
      broken: "معطّل / خارج الخدمة",
      none: "لا يوجد مصعد",
    },
    senderLangNames: {
      unknown: "غير معروف",
      de: "الألمانية",
      en: "الإنجليزية",
      uk: "الأوكرانية",
      tr: "التركية",
      ar: "العربية",
      other: "أخرى",
    },
  },
};

export function detectBrowserLang(navLang?: string): RenderLang {
  if (!navLang) return "en";
  const prefix = navLang.trim().toLowerCase().slice(0, 2);
  if (prefix === "de" || prefix === "en" || prefix === "uk" || prefix === "tr" || prefix === "ar") {
    return prefix;
  }
  return "en";
}
