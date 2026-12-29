#!/usr/bin/env python3
# Construit Dragon Chinois à partir de outils/lecons.json :
#  1. met les leçons, le vocabulaire et les petits morceaux des poèmes dans index.html
#  2. fabrique les sons manquants avec Microsoft Azure (clé dans la variable AZURE_SPEECH_KEY, jamais dans l'appli)
#     Sans clé : les sons manquants sont dits par la voix du téléphone, en attendant.
#  3. récupère les dessins 3D Fluent Emoji (licence MIT) manquants
#  4. écrit traits/donnees.js (ordre des traits, hanzi-writer-data, licence Arphic) si HANZI_DATA est donné
#  5. écrit sw.js (fichiers gardés sur le téléphone pour marcher sans internet) et version.txt
# Usage : python3 outils/construire.py   (depuis le dossier de l'appli)
#         HANZI_DATA=/chemin/vers/hanzi-writer-data AZURE_SPEECH_KEY=... python3 outils/construire.py
import hashlib, json, os, re, shutil, subprocess, sys, unicodedata
from xml.sax.saxutils import escape

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGION = os.environ.get('AZURE_SPEECH_REGION', 'francecentral')
VOIX = {'fr': ('fr-FR', 'fr-FR-VivienneMultilingualNeural', '0%'), 'zh': ('zh-CN', 'zh-CN-XiaoxiaoNeural', '0%')}
PONCT = re.compile(r'[，。！？、：；“”「」《》,.!?:;"]')
est_hanzi = lambda c: '一' <= c <= '鿿'

def cle_son(texte, lang):
    x = 0x811c9dc5
    b = texte.encode('utf-16-le')
    for i in range(0, len(b), 2):
        x ^= b[i] | (b[i + 1] << 8)
        x = (x * 0x01000193) & 0xffffffff
    return f'{lang}_{x:08x}'

def js_const(html, nom):
    m = re.search(r'^const ' + nom + r' = (.*?);$', html, re.M)
    return json.loads(m.group(1))

def textes(lecons, html):
    t = set()
    for fr, zh in js_const(html, 'CONSIGNES_ZH').items():
        t.add(('fr', fr)); t.add(('zh', zh))
    for s in js_const(html, 'ECRANS_LUS'):
        t.add(('fr', s))
    for lang_q in re.findall(r"""parler\((["'])(.*?)\1""", html):
        s = lang_q[1]
        t.add(('zh' if any(est_hanzi(c) for c in s) else 'fr', s))
    for s in ['Bravo ! Un nouvel autocollant pour ton album.', 'Ton dragon a grandi !', 'Tu as gagné un nouveau badge !',
              "Oups ! La bonne réponse, c'est :", 'Donne au dragon le bon caractère.', 'Écoute, et donne au dragon le bon dessin.']:
        t.add(('fr', s))
    return t | textes_lecons(lecons)

def textes_lecons(lecons):
    t = set()
    for l in lecons:
        for m in l['mots'] + l.get('vocab', []):
            t.add(('zh', m['hanzi'])); t.add(('fr', m['fr']))
        for v in l['poeme']['lignes']:
            t.add(('zh', PONCT.sub(' ', v['hanzi']))); t.add(('fr', v['fr']))
            for h, py, fr in v['morceaux']:
                t.add(('zh', h)); t.add(('fr', fr))
    return t

def ssml(texte, lang):
    loc, voix, vitesse = VOIX[lang]
    return (f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{loc}">'
            f'<voice name="{voix}"><prosody rate="{vitesse}">{escape(texte)}</prosody></voice></speak>')

