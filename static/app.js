// ============================================================
// app.js — Logique frontend du microservice Sales Advisor
// Rôle : Autocomplétion des pays, soumission du formulaire,
//        affichage et animation des résultats, gestion multilingue
// ============================================================

// ============================================================
// DICTIONNAIRE DE TRADUCTIONS
// ============================================================
const translations = {
  fr: {
    // Header & Navigation
    app_title: "Vente Possible",
    app_subtitle: "Analysez la viabilité de votre type de vente selon le pays cible",

    // Form Labels & Placeholders
    form_country_label: "Pays cible",
    form_country_placeholder: "Saisir ou sélectionner un pays...",
    form_saletype_label: "Type de vente",
    form_saletype_placeholder: "Ex: vente directe, e-commerce, B2B, franchise...",
    form_submit_btn: "Analyser",
    form_loading_btn: "Analyse en cours...",
    form_loading_slow: "Démarrage du serveur en cours… (peut prendre 1-2 min)",

    // Error Messages
    error_server: "Erreur serveur",
    error_network: "Erreur réseau",
    error_pdf_generation: "Erreur lors de la génération du PDF.",
    error_pdf_invalid: "Le serveur n'a pas renvoyé un fichier PDF valide.",
    error_pdf_empty: "Le fichier PDF reçu est vide.",

    // Result Section - Country Info
    result_region: "Région",
    result_capital: "Capitale",
    result_population: "Population",
    result_languages: "Langues",
    result_currencies: "Monnaie",

    // Result Section - Rates & Analysis
    result_estimation: "Estimation indicative — ",
    result_estimation_disclaimer: "Indice généré par l'IA : ce n'est pas une probabilité statistique ni une garantie de résultat.",
    result_success_rate: "Taux de succès",
    result_failure_rate: "Taux d'échec",
    result_favorable_yes: "✅ Ce type de vente est favorable dans ce pays",
    result_favorable_no: "❌ Ce type de vente est peu favorable dans ce pays",

    // Result Section - Content Headers
    result_analysis: "Analyse",
    result_opportunities: "Opportunités",
    result_risks: "Risques",
    result_key_factors: "Facteurs clés",
    result_recommendation: "Recommandation",

    // PDF Download
    pdf_download_btn: "Télécharger le rapport",
    pdf_preparing: "Préparation du PDF…",
    pdf_generating: "Génération du rapport en cours…",
    pdf_success: "Le téléchargement du rapport a démarré.",
    pdf_failed: "Échec du téléchargement : ",
  },
  en: {
    // Header & Navigation
    app_title: "Sales Possible",
    app_subtitle: "Analyze the viability of your sales type according to the target country",

    // Form Labels & Placeholders
    form_country_label: "Target Country",
    form_country_placeholder: "Enter or select a country...",
    form_saletype_label: "Sales Type",
    form_saletype_placeholder: "Ex: direct sales, e-commerce, B2B, franchise...",
    form_submit_btn: "Analyze",
    form_loading_btn: "Analyzing...",
    form_loading_slow: "Starting server… (may take 1-2 min)",

    // Error Messages
    error_missing_fields: "Please fill in all fields.",
    error_server: "Server error",
    error_network: "Network error",
    error_pdf_generation: "Error generating PDF.",
    error_pdf_invalid: "Server did not return a valid PDF file.",
    error_pdf_empty: "Received PDF file is empty.",

    // Result Section - Country Info
    result_region: "Region",
    result_capital: "Capital",
    result_population: "Population",
    result_languages: "Languages",
    result_currencies: "Currency",

    // Result Section - Rates & Analysis
    result_estimation: "Indicative estimate — ",
    result_estimation_disclaimer: "AI-generated index: this is not a statistical probability or a guarantee of results.",
    result_success_rate: "Success Rate",
    result_failure_rate: "Failure Rate",
    result_favorable_yes: "✅ This sales type is favorable in this country",
    result_favorable_no: "❌ This sales type is not favorable in this country",

    // Result Section - Content Headers
    result_analysis: "Analysis",
    result_opportunities: "Opportunities",
    result_risks: "Risks",
    result_key_factors: "Key Factors",
    result_recommendation: "Recommendation",

    // PDF Download
    pdf_download_btn: "Download Report",
    pdf_preparing: "Preparing PDF…",
    pdf_generating: "Generating report…",
    pdf_success: "Report download started.",
    pdf_failed: "Download failed: ",
  }
};
// ============================================================
// DICTIONNAIRE DE TRADUCTIONS DES PAYS (FR <-> EN)
// ============================================================
const countryTranslations = {
  fr: {
    'Ivory Coast': 'Côte d\'Ivoire',
    'United States': 'États-Unis',
    'United Kingdom': 'Royaume-Uni',
    'France': 'France',
    'Germany': 'Allemagne',
    'Spain': 'Espagne',
    'Italy': 'Italie',
    'Portugal': 'Portugal',
    'Netherlands': 'Pays-Bas',
    'Belgium': 'Belgique',
    'Austria': 'Autriche',
    'Switzerland': 'Suisse',
    'Sweden': 'Suède',
    'Norway': 'Norvège',
    'Denmark': 'Danemark',
    'Finland': 'Finlande',
    'Poland': 'Pologne',
    'Czech Republic': 'République Tchèque',
    'Hungary': 'Hongrie',
    'Romania': 'Roumanie',
    'Greece': 'Grèce',
    'Turkey': 'Turquie',
    'Russia': 'Russie',
    'Japan': 'Japon',
    'China': 'Chine',
    'India': 'Inde',
    'Brazil': 'Brésil',
    'Mexico': 'Mexique',
    'Canada': 'Canada',
    'Australia': 'Australie',
    'South Africa': 'Afrique du Sud',
    'Egypt': 'Égypte',
    'Nigeria': 'Nigéria',
    'Kenya': 'Kenya',
    'South Korea': 'Corée du Sud',
    'Thailand': 'Thaïlande',
    'Vietnam': 'Viêt Nam',
    'Indonesia': 'Indonésie',
    'Malaysia': 'Malaisie',
    'Singapore': 'Singapour',
    'Philippines': 'Philippines',
    'New Zealand': 'Nouvelle-Zélande',
    'Chile': 'Chili',
    'Argentina': 'Argentine',
    'Colombia': 'Colombie',
    'Peru': 'Pérou',
    'Venezuela': 'Venezuela',
    'Saudi Arabia': 'Arabie Saoudite',
    'United Arab Emirates': 'Émirats Arabes Unis',
    'Israel': 'Israël',
    'Lebanon': 'Liban',
    'Pakistan': 'Pakistan',
    'Bangladesh': 'Bangladesh',
    'Thailand': 'Thaïlande',
    'Hong Kong': 'Hong Kong',
  },
  en: {
    'Côte d\'Ivoire': 'Ivory Coast',
    'États-Unis': 'United States',
    'Royaume-Uni': 'United Kingdom',
    'Allemagne': 'Germany',
    'Espagne': 'Spain',
    'Italie': 'Italy',
    'Portugal': 'Portugal',
    'Pays-Bas': 'Netherlands',
    'Belgique': 'Belgium',
    'Autriche': 'Austria',
    'Suisse': 'Switzerland',
    'Suède': 'Sweden',
    'Norvège': 'Norway',
    'Danemark': 'Denmark',
    'Finlande': 'Finland',
    'Pologne': 'Poland',
    'République Tchèque': 'Czech Republic',
    'Hongrie': 'Hungary',
    'Roumanie': 'Romania',
    'Grèce': 'Greece',
    'Turquie': 'Turkey',
    'Russie': 'Russia',
    'Japon': 'Japan',
    'Chine': 'China',
    'Inde': 'India',
    'Brésil': 'Brazil',
    'Mexique': 'Mexico',
    'Australie': 'Australia',
    'Afrique du Sud': 'South Africa',
    'Égypte': 'Egypt',
    'Nigéria': 'Nigeria',
    'Kenya': 'Kenya',
    'Corée du Sud': 'South Korea',
    'Thaïlande': 'Thailand',
    'Viêt Nam': 'Vietnam',
    'Indonésie': 'Indonesia',
    'Malaisie': 'Malaysia',
    'Singapour': 'Singapore',
    'Philippines': 'Philippines',
    'Nouvelle-Zélande': 'New Zealand',
    'Chili': 'Chile',
    'Argentine': 'Argentina',
    'Colombie': 'Colombia',
    'Pérou': 'Peru',
    'Venezuela': 'Venezuela',
    'Arabie Saoudite': 'Saudi Arabia',
    'Émirats Arabes Unis': 'United Arab Emirates',
    'Israël': 'Israel',
    'Liban': 'Lebanon',
    'Pakistan': 'Pakistan',
    'Bangladesh': 'Bangladesh',
    'Hong Kong': 'Hong Kong',
  }
};

