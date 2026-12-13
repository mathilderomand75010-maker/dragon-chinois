// Langues des parents : les explications, consignes, traductions et voix passent dans la langue choisie.
// Pour ajouter une langue : une ligne ici, un fichier langues/xx.js (TRADUCTIONS + SONS_LANGUE), et ses sons dans sons/xx_*.mp3.
var LANGUES = {
  fr: { nom: 'Français', drapeau: '🇫🇷', code: 'fr-FR', voix: 'fr-FR-VivienneMultilingualNeural' },
  en: { nom: 'English', drapeau: '🇬🇧', code: 'en-GB', voix: 'en-GB-SoniaNeural' },
  es: { nom: 'Español', drapeau: '🇪🇸', code: 'es-ES', voix: 'es-ES-ElviraNeural' },
  pt: { nom: 'Português', drapeau: '🇵🇹', code: 'pt-PT', voix: 'pt-PT-RaquelNeural' },
  ar: { nom: 'العربية', drapeau: '🇸🇦', code: 'ar-SA', voix: 'ar-SA-ZariyahNeural', rtl: true },
  zh: { nom: '中文', drapeau: '🇨🇳', code: 'zh-CN', voix: 'zh-CN-XiaoxiaoNeural' },
  ja: { nom: '日本語', drapeau: '🇯🇵', code: 'ja-JP', voix: 'ja-JP-NanamiNeural' }
};
var LANGUE_PARENTS = (function () { try { var l = JSON.parse(localStorage.getItem('dragon_parents')); return LANGUES[l] ? l : 'fr'; } catch (e) { return 'fr'; } })();
var TRADUCTIONS = {}, SONS_LANGUE = [];
if (LANGUE_PARENTS !== 'fr') document.write('<script src="langues/' + LANGUE_PARENTS + '.js"><\/script>');