def fabriquer_sons(liste):
    cle = os.environ.get('AZURE_SPEECH_KEY')
    dossier = os.path.join(ICI, 'sons')
    os.makedirs(dossier, exist_ok=True)
    manquants = [(lang, t) for lang, t in sorted(liste) if not os.path.exists(os.path.join(dossier, cle_son(t, lang) + '.mp3'))]
    if manquants and not cle:
        print(f'  ⚠️ {len(manquants)} sons manquants (pas de clé AZURE_SPEECH_KEY) : voix du téléphone en attendant.')
    elif manquants:
        for k, (lang, t) in enumerate(manquants):
            sortie = os.path.join(dossier, cle_son(t, lang) + '.mp3')
            r = subprocess.run(['curl', '-s', '-f', '--retry', '4', '--retry-all-errors', '-X', 'POST',
                                f'https://{REGION}.tts.speech.microsoft.com/cognitiveservices/v1',
                                '-H', f'Ocp-Apim-Subscription-Key: {cle}',
                                '-H', 'Content-Type: application/ssml+xml',
                                '-H', 'X-Microsoft-OutputFormat: audio-24khz-48kbitrate-mono-mp3',
                                '-H', 'User-Agent: dragon-chinois',
                                '--data-binary', '@-', '-o', sortie], input=ssml(t, lang).encode('utf-8'))
            if r.returncode or os.path.getsize(sortie) < 500:
                if os.path.exists(sortie): os.remove(sortie)
                sys.exit(f'Échec Azure pour {lang}: {t!r}')
            print(f'  son {k + 1}/{len(manquants)} {lang}: {t}')
    garder = {cle_son(t, lang) + '.mp3' for lang, t in liste}
    panda = {cle_son(t, lang) + '.mp3' for lang, t in contenu_panda()}
    for f in os.listdir(dossier):
        if f in panda and f not in garder: os.remove(os.path.join(dossier, f))
    return sorted(f[:-4] for f in os.listdir(dossier) if f[:3] in ('fr_', 'zh_'))

def contenu_panda():
    # Les textes des leçons de Petit Panda (outils/panda_reference.html) : leurs sons ne servent pas à Dragon Chinois
    h = open(os.path.join(ICI, 'outils', 'panda_reference.html'), encoding='utf-8').read()
    t = set()
    bloc = re.search(r'^const LECONS = \[\n(.*?)^\];$', h, re.S | re.M).group(1)
    for hz in re.findall(r'hanzi:"([^"]+)"', bloc): t.add(('zh', hz)); t.add(('zh', PONCT.sub(' ', hz)))
    for fr in re.findall(r'fr:"([^"]+)"', bloc): t.add(('fr', fr))
    for v in json.loads(re.search(r'^const VOCAB = (\[\n.*?^\]);$', h, re.S | re.M).group(1).replace(',\n]', '\n]')):
        for m in v: t.add(('zh', m['hanzi'])); t.add(('fr', m['fr']))
    for k, v in js_const(h, 'TRAD_MORCEAUX').items(): t.add(('zh', k)); t.add(('fr', v))
    return t

# ---------- dessins ----------
def graphemes(chaines):
    js = ("const s=new Intl.Segmenter();const r=new Set();for(const t of JSON.parse(process.argv[1]))for(const x of s.segment(t))r.add(x.segment);"
          "console.log(JSON.stringify([...r].map(g=>[g,[...g].map(c=>c.codePointAt(0)).filter(c=>c!==0xfe0f).map(c=>c.toString(16)).join('-')])))")
    return json.loads(subprocess.check_output(['node', '-e', js, json.dumps(chaines)]))