function translateCountryName(name, targetLanguage) {
  if (targetLanguage === 'fr') {
    return countryTranslations.fr[name] || name;
  } else if (targetLanguage === 'en') {
    return countryTranslations.en[name] || name;
  }
  return name;
}

// ============================================================
// GESTION DE LA LANGUE
// ============================================================

class LanguageManager {
  constructor() {
    this.currentLanguage = this.loadLanguage();
    this.updateUI();
  }

  loadLanguage() {
    // Charger depuis localStorage ou défaut à 'fr'
    const saved = localStorage.getItem('salesAdvisor_language');
    if (saved && translations[saved]) {
      return saved;
    }
    return 'fr';
  }

  setLanguage(lang) {
    if (translations[lang]) {
      this.currentLanguage = lang;
      localStorage.setItem('salesAdvisor_language', lang);
      this.updateUI();
      return true;
    }
    return false;
  }

  toggleLanguage() {
    const newLang = this.currentLanguage === 'fr' ? 'en' : 'fr';
    this.setLanguage(newLang);
  }

  t(key) {
    return translations[this.currentLanguage][key] || translations.fr[key] || key;
  }

  updateUI() {
    // Mettre à jour tous les éléments avec data-i18n
    document.querySelectorAll('[data-i18n]').forEach(el => {
      const key = el.getAttribute('data-i18n');
      el.textContent = this.t(key);
    });

    // Mettre à jour tous les placeholders avec data-i18n-placeholder
    document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
      const key = el.getAttribute('data-i18n-placeholder');
      el.placeholder = this.t(key);
    });

    // Mettre à jour le bouton de langue
    this.updateLanguageButton();
  }

  updateLanguageButton() {
    const langFlag = document.getElementById('langFlag');
    const langText = document.getElementById('langText');
    
    if (this.currentLanguage === 'fr') {
      langFlag.textContent = '🇫🇷';
      langText.textContent = 'FR';
    } else {
      langFlag.textContent = '🇬🇧';
      langText.textContent = 'EN';
    }
  }
}

