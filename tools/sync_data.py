#!/usr/bin/env python3
"""Productdata van woningverzilveraar.nl overnemen in levenslangrente.nl.

Gebruik (vanuit de repo-map):
    python3 tools/sync_data.py            # bijwerken
    python3 tools/sync_data.py --check    # alleen tonen wat er verandert
    python3 tools/sync_data.py --bron pad/naar/index.html   # lokale bron i.p.v. GitHub

Wat het doet:
  * Leest het datablok (<script id="data">) uit de index.html van jeroen-o/verzilveren.
  * Neemt alles over behalve "meta" (titel, menu, merk en contact van levenslangrente.nl blijven).
  * Werkt het onderdeel "## Aanbod" in llms.txt bij met de sectie uit woningverzilveraar.nl.
  * Controleert de vaste tabel "Aanbieders met een levenslang vaste rente" bovenaan de pagina
    en waarschuwt als een bedrag of percentage daar niet meer met de data overeenkomt.
    Die tabel past het script niet zelf aan: dat blijft handwerk.
Exitcode 0 = niets te doen of bijgewerkt, 1 = fout, 2 = --check en er zijn verschillen.
"""
import argparse, json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / 'index.html'
LLMS = ROOT / 'llms.txt'
RAW = 'https://raw.githubusercontent.com/jeroen-o/verzilveren/main/'
DATA_RX = re.compile(r'(<script id="data" type="application/json">)(.*?)(</script>)', re.S)
SECTIE_RX = re.compile(r'(^## Aanbod\n)(.*?)(?=^## |\Z)', re.S | re.M)
VAST = {  # id in de data -> productnaam in de vaste tabel bovenaan
    'asr': 'Levensrente hypotheek', 'munt': 'Levenslang Zeker Hypotheek',
    'vandaag': 'Vandaag Hypotheek', 'onderlinge': 'ZilverHuis Hypotheek'}


def lees(bron, naam):
    if bron:
        pad = Path(bron) if naam == 'index.html' else Path(bron).with_name(naam)
        return pad.read_text(encoding='utf-8')
    with urllib.request.urlopen(RAW + naam, timeout=30) as r:
        return r.read().decode('utf-8')


def data_uit(html, waar):
    m = DATA_RX.search(html)
    if not m:
        sys.exit(f'Gestopt: geen datablok gevonden in {waar}')
    return m, json.loads(m.group(2))


def verschillen(oud, nieuw, pad=''):
    """Korte lijst van gewijzigde velden, voor het overzicht."""
    if isinstance(oud, dict) and isinstance(nieuw, dict):
        for k in sorted(set(oud) | set(nieuw)):
            yield from verschillen(oud.get(k), nieuw.get(k), f'{pad}.{k}' if pad else k)
    elif isinstance(oud, list) and isinstance(nieuw, list) and len(oud) == len(nieuw):
        for i, (a, b) in enumerate(zip(oud, nieuw)):
            label = (b.get('id') or b.get('naam') or i) if isinstance(b, dict) else i
            yield from verschillen(a, b, f'{pad}[{label}]')
    elif oud != nieuw:
        yield pad


def controleer_vaste_tabel(html, data):
    a = html.find('<table class="aanbtab">')
    if a < 0:
        return ['vaste tabel niet gevonden']
    tabel = html[a:html.find('</table>', a)].replace('&nbsp;', ' ')
    trs = tabel.split('<tr>')
    rijen = {r: next(t for t in trs if r in t) for r in VAST.values() if r in tabel}
    meldingen = []
    for p in data['proposities']:
        if p['id'] not in VAST:
            continue
        rij = rijen.get(VAST[p['id']])
        if rij is None:
            meldingen.append(f"{p['aanbieder']}: rij ontbreekt in de vaste tabel")
            continue
        for veld in ('maxLtv', 'maxBedrag'):
            eerste = re.search(r'(\d+%|€ [\d.]+)', p.get(veld, ''))
            if eerste and eerste.group(1) not in rij:
                meldingen.append(f"{p['aanbieder']}: {veld} is nu '{eerste.group(1)}', staat niet in de vaste tabel")
    return meldingen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true', help='niets schrijven, alleen verschillen tonen')
    ap.add_argument('--bron', help='lokaal pad naar index.html van woningverzilveraar.nl')
    args = ap.parse_args()

    bron_html = lees(args.bron, 'index.html')
    _, bron = data_uit(bron_html, 'woningverzilveraar.nl')
    html = PAGE.read_text(encoding='utf-8')
    m, eigen = data_uit(html, 'index.html')

    nieuw = dict(bron)
    nieuw['meta'] = eigen['meta']
    gewijzigd = list(verschillen(eigen, nieuw))

    llms = LLMS.read_text(encoding='utf-8')
    nieuwe_llms = llms
    try:
        b = SECTIE_RX.search(lees(args.bron, 'llms.txt'))
        e = SECTIE_RX.search(llms)
        if b and e:
            nieuwe_llms = llms[:e.start(2)] + b.group(2) + llms[e.end(2):]
    except Exception as fout:  # llms.txt is bijzaak; de data gaat voor
        print(f'Let op: llms.txt van de bron niet gelezen ({fout})')

    for regel in gewijzigd[:40]:
        print('gewijzigd:', regel)
    if len(gewijzigd) > 40:
        print(f'... en nog {len(gewijzigd) - 40} velden')
    if nieuwe_llms != llms:
        print('gewijzigd: llms.txt, sectie ## Aanbod')
    for melding in controleer_vaste_tabel(html, nieuw):
        print('WAARSCHUWING vaste tabel:', melding)

    if not gewijzigd and nieuwe_llms == llms:
        print('Niets te doen: de data is gelijk aan woningverzilveraar.nl.')
        return 0
    if args.check:
        return 2

    tekst = json.dumps(nieuw, ensure_ascii=False, indent=1)
    if '</script' in tekst.lower():
        sys.exit('Gestopt: de data bevat </script> en kan de pagina breken')
    html = html[:m.start(2)] + '\n' + tekst + '\n' + html[m.end(2):]
    PAGE.write_text(html, encoding='utf-8')
    LLMS.write_text(nieuwe_llms, encoding='utf-8')
    print(f'Bijgewerkt: {len(gewijzigd)} velden. Peildatum bron: {bron["meta"].get("peildatum")}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