NOMS = {'👈': 'Backhand index pointing left', '👉': 'Backhand index pointing right', '💨': 'Dashing away',
        '🥵': 'Hot face', '🥶': 'Cold face', '🫵': 'Index pointing at the viewer', '🈶': 'Japanese not free of charge button',
        '👨‍👩‍👧': 'Family man, woman, girl', '🧑‍🏫': 'Teacher', '👨‍🌾': 'Man farmer', '🌬️': 'Wind face', '🪷': 'Lotus',
        '🕛': 'Twelve oclock', '🕐': 'One oclock', '⏪': 'Fast reverse button', '🔙': 'Back arrow', '📥': 'Inbox tray', '📤': 'Outbox tray',
        '🛤️': 'Railway track', '🌫️': 'Fog', '⛩️': 'Shinto shrine', '🏘️': 'Houses', '🏞️': 'National park', '🛏️': 'Bed', '🌇': 'Sunset', '🤫': 'Shushing face', '🤷': 'Person shrugging', '🕊️': 'Dove',
        '🥁': 'Drum', '🙏': 'Folded hands', '😍': 'Smiling face with heart-eyes', '🧵': 'Thread', '🔒': 'Locked', '👋': 'Waving hand', '🙅': 'Person gesturing no', '🔊': 'Speaker high volume',
        '💤': 'Zzz', '🌕': 'Full moon', '👥': 'Busts in silhouette', '🕵️': 'Detective', '🧑‍🤝‍🧑': 'People holding hands', '🙋': 'Person raising hand',
        '🗨️': 'Left speech bubble', '📛': 'Name badge', '🫴': 'Palm up hand', '🤲': 'Palms up together', '🧍': 'Person standing', '🤸': 'Person cartwheeling',
        '💃': 'Woman dancing', '🛶': 'Canoe', '🧱': 'Brick', '🪁': 'Kite', '🍽️': 'Fork and knife with plate', '♨️': 'Hot springs', '🫘': 'Beans', '🟰': 'Heavy equals sign', '0️⃣': 'Keycap 0', '🌗': 'Last quarter moon', '🛎️': 'Bellhop bell', '🛋️': 'Couch and lamp', '🧭': 'Compass', '🚩': 'Triangular flag', '📣': 'Megaphone', '📢': 'Loudspeaker', '🏓': 'Ping pong',
        '🎁': 'Wrapped gift', '👫': 'Woman and man holding hands', '🆕': 'New button', '🥇': '1st place medal', '👇': 'Backhand index pointing down',
        '↩️': 'Right arrow curving left', '🗓️': 'Spiral calendar', '↔️': 'Left-right arrow', '🟥': 'Red square', '🛒': 'Shopping cart', '💯': 'Hundred points', '⚖️': 'Balance scale', '🏔️': 'Snow-capped mountain', '🎣': 'Fishing pole', '🧧': 'Red envelope', '🔚': 'End arrow', '⌛': 'Hourglass done',
        '✔️': 'Check mark', '♻️': 'Recycling symbol', '♾️': 'Infinity', '🧩': 'Puzzle piece', '🔀': 'Shuffle tracks button', '⏭️': 'Next track button',
        '🔤': 'Input latin letters', '🔂': 'Repeat single button', '📶': 'Antenna bars', '📩': 'Envelope with arrow', '🧊': 'Ice', '🏀': 'Basketball',
        '🏋️': 'Person lifting weights', '💥': 'Collision', '🛑': 'Stop sign', '⏩': 'Fast-forward button', '👟': 'Running shoe', '😰': 'Anxious face with sweat',
        '🥰': 'Smiling face with hearts', '🍶': 'Sake', '🏃‍♀️': 'Woman running', '🏊': 'Person swimming', '🫂': 'People hugging', '🪴': 'Potted plant', '🧑‍🍼': 'Person feeding baby', '👢': 'Womans boot', '👐': 'Open hands', '👊': 'Oncoming fist', '🚧': 'Construction', '🏰': 'Castle', '😶‍🌫️': 'Face in clouds', '😓': 'Downcast face with sweat', '☺️': 'Smiling face', '🗿': 'Moai', '🦯': 'White cane', '↗️': 'Up-right arrow', '🌏': 'Globe showing asia-australia', '😵‍💫': 'Face with spiral eyes', '🗡️': 'Dagger', '🥉': '3rd place medal', '🖋️': 'Fountain pen', '🖌️': 'Paintbrush', '🧎': 'Person kneeling', '🙇‍♀️': 'Woman bowing', '🧓': 'Older person', '🍆': 'Eggplant', '🥷': 'Ninja', '💘': 'Heart with arrow', '⏸️': 'Pause button', '🟣': 'Purple circle', '👹': 'Ogre', '🖐️': 'Hand with fingers splayed', '🏏': 'Cricket game', '🏃‍♂️': 'Man running', '🤦': 'Person facepalming', '🥺': 'Pleading face', '🔐': 'Locked with key', '🤯': 'Exploding head', '👩‍🍳': 'Woman cook', '🙇': 'Person bowing', '🈁': 'Japanese here button', '☑️': 'Check box with check', '❗': 'Red exclamation mark', '👩‍🦳': 'Woman white hair', '👰': 'Person with veil', '👩‍🦱': 'Woman curly hair', '🤵‍♂️': 'Man in tuxedo', '🆓': 'Free button', '📈': 'Chart increasing', '🥳': 'Partying face', '🚶‍♀️': 'Woman walking', '🧍‍♀️': 'Woman standing', '🛌': 'Person in bed', '😮‍💨': 'Face exhaling', '👨‍🏫': 'Man teacher', '➖': 'Minus', '📉': 'Chart decreasing', '⛈️': 'Cloud with lightning and rain', '🌦️': 'Sun behind rain cloud', '🤪': 'Zany face', '🤨': 'Face with raised eyebrow', '🤞': 'Crossed fingers', '👓': 'Glasses', '🧂': 'Salt', '🌍': 'Globe showing europe-africa', '☝️': 'Index pointing up', '🔝': 'Top arrow', '🚶‍♂️': 'Man walking', '⏯️': 'Play or pause button', '⚠️': 'Warning', '🌑': 'New moon', '🧑‍💼': 'Office worker', '💵': 'Dollar banknote', '👨‍⚖️': 'Man judge', '🔎': 'Magnifying glass tilted right', '🧶': 'Yarn', '🌪️': 'Tornado', '👽': 'Alien', '🤩': 'Star-struck', '😤': 'Face with steam from nose', '👏': 'Clapping hands', '🏚️': 'Derelict house', '🤽': 'Person playing water polo'}