// Instancier le gestionnaire de langue
const languageManager = new LanguageManager();

// Bouton de changement de langue
document.getElementById('langToggle').addEventListener('click', () => {
  languageManager.toggleLanguage();
});

// ============================================================
// RÉFÉRENCES AUX ÉLÉMENTS DU DOM
// ============================================================
const countryInput  = document.getElementById('countryInput');
const dropdown      = document.getElementById('countryDropdown');
const saleTypeInput = document.getElementById('saleTypeInput');
const form          = document.getElementById('analysisForm');
const submitBtn     = document.getElementById('submitBtn');
const btnText       = document.getElementById('btnText');
const btnLoader     = document.getElementById('btnLoader');
const errorBox      = document.getElementById('errorBox');
const resultSection = document.getElementById('resultSection');

let currentAnalysisData = null;
let debounceTimer = null;
let selectedCountry = '';
let activeCountryIndex = -1;

// ============================================================
// AUTOCOMPLÉTION DES PAYS
// Liste intégrée et filtrée dans le navigateur : recherche instantanée, sans accents,
// en français comme en anglais, et aucune dépendance à une API externe.
// ============================================================

// Codes ISO 2 lettres des pays : la liste est intégrée, aucun appel réseau nécessaire
const COUNTRY_CODES = (
  'AD AE AF AG AI AL AM AO AR AS AT AU AW AX AZ BA BB BD BE BF ' +
  'BG BH BI BJ BL BM BN BO BQ BR BS BT BW BY BZ CA CC CD CF CG ' +
  'CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ ' +
  'EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH ' +
  'GI GL GM GN GP GQ GR GT GU GW GY HK HN HR HT HU ID IE IL IM ' +
  'IN IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ ' +
  'LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML ' +
  'MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI ' +
  'NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW ' +
  'PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN ' +
  'SO SR SS ST SV SX SY SZ TC TD TG TH TJ TK TL TM TN TO TR TT ' +
  'TV TW TZ UA UG US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ' +
  'ZM ZW'
).split(' ');

let selectedIso2 = '';
let currentSuggestions = [];
const regionNameFormatters = {};