def noms_fluent(g):
    cps = [ord(c) for c in g if ord(c) != 0xfe0f]
    noms = [NOMS[g]] if g in NOMS else []
    if len(cps) == 2 and cps[1] == 0x20e3:
        noms.append(f'Keycap {chr(cps[0])}')
    if len(cps) == 1:
        try: n = unicodedata.name(chr(cps[0])).lower()
        except ValueError: return noms
        base = n[0].upper() + n[1:]
        noms += [base, base.replace(' face', ''), base.replace('-', ' ')]
    return list(dict.fromkeys(noms))

def recuperer_dessins(chaines):
    dossier = os.path.join(ICI, 'images')
    os.makedirs(dossier, exist_ok=True)
    ok = []
    for g, code in graphemes(chaines):
        if not any(ord(c) > 0x2000 for c in g): continue
        dest = os.path.join(dossier, code + '.webp')
        if os.path.exists(dest): ok.append(code); continue
        for nom in noms_fluent(g):
            f1 = nom.lower().replace(',', '').replace(' ', '_').replace(':', '')
            f2 = f1.replace('-', '_')
            for chemin in (f'{nom}/3D/{f1}_3d.png', f'{nom}/3D/{f2}_3d.png', f'{nom}/Default/3D/{f1}_3d_default.png', f'{nom}/Default/3D/{f2}_3d_default.png'):
                url = 'https://raw.githubusercontent.com/microsoft/fluentui-emoji/main/assets/' + chemin.replace(' ', '%20').replace(',', '%2C')
                tmp = '/tmp/dessin.png'
                if subprocess.run(['curl', '-s', '-f', '-o', tmp, url]).returncode == 0:
                    from PIL import Image
                    Image.open(tmp).convert('RGBA').resize((128, 128), Image.LANCZOS).save(dest, 'WEBP', quality=82)
                    ok.append(code); print('  dessin', g, nom); break
            if os.path.exists(dest): break
        else:
            print('  pas de dessin pour', g, code)
    # on garde tous les dessins (l'interface en utilise beaucoup)
    return sorted(f[:-5] for f in os.listdir(dossier) if f.endswith('.webp'))

# ---------- tracés des caractères ----------
def ecrire_traits(lecons):
    src = os.environ.get('HANZI_DATA')
    if not src:
        print('  (tracés inchangés : HANZI_DATA non donné)'); return
    cars = sorted({c for l in lecons for m in l['mots'] + l.get('vocab', []) for c in m['hanzi'] if est_hanzi(c)})
    traits, manque = {}, []
    for c in cars:
        f = os.path.join(src, c + '.json')
        if os.path.exists(f):
            d = json.load(open(f, encoding='utf-8')); traits[c] = {'strokes': d['strokes'], 'medians': d['medians']}
        else: manque.append(c)
    if manque: print('  pas de tracé pour', ''.join(manque))
    with open(os.path.join(ICI, 'traits', 'donnees.js'), 'w', encoding='utf-8') as f:
        f.write('// Tracés des caractères : Make Me a Hanzi / hanzi-writer-data (licence Arphic Public License, voir LICENCE-traits-ARPHIC.txt)\n')
        f.write('const TRAITS = ' + json.dumps(traits, ensure_ascii=False, separators=(',', ':')) + ';\n')