// Minuscules, sans accents, apostrophes unifiées : "Côte d’Ivoire" -> "cote d'ivoire"
function normalizeText(text) {
  return (text || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[’‘`]/g, "'")
    .toLowerCase()
    .trim();
}

// Drapeau emoji calculé à partir du code (CI -> 🇨🇮)
function flagFromIso2(code) {
  return String.fromCodePoint(...[...code].map((c) => 0x1F1E6 + c.charCodeAt(0) - 65));
}

// Nom d'un pays dans une langue, fourni par le navigateur (Intl.DisplayNames)
function regionName(code, lang) {
  try {
    regionNameFormatters[lang] = regionNameFormatters[lang] ||
      new Intl.DisplayNames([lang], { type: 'region' });
    const label = regionNameFormatters[lang].of(code);
    return label && label !== code ? label : code;
  } catch {
    return code;
  }
}

// [{ iso2: 'CI', name: nom anglais envoyé au serveur, flag: '🇨🇮' }]
const allCountries = (typeof Intl !== 'undefined' && typeof Intl.DisplayNames === 'function')
  ? COUNTRY_CODES.map((iso2) => ({ iso2, name: regionName(iso2, 'en'), flag: flagFromIso2(iso2) }))
  : [];

function localizedCountryName(country, lang = languageManager.currentLanguage) {
  return country.iso2 ? regionName(country.iso2, lang) : country.name;
}

// Les noms qui commencent par la saisie passent avant ceux qui la contiennent
function searchCountries(query) {
  const nq = normalizeText(query);
  const results = [];
  for (const country of allCountries) {
    const local = normalizeText(localizedCountryName(country));
    const english = normalizeText(country.name);
    let rank = -1;
    if (local.startsWith(nq) || english.startsWith(nq)) rank = 0;
    else if (local.includes(nq) || english.includes(nq)) rank = 1;
    if (rank >= 0) results.push({ country, rank, local });
  }
  results.sort((a, b) => a.rank - b.rank || a.local.localeCompare(b.local));
  return results.slice(0, 10).map((r) => r.country);
}

// Si l'utilisateur a tapé un nom complet sans cliquer sur la liste
function resolveTypedCountry() {
  const typed = normalizeText(countryInput.value);
  if (!typed) return null;
  return allCountries.find((c) =>
    normalizeText(c.name) === typed || normalizeText(localizedCountryName(c)) === typed
  ) || null;
}

function clearSelectedCountry() {
  selectedCountry = '';
  selectedIso2 = '';
}

countryInput.addEventListener('input', () => {
  const q = countryInput.value.trim();
  clearSelectedCountry();
  countryInput.removeAttribute('aria-activedescendant');

  if (q.length < 2) {
    hideDropdown();
    return;
  }

  if (allCountries.length) {
    renderDropdown(searchCountries(q));
  } else {
    fetchCountries(q); // secours : navigateur très ancien sans Intl.DisplayNames
  }
});

// Secours : recherche côté serveur (ancien navigateur uniquement)
async function fetchCountries(q) {
  try {
    const res = await fetch(`/api/countries/search?q=${encodeURIComponent(q)}`);
    renderDropdown(await res.json());
  } catch {
    hideDropdown();
  }
}

function renderDropdown(countries) {
  dropdown.replaceChildren();
  activeCountryIndex = -1;
  currentSuggestions = countries;

  if (!countries.length) {
    hideDropdown();
    return;
  }

  countries.forEach((country, index) => {
    const li = document.createElement('li');
    li.id = `country-option-${index}`;
    li.setAttribute('role', 'option');
    li.setAttribute('aria-selected', 'false');

    const flag = document.createElement('span');
    flag.textContent = country.flag || '';

    const name = document.createElement('span');
    name.textContent = localizedCountryName(country);

    li.append(flag, name);

    li.addEventListener('mousedown', (event) => {
      event.preventDefault();
      selectCountry(country);
    });

    dropdown.appendChild(li);
  });

  dropdown.classList.remove('hidden');
  countryInput.setAttribute('aria-expanded', 'true');
}

function hideDropdown() {
  dropdown.classList.add('hidden');
  countryInput.setAttribute('aria-expanded', 'false');
  countryInput.removeAttribute('aria-activedescendant');
  activeCountryIndex = -1;
}

function selectCountry(country) {
  countryInput.value = localizedCountryName(country);
  selectedCountry = country.name;        // nom anglais, utilisé par le serveur
  selectedIso2 = country.iso2 || '';     // code précis (ex. "CI")
  hideDropdown();
}

function setActiveCountry(index) {
  const options = dropdown.querySelectorAll('[role="option"]');
  if (!options.length) return;

  activeCountryIndex = (index + options.length) % options.length;
  options.forEach((option, optionIndex) => {
    const isActive = optionIndex === activeCountryIndex;
    option.classList.toggle('active', isActive);
    option.setAttribute('aria-selected', String(isActive));
  });

  const activeOption = options[activeCountryIndex];
  countryInput.setAttribute('aria-activedescendant', activeOption.id);
  activeOption.scrollIntoView({ block: 'nearest' });
}

countryInput.addEventListener('keydown', (event) => {
  if (dropdown.classList.contains('hidden')) return;

  if (event.key === 'ArrowDown') {
    event.preventDefault();
    setActiveCountry(activeCountryIndex + 1);
  } else if (event.key === 'ArrowUp') {
    event.preventDefault();
    setActiveCountry(activeCountryIndex - 1);
  } else if (event.key === 'Enter' && activeCountryIndex >= 0) {
    event.preventDefault();
    selectCountry(currentSuggestions[activeCountryIndex]);
  } else if (event.key === 'Escape') {
    hideDropdown();
  }
});

document.addEventListener('click', (e) => {
  if (!e.target.closest('.form-group')) hideDropdown();
});

countryInput.addEventListener('blur', () => {
  setTimeout(hideDropdown, 150);
});

// ============================================================
// SOUMISSION DU FORMULAIRE
// ============================================================

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  hideError();

  // Pays choisi dans la liste, sinon on essaie de reconnaître le nom tapé (FR ou EN)
  let country = selectedCountry;
  let countryIso2 = selectedIso2;
  if (!country) {
    const typedMatch = resolveTypedCountry();
    if (typedMatch) {
      country = typedMatch.name;
      countryIso2 = typedMatch.iso2 || '';
    } else {
      country = countryInput.value.trim();
    }
  }  const saleType = saleTypeInput.value.trim();
  const language = languageManager.currentLanguage; // Récupérer la langue courante

  const prompt = `Analyse le type de vente "${saleType}" pour le pays suivant.`;

  if (!country || !saleType) {
    showError(languageManager.t('error_missing_fields'));
    return;
  }

  // Vérification des sujets sensibles avant envoi
  const BLOCKED_KEYWORDS = [
    'arme', 'armes', 'weapon', 'weapons', 'gun', 'guns', 'munition',
    'drogue', 'drug', 'drugs', 'narcotique', 'cocaine', 'heroine',
    'explosif', 'explosive', 'bombe', 'bomb',
    'trafic humain', 'human trafficking', 'prostitution',
  ];
  const saleTypeLower = saleType.toLowerCase();
  if (BLOCKED_KEYWORDS.some(kw => saleTypeLower.includes(kw))) {
    showError("Ce type de vente touche à un domaine illégal ou sensible et ne peut pas être analysé.");
    return;
  }

  setLoading(true);
  resultSection.classList.add('hidden');
  currentAnalysisData = null;
  if (typeof setPdfStatus === 'function') setPdfStatus('');

  // Après 10s sans réponse, on avertit l'utilisateur du cold start Render
  const slowTimer = setTimeout(() => {
    btnText.textContent = languageManager.t('form_loading_slow');
  }, 10000);

  // Timeout de 20s pour la création de la session de paiement
  const controller = new AbortController();
  const hardTimeout = setTimeout(() => controller.abort(), 20000);

  try {
    // --- Étape 1 : créer la session de checkout SasPay ---
    const appBaseUrl = window.location.origin;

    const res = await fetch('/api/create-payment', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
      body: JSON.stringify({
        country_name: country,
        country_iso2: countryIso2 || undefined,
        sale_type: saleType,
        language: language,
        app_base_url: appBaseUrl,
      })
    });

    const data = await res.json();

    if (!res.ok) throw new Error(data.detail || languageManager.t('error_server'));

    // --- Étape 2 : rediriger vers la page de paiement SasPay ---
    // L'utilisateur paie, SasPay redirige ensuite vers /payment/success?payment_id=...
    // puis le backend redirige vers /?result_id=... que l'étape 5 traitera.
    clearTimeout(slowTimer);
    clearTimeout(hardTimeout);
    setLoading(false);
    window.location.href = data.checkout_url;

  } catch (err) {
    if (err.name === 'AbortError') {
      showError('La requête a expiré. Le serveur met trop de temps à répondre. Réessayez.');
    } else {
      showError(err.message);
    }
    clearTimeout(slowTimer);
    clearTimeout(hardTimeout);
    setLoading(false);
  }
});

// ============================================================
// AFFICHAGE DES RÉSULTATS
// ============================================================

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function renderResult(data) {
  const { country, sale_type, analysis } = data;

  const locale = languageManager.currentLanguage === 'fr' ? 'fr-FR' : 'en-US';
  const population = typeof country.population === 'number' ? country.population : 0;

  setText('countryFlag',    country.flag || '🌍');

  // Afficher le nom du pays dans la langue courante via iso2 (Intl.DisplayNames)
  const lang = languageManager.currentLanguage;
  let displayName = country.name || '';
  if (country.iso2) {
    try {
      displayName = regionName(country.iso2, lang) || translateCountryName(country.name, lang) || country.name;
    } catch {
      displayName = translateCountryName(country.name, lang) || country.name;
    }
  } else if (lang === 'fr') {
    displayName = translateCountryName(country.name, 'fr') || country.name;
  }
  setText('countryName',    displayName);
  setText('countryOfficial', displayName);
  setText('metaRegion', country.subregion && country.subregion !== country.region
    ? `${country.region || ''} — ${country.subregion}`
    : country.region || 'N/A');
  setText('metaCapital',    country.capital || 'N/A');
  setText('metaPopulation', population.toLocaleString(locale));

  // Langues : dérivées du code ISO2 du pays via une table statique + Intl.DisplayNames
  const COUNTRY_LANGS = {
    MA:'ar,fr,ber', CI:'fr', SN:'fr,wo', ML:'fr,bm', BF:'fr', GN:'fr',
    TG:'fr', BJ:'fr', NE:'fr', CM:'fr,en', CD:'fr', CG:'fr', GA:'fr',
    MG:'fr,mg', MU:'fr,en', DJ:'fr,ar', KM:'ar,fr', RW:'rw,fr,en',
    BI:'fr,rn', TN:'ar,fr', DZ:'ar,fr', LY:'ar', EG:'ar', SD:'ar',
    MR:'ar,fr', SO:'so,ar', ET:'am', ER:'ti,ar', KE:'sw,en', TZ:'sw,en',
    UG:'en,sw', ZA:'zu,xh,af,en', NG:'en,ha,yo,ig', GH:'en', SL:'en',
    LR:'en', GM:'en', CV:'pt', ST:'pt', GW:'pt', AO:'pt', MZ:'pt',
    ZW:'en,sn,nd', ZM:'en', MW:'en,ny', LS:'en,st', BW:'en,tn',
    SZ:'en,ss', NA:'en,af', PH:'en,fil', ID:'id', MY:'ms', VN:'vi',
    TH:'th', KH:'km', MM:'my', LA:'lo', SG:'en,ms,zh,ta',
    CN:'zh', JP:'ja', KR:'ko', MN:'mn', IN:'hi,en', PK:'ur,en',
    BD:'bn', LK:'si,ta', NP:'ne', BT:'dz', AF:'ps,fa',
    IR:'fa', IQ:'ar,ku', SY:'ar', LB:'ar,fr', JO:'ar', SA:'ar',
    YE:'ar', OM:'ar', AE:'ar', KW:'ar', BH:'ar', QA:'ar',
    TR:'tr', GE:'ka', AM:'hy', AZ:'az', KZ:'kk,ru', UZ:'uz',
    TM:'tk', KG:'ky', TJ:'tg', RU:'ru', UA:'uk', PL:'pl',
    CZ:'cs', SK:'sk', HU:'hu', RO:'ro', BG:'bg', RS:'sr',
    HR:'hr', BA:'bs,sr,hr', SI:'sl', ME:'sr', MK:'mk',
    AL:'sq', GR:'el', DE:'de', AT:'de', CH:'de,fr,it',
    FR:'fr', BE:'nl,fr,de', LU:'lb,fr,de', NL:'nl',
    GB:'en', IE:'en,ga', ES:'es', PT:'pt', IT:'it', MT:'mt,en',
    SE:'sv', NO:'no', DK:'da', FI:'fi,sv', IS:'is', EE:'et',
    LV:'lv', LT:'lt', BY:'be,ru', MD:'ro', US:'en', CA:'en,fr',
    MX:'es', GT:'es', BZ:'en', HN:'es', SV:'es', NI:'es',
    CR:'es', PA:'es', CU:'es', JM:'en', HT:'fr,ht', DO:'es',
    CO:'es', VE:'es', EC:'es', PE:'es', BO:'es', CL:'es',
    AR:'es', UY:'es', PY:'es,gn', BR:'pt', GY:'en', SR:'nl',
    AU:'en', NZ:'en', FJ:'en,fj', PG:'en,tpi', TO:'en,to',
    WS:'sm,en', KI:'en', NR:'en,na', TV:'en', VU:'bi,en,fr',
  };
  const langCodes = (COUNTRY_LANGS[country.iso2] || '').split(',').filter(Boolean);
  const langDisplay = langCodes.length
    ? langCodes.map(l => {
        try { return new Intl.DisplayNames([languageManager.currentLanguage], { type: 'language' }).of(l) || l; }
        catch { return l; }
      }).join(', ')
    : (country.languages && country.languages.length
        ? country.languages.map(l => {
            try { return new Intl.DisplayNames([languageManager.currentLanguage], { type: 'language' }).of(l) || l; }
            catch { return l; }
          }).join(', ')
        : 'N/A');
  setText('metaLanguages', langDisplay);
  // Monnaie : traduire le code ISO 4217 (MAD → "Dirham marocain" en FR)
  const currencyDisplay = (country.currencies || []).map(code => {
    try {
      const dn = new Intl.DisplayNames([languageManager.currentLanguage], { type: 'currency' });
      return dn.of(code) || code;
    } catch { return code; }
  }).join(', ') || 'N/A';
  setText('metaCurrencies', currencyDisplay);
  setText('saleTypeLabel',  sale_type || '');

  animateCircle('successArc', analysis.success_rate);
  animateCircle('failureArc', analysis.failure_rate);
  setText('successValue', `${analysis.success_rate}%`);
  setText('failureValue', `${analysis.failure_rate}%`);

  const badge = document.getElementById('favorableBadge');
  if (badge) {
    if (analysis.favorable) {
      badge.textContent = languageManager.t('result_favorable_yes');
      badge.className = 'favorable-badge yes';
    } else {
      badge.textContent = languageManager.t('result_favorable_no');
      badge.className = 'favorable-badge no';
    }
  }

  setText('analysisText',       analysis.analysis || '');
  setText('recommendationText', analysis.recommendation || '');

  renderList('opportunitiesList', analysis.opportunities || []);
  renderList('risksList',         analysis.risks || []);
  renderList('factorsList',       analysis.key_factors || []);

  resultSection.classList.remove('hidden');
  resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderList(id, items) {
  const ul = document.getElementById(id);
  ul.replaceChildren();

  items.forEach((item) => {
    const li = document.createElement('li');
    li.textContent = String(item);
    ul.appendChild(li);
  });
}

// ============================================================
// ANIMATION DES CERCLES SVG
// ============================================================
function animateCircle(arcId, percent) {
  const circ = 2 * Math.PI * 50;
  const arc = document.getElementById(arcId);

  arc.style.strokeDasharray  = circ;
  arc.style.strokeDashoffset = circ;

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      arc.style.strokeDashoffset = circ - (circ * percent / 100);
    });
  });
}

// ============================================================
// FONCTIONS UTILITAIRES
// ============================================================

function setLoading(state) {
  submitBtn.disabled = state;
  btnText.textContent = state ? languageManager.t('form_loading_btn') : languageManager.t('form_submit_btn');
  btnLoader.classList.toggle('hidden', !state);
}

function showError(msg) {
  errorBox.textContent = `⚠️ ${msg}`;
  errorBox.classList.remove('hidden');
}

function hideError() {
  errorBox.classList.add('hidden');
}

// ============================================================
// TÉLÉCHARGEMENT DU RAPPORT PDF
// ============================================================
const pdfBtn     = document.getElementById('pdfBtn');
const pdfBtnText = document.getElementById('pdfBtnText');
const pdfStatus  = document.getElementById('pdfStatus');

function setPdfStatus(message, type = '') {
  pdfStatus.textContent = message;
  pdfStatus.className = `pdf-status ${type}`.trim();
}

pdfBtn.addEventListener('click', async () => {
  if (!currentAnalysisData) return;

  pdfBtn.disabled = true;
  pdfBtnText.textContent = languageManager.t('pdf_preparing');
  setPdfStatus(languageManager.t('pdf_generating'));

  try {
    const res = await fetch('/api/download-pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      // On envoie la langue courante pour que le PDF soit dans la même langue que l'écran
      body: JSON.stringify({ ...currentAnalysisData, language: languageManager.currentLanguage })
    });

    if (!res.ok) {
      let detail = languageManager.t('error_pdf_generation');
      try { detail = (await res.json()).detail || detail; } catch {}
      throw new Error(detail);
    }

    const blob = await res.blob();
    if (!blob.size) throw new Error(languageManager.t('error_pdf_empty'));
    if (!(res.headers.get('Content-Type') || '').includes('application/pdf')) {
      throw new Error(languageManager.t('error_pdf_invalid'));
    }

    // Déclenche le téléchargement du fichier reçu
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const countryName = (currentAnalysisData.country?.name || 'rapport').replace(/[^\w-]+/g, '_');
    link.href = url;
    link.download = `analyse_${countryName}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);

    setPdfStatus(languageManager.t('pdf_success'), 'success');
  } catch (err) {
    setPdfStatus(`${languageManager.t('pdf_failed')}${err.message}`, 'error');
  } finally {
    pdfBtn.disabled = false;
    pdfBtnText.textContent = languageManager.t('pdf_download_btn');
  }
});