def main():
    lecons = json.load(open(os.path.join(ICI, 'outils', 'lecons.json'), encoding='utf-8'))
    p = os.path.join(ICI, 'index.html')
    html = open(p, encoding='utf-8').read()
    # LECONS : la première fois c'est un long bloc écrit à la main
    html = re.sub(r'^const LECONS = \[\n.*?^\];$', '/*LECONS*/', html, count=1, flags=re.S | re.M)
    html = re.sub(r'^const VOCAB = \[\n.*?^\];$', '/*VOCAB*/', html, count=1, flags=re.S | re.M)
    def remplace(motif, nouveau):
        global_html = html
        assert re.search(motif, global_html, flags=re.M), motif
        return re.sub(motif, lambda m: nouveau, global_html, count=1, flags=re.M)
    app = [{'titre': l['titre'], 'hsk': l.get('hsk', 1), 'mots': l['mots'],
            'poeme': {'titre': l['poeme']['titre'], 'auteur': l['poeme']['auteur'],
                      'lignes': [{k: v[k] for k in ('hanzi', 'pinyin', 'fr', 'emoji')} for v in l['poeme']['lignes']]}} for l in lecons]
    morceaux = {v['hanzi']: [[h, py] for h, py, fr in v['morceaux']] for l in lecons for v in l['poeme']['lignes']}
    trad = {h: fr for l in lecons for v in l['poeme']['lignes'] for h, py, fr in v['morceaux']}
    html = remplace(r'^(/\*LECONS\*/|const LECONS = .*)$', 'const LECONS = ' + json.dumps(app, ensure_ascii=False) + ';')
    html = remplace(r'^(/\*VOCAB\*/|const VOCAB = .*)$', 'const VOCAB = ' + json.dumps([l.get('vocab', []) for l in lecons], ensure_ascii=False) + ';')
    html = remplace(r'^const MORCEAUX = .*$', 'const MORCEAUX = ' + json.dumps(morceaux, ensure_ascii=False) + ';')
    html = remplace(r'^const TRAD_MORCEAUX = .*$', 'const TRAD_MORCEAUX = ' + json.dumps(trad, ensure_ascii=False) + ';')
    sons = fabriquer_sons(textes(lecons, html))
    autocollants = json.loads(re.search(r'const AUTOCOLLANTS = (\[.*?\]);', html).group(1))
    chaines = [m.get('emoji', '') for l in lecons for m in l['mots'] + l.get('vocab', []) + l['poeme']['lignes']]
    chaines += autocollants + ['🐲😋🙈🥟🔒❔' + ''.join(re.findall(r"dessin\('([^']+)'\)", html))]
    images = recuperer_dessins(chaines)
    ecrire_traits(lecons)
    html = remplace(r'^const SONS = .*$', 'const SONS = new Set(' + json.dumps(sons) + ');')
    html = remplace(r'^const IMAGES = .*$', 'const IMAGES = new Set(' + json.dumps(images) + ');')
    # Dessins aquarelle des mots : images/mots/<code du mot>.webp (nom = codes Unicode du mot, ex. 4e1c pour 东)
    mots = sorted(f[:-5] for f in os.listdir(os.path.join(ICI, 'images', 'mots')) if f.endswith('.webp'))
    html = remplace(r'^const AQUARELLES = .*$', 'const AQUARELLES = new Set(' + json.dumps(mots) + ');')
    open(p, 'w', encoding='utf-8').write(html)
    fichiers = ['./', 'index.html', 'manifest.json', 'icone-192.png', 'icone-512.png', 'traits/hanzi-writer.min.js', 'traits/donnees.js', 'impression/html2canvas.min.js', 'impression/jspdf.umd.min.js', 'langues/langues.js'] + [f'langues/{x}.js' for x in ('en', 'es', 'pt', 'ar', 'zh', 'ja')] + \
               [f'images/{i}.webp' for i in images] + [f'images/mots/{i}.webp' for i in mots]
    # Les sons ne sont pas dans la liste de départ (il y en a des milliers) : le téléphone prend ceux du niveau en cours
    presents = set(sons)
    def cles(t): return sorted({cle_son(x, lang) for lang, x in t} & presents)
    niveaux = {n: cles(textes_lecons([l for l in lecons if l.get('hsk', 1) == n]))
               for n in sorted({l.get('hsk', 1) for l in lecons})}
    niveaux[0] = cles(textes([], html))
    version_sons = re.search(r'^const VERSION_SONS = (\d+);', html, re.M).group(1)
    modele = open(os.path.join(ICI, 'outils', 'sw-modele.js'), encoding='utf-8').read()
    h = hashlib.sha1(modele.encode('utf-8'))
    for f in fichiers[1:]:
        h.update(open(os.path.join(ICI, f), 'rb').read())
    h.update(json.dumps(niveaux, sort_keys=True).encode())
    sw = modele.replace('__VERSION__', 'dragon-' + h.hexdigest()[:10]).replace('__FICHIERS__', json.dumps(fichiers))
    sw = sw.replace('__VERSION_SONS__', version_sons).replace('__SONS_NIVEAUX__', json.dumps(niveaux, sort_keys=True))
    open(os.path.join(ICI, 'sw.js'), 'w', encoding='utf-8').write(sw)
    v = re.search(r'id="version-appli">Version du ([^<]+)<', html).group(1).strip()
    open(os.path.join(ICI, 'version.txt'), 'w', encoding='utf-8').write(v + '\n')
    print(f'OK : {len(lecons)} leçons, {len(sons)} sons, {len(images)} dessins.')

main()