// ============================================================
// RETOUR APRÈS PAIEMENT SASPAY
// Au chargement de la page, on inspecte l'URL :
//   - ?result_id=<uuid>  → paiement confirmé, on récupère le résultat
//   - ?payment_error=... → quelque chose a échoué, on affiche un message
// ============================================================

(async function handlePaymentReturn() {
  const params = new URLSearchParams(window.location.search);
  const resultId     = params.get('result_id');
  const paymentError = params.get('payment_error');

  // Rien dans l'URL : chargement normal, on ne fait rien
  if (!resultId && !paymentError) return;

  // Nettoyer l'URL sans recharger la page (évite le re-fetch au refresh)
  history.replaceState({}, '', window.location.pathname);

  if (paymentError) {
    const messages = {
      session_expired: languageManager.currentLanguage === 'fr'
        ? 'Votre paiement a été effectué mais la session a expiré. Votre analyse sera effectuée gratuitement — contactez-nous en précisant votre type de vente et le pays.'
        : 'Your payment was received but the session expired. Your analysis will be provided for free — please contact us with your sale type and country.',
      not_paid: languageManager.currentLanguage === 'fr'
        ? 'Paiement non confirmé. Veuillez réessayer.'
        : 'Payment not confirmed. Please try again.',
      country_error: languageManager.currentLanguage === 'fr'
        ? 'Erreur lors de la récupération des données pays. Réessayez.'
        : 'Error fetching country data. Please try again.',
      analysis_error: languageManager.currentLanguage === 'fr'
        ? 'Erreur lors de l\'analyse. Votre paiement a bien été pris en compte — réessayez ou contactez-nous.'
        : 'Analysis error. Your payment was received — please retry or contact us.',
    };
    showError(messages[paymentError] || (languageManager.currentLanguage === 'fr'
      ? 'Une erreur est survenue après le paiement.'
      : 'An error occurred after payment.'));
    return;
  }

  // --- result_id présent : vérifier d'abord sessionStorage (mis par loading.html) ---
  setLoading(true);
  resultSection.classList.add('hidden');

  const cached = sessionStorage.getItem('pendingResult');
  if (cached) {
    // Résultat déjà chargé par la page de chargement : affichage immédiat
    sessionStorage.removeItem('pendingResult');
    try {
      const data = JSON.parse(cached);
      renderResult(data);
      currentAnalysisData = data;
    } catch {
      showError(languageManager.t('error_server'));
    }
    setLoading(false);
    return;
  }

  // Fallback : appel réseau si sessionStorage vide (ex: retour direct sur l'URL)
  const controller = new AbortController();
  const hardTimeout = setTimeout(() => controller.abort(), 30000);

  try {
    const res = await fetch(`/api/result/${encodeURIComponent(resultId)}`, {
      signal: controller.signal,
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || languageManager.t('error_server'));
    }

    renderResult(data);
    currentAnalysisData = data;

  } catch (err) {
    if (err.name === 'AbortError') {
      showError(languageManager.currentLanguage === 'fr'
        ? 'La requête a expiré. Veuillez réessayer.'
        : 'Request timed out. Please try again.');
    } else {
      showError(err.message);
    }
  } finally {
    clearTimeout(hardTimeout);
    setLoading(false);
  }
})();
