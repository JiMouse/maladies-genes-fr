#!/usr/bin/env python3
"""Construit data/maladies-genes-fr.json et .tsv : gène -> phénotypes OMIM, nom et définition en français.

    python3 build.py --telecharger   # récupère les sources (≈ 180 Mo) puis construit
    python3 build.py                 # reconstruit, après correction de traductions/titres.tsv

Bibliothèque standard uniquement. Sources et licences : voir README.md.
"""
import argparse, collections, csv, gzip, html, json, re, shutil, sys, unicodedata, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ICI = Path(__file__).resolve().parent
SRC, DATA, TRAD = ICI / 'sources', ICI / 'data', ICI / 'traductions'
# Dépôt GitHub officiel d'Orphanet : les XML y sont stockés en Git LFS, d'où « media ».
ORPHA = 'https://media.githubusercontent.com/media/Orphanet/Orphadata_aggregated/master/'
XREF = 'Rare%20diseases%20and%20classifications/Cross-referencing%20of%20rare%20diseases/XML/'
SOURCES = {
    'fr_product1.xml': ORPHA + XREF + 'fr_product1.xml',
    'en_product1.xml': ORPHA + XREF + 'en_product1.xml',
    'en_product6.xml': ORPHA + 'Genes%20associated%20with%20rare%20diseases/en_product6.xml',
    'mim2gene_medgen': 'https://ftp.ncbi.nlm.nih.gov/gene/DATA/mim2gene_medgen',
    'Homo_sapiens.gene_info.gz': 'https://ftp.ncbi.nlm.nih.gov/gene/DATA/GENE_INFO/Mammalia/Homo_sapiens.gene_info.gz',
    'mondo.obo': 'https://github.com/monarch-initiative/mondo/releases/latest/download/mondo.obo',
}
# Relation ORPHA -> OMIM. E : équivalents ; BTNT : ORPHA plus large que le MIM ;
# NTBT : ORPHA plus étroit que le MIM (sa définition ne décrit qu'une partie du MIM) ;
# NOM : pas de lien chez Orphanet, mais nom anglais identique.
RANG = {'E': 0, 'BTNT': 1, 'NTBT': 2}
TYPES_GERMINAUX = ('Disease-causing germline mutation(s)',)


def telecharger():
    SRC.mkdir(exist_ok=True)
    for nom, url in SOURCES.items():
        print('  ', nom, file=sys.stderr)
        tmp = SRC / (nom + '.part')
        with urllib.request.urlopen(url, timeout=300) as r, open(tmp, 'wb') as f:
            shutil.copyfileobj(r, f)
        if nom.endswith('.xml') and not open(tmp, 'rb').read(5) == b'<?xml':
            sys.exit(f'{nom} : contenu inattendu (pointeur LFS ?)')
        tmp.replace(SRC / nom)


def propre(t):
    t = html.unescape(re.sub(r'<[^>]+>', '', t or ''))
    return re.sub(r'\s+', ' ', t).strip()


def lire_orphanet(langue):
    out, date = {}, None
    for ev, d in ET.iterparse(SRC / f'{langue}_product1.xml', events=('start', 'end')):
        if ev == 'start':
            if d.tag == 'NJDBOR' and date is None:
                date = d.get('date', '')[:10]
            continue
        if d.tag != 'Disorder' or d.find('SynonymList') is None:
            continue
        code = d.findtext('OrphaCode')
        if d.findtext('Active') == 'true':
            defn = next((propre(t.findtext('Contents')) for t in d.iter('TextSection')), '')
            out[code] = {
                'nom': propre(d.findtext('Name')),
                'syn': [propre(s.text) for s in d.iter('Synonym')],
                'def': defn,
                'groupe': d.findtext('DisorderGroup/Name'),
                'omim': [(a.findtext('Reference'), (a.findtext('DisorderMappingProximityRelationship/Name') or '').split(' ')[0])
                         for a in d.iter('DisorderExternalReferenceSourceAssociation')
                         if a.findtext('ExternalReferenceSource/Source') == 'OMIM'],
            }
        d.clear()
    return out, date


def lire_genes_orphanet():
    """HGNC -> codes ORPHA dont une variation germinale du gène est causale, et tous les codes reliés à un gène."""
    out, relies = collections.defaultdict(list), set()
    for _, d in ET.iterparse(SRC / 'en_product6.xml'):
        if d.tag != 'Disorder' or d.find('DisorderGeneAssociationList') is None:
            continue
        relies.add(d.findtext('OrphaCode'))
        for a in d.iter('DisorderGeneAssociation'):
            if (a.findtext('Type/Name') or '').startswith(TYPES_GERMINAUX):
                hgnc = next((x.findtext('Reference') for x in a.iter('GeneExternalReferenceSourceAssociation')
                             if x.findtext('ExternalReferenceSource/Source') == 'HGNC'), None)
                if hgnc:
                    out['HGNC:' + hgnc].append(d.findtext('OrphaCode'))
        d.clear()
    return out, relies


def lire_mondo():
    """Termes Mondo non obsolètes, avec leurs équivalents OMIM et Orphanet."""
    termes, version, t = [], None, None
    with open(SRC / 'mondo.obo', encoding='utf-8') as f:
        for l in f:
            l = l.rstrip('\n')
            if l.startswith('data-version:'):
                version = l.split('/')[-1]
            elif l.startswith('['):
                t = {'id': '', 'nom': '', 'mim': [], 'orpha': [], 'clingen': False, 'obs': False}
                if l == '[Term]':
                    termes.append(t)
            elif t is None:
                continue
            elif l.startswith('id: '): t['id'] = l[4:]
            elif l.startswith('name: '): t['nom'] = l[6:]
            elif l.startswith('is_obsolete: true'): t['obs'] = True
            elif l.startswith('subset: clingen'): t['clingen'] = True
            elif l.startswith('xref: OMIM:') and 'MONDO:equivalentTo' in l:
                t['mim'].append(l[11:].split(' ')[0])
            elif l.startswith('xref: Orphanet:') and 'MONDO:equivalentTo' in l:
                t['orpha'].append(l[15:].split(' ')[0])
    return [t for t in termes if t['id'].startswith('MONDO:') and not t['obs']], version


def lire_genes_ncbi():
    g = {}
    with gzip.open(SRC / 'Homo_sapiens.gene_info.gz', 'rt', encoding='utf-8') as f:
        next(f)
        for l in f:
            c = l.split('\t')
            hgnc = re.search(r'HGNC:HGNC:(\d+)', c[5])
            g[c[1]] = (c[10] if c[10] != '-' else c[2], 'HGNC:' + hgnc.group(1) if hgnc else None)
    return g


def lire_phenotypes():
    """MIM de phénotype -> gènes (liste vide si le NCBI n'en relie aucun), et réserve éventuelle."""
    genes, note = collections.defaultdict(list), {}
    with open(SRC / 'mim2gene_medgen', encoding='utf-8') as f:
        for l in f:
            if l.startswith('#'):
                continue
            mim, gid, typ, _, _, com = l.rstrip('\n').split('\t')[:6]
            if typ != 'phenotype':
                continue
            liste = genes[mim]
            if gid == '-':
                continue
            if gid not in liste:
                liste.append(gid)
            r = ('non-maladie' if 'nondisease' in com else 'lien incertain' if 'question' in com
                 else 'susceptibilité' if 'susceptibility' in com else 'modificateur' if 'modifier' in com else None)
            if r:
                note[(mim, gid)] = r
    return genes, note


def cle(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()


NOMBRE = re.compile(r'(?<![\w-])\d+[A-Za-z]{0,3}\d?(?![\w-])')
ROMAINS = {'1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V'}


def tsv(chemin):
    if not chemin.exists():
        return []
    with open(chemin, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def traduire(en, modeles):
    """« retinitis pigmentosa 45 » -> modèle « retinitis pigmentosa {} » -> « Rétinite pigmentaire 45 »."""
    fr = modeles.get(NOMBRE.sub('{}', en).lower())
    if not fr:
        return None
    nombres = NOMBRE.findall(en)
    fr = fr.format(*nombres)
    fr = re.sub(r'(complexe) ([1-5]) (mitochondrial)', lambda m: f'{m[1]} {ROMAINS[m[2]]} {m[3]}', fr)
    fr = re.sub(r'(facteurs) 5 (et VIII)', r'\1 V \2', fr)
    return fr[0].upper() + fr[1:]


TYPE = re.compile(r'^(\d+[a-z]{0,2}|[ivx]+[a-z]?|[a-z])$')


def proximite(orpha_en, mim_en):
    """(contredit, inclus, ressemblance) entre deux noms anglais.

    « type 1 » contredit « type 2 » ; « Joubert syndrome » est inclus dans « Joubert syndrome 16 ».
    """
    a, b = set(cle(orpha_en).split()), set(cle(mim_en or '').split())
    return any(TYPE.match(x) for x in a - b), bool(a) and a <= b, len(a & b) / (len(a | b) or 1)


def choisir(refs, fr, en, codes_du_gene, mim_en, meme_nom):
    """Fiches ORPHA liées au MIM, de la plus sûre à la moins sûre.

    Équivalente, puis de même nom, puis plus large, puis plus étroite. À égalité : pas d'un autre type
    (« type 1 » pour un « type 2 »), nom inclus dans celui du MIM, liée au gène, pas un simple groupe,
    nom le plus proche.
    """
    def ordre(x):
        code, rel = x
        contredit, inclus, ressemblance = proximite(en.get(code, {}).get('nom', ''), mim_en)
        return (rel != 'E', code != meme_nom, RANG[rel], contredit, not inclus, code not in codes_du_gene,
                fr[code]['groupe'] == 'Groupe de pathologies', -ressemblance, int(code))
    return sorted(refs, key=ordre)


def construire():
    fr, date_orpha = lire_orphanet('fr')
    en, _ = lire_orphanet('en')
    genes_orpha, orpha_relies = lire_genes_orphanet()
    termes, version_mondo = lire_mondo()
    mondo = {}
    for t in termes:
        for m in t['mim']:
            mondo.setdefault(m, (t['id'], t['nom']))
    ncbi = lire_genes_ncbi()
    genes, notes = lire_phenotypes()
    modeles = {r['en'].lower(): r['fr'] for r in tsv(TRAD / 'modeles.tsv')}
    titres = {r['mim']: r for r in tsv(TRAD / 'titres.tsv')}

    refs = collections.defaultdict(list)
    for code, d in fr.items():
        for mim, rel in d['omim']:
            if rel in RANG:
                refs[mim].append((code, rel))
    # Nom anglais Orphanet (ou synonyme) -> code, pour retrouver un nom français officiel.
    par_nom = {}
    for champ in ('nom', 'syn'):
        for code, d in en.items():
            for n in ([d['nom']] if champ == 'nom' else d['syn']):
                if code in fr and len(n) > 5:
                    par_nom.setdefault(cle(n), code)

    maladies, fiches, a_traduire = {}, {}, []

    def fiche(code):
        d = fr[code]
        fiches[code] = {k: v for k, v in (('nom', d['nom']), ('court', phrase_courte(d['def'])),
                                          ('definition', d['def'])) if v}
        return int(code)

    for mim, gids in sorted(genes.items()):
        connus = [ncbi[g] for g in gids if g in ncbi]
        codes = {c for _, hgnc in connus for c in genes_orpha.get(hgnc, [])}
        mondo_id, en_nom = mondo.get(mim, (None, None))
        t = titres.get(mim)
        en_nom = (t and t['en']) or en_nom
        meme_nom = par_nom.get(cle(en_nom)) if en_nom else None
        rs = choisir(refs.get(mim, []), fr, en, codes, en_nom, meme_nom)
        exact = next((c for c, r in rs if r == 'E'), None)
        if not rs and meme_nom:
            rs = [(meme_nom, 'NOM')]  # même nom, sans lien MIM chez Orphanet
        if t and t['fr'] and t['statut'] == 'validé':
            nom, source = t['fr'], 'validé'
        elif exact:
            nom, source = fr[exact]['nom'], 'orphanet'
        elif meme_nom:
            nom, source = fr[meme_nom]['nom'], 'orphanet'
        elif t and t['fr']:
            nom, source = t['fr'], 'traduction'
        else:
            nom = traduire(en_nom, modeles) if en_nom else None
            source = 'traduction' if nom else None
        if not nom:
            if gids or en_nom:
                a_traduire.append((mim, ' '.join(s for s, _ in connus), en_nom or ''))
            if not gids:
                continue  # ni gène ni nom français : rien à apporter
        # Définition : fiche équivalente, sinon plus large, sinon plus étroite (relation NTBT).
        choix = next(((c, r) for c, r in rs if fr[c]['def']), rs[0] if rs else None)
        # Plusieurs fiches de même relation et rien dans les noms pour trancher : à vérifier.
        autres = []
        if choix and choix[1] in ('BTNT', 'NTBT') and choix[0] != meme_nom \
                and not proximite(en.get(choix[0], {}).get('nom', ''), en_nom)[1]:
            autres = [int(c) for c, r in rs if r == choix[1] and c != choix[0]]
        maladies[mim] = {k: v for k, v in {
            'nom': nom, 'source': source, 'en': en_nom, 'mondo': mondo_id,
            'orpha': fiche(choix[0]) if choix else None, 'relation': choix[1] if choix else None,
            'autres': autres,
        }.items() if v}

    # Maladies que Monarch peut rendre sans numéro MIM : reliées à un gène chez Orphanet, ou retenues par ClinGen.
    sans_mim = {}
    for x in termes:
        if any(maladies.get(m, {}).get('nom') for m in x['mim']):
            continue
        codes = sorted((c for c in x['orpha'] if c in fr),
                       key=lambda c: (-proximite(en.get(c, {}).get('nom', ''), x['nom'])[2], int(c)))
        t = titres.get(x['id'])
        if not (t or x['clingen'] or any(c in orpha_relies for c in codes)):
            continue
        if t and t['fr'] and (not codes or t['statut'] == 'validé'):
            nom, source = t['fr'], 'validé' if t['statut'] == 'validé' else 'traduction'
        elif codes:
            nom, source = fr[codes[0]]['nom'], 'orphanet'
        else:
            nom, source = traduire(x['nom'], modeles), 'traduction'
        if nom:
            sans_mim[x['id']] = {k: v for k, v in {
                'nom': nom, 'source': source, 'en': x['nom'],
                'orpha': fiche(codes[0]) if codes else None, 'relation': 'E' if codes else None,
            }.items() if v}

    index = collections.defaultdict(list)
    for mim, gids in genes.items():
        for g in gids:
            if g in ncbi:
                index[ncbi[g][0]].append({'mim': mim, **({'reserve': notes[(mim, g)]} if (mim, g) in notes else {})})
    # Gènes sans phénotype OMIM mais avec une maladie Orphanet : utiles, et signalés par l'absence de MIM.
    par_hgnc = {h: s for s, h in ncbi.values() if h}
    for hgnc, codes in genes_orpha.items():
        sym = par_hgnc.get(hgnc)
        if sym and sym not in index:
            index[sym] = [{'orpha': fiche(c)} for c in sorted(set(codes), key=int) if c in fr]
    index = {s: sorted(v, key=lambda x: ('reserve' in x, x.get('mim', ''))) for s, v in sorted(index.items()) if v}
    return {
        'version': {'orphanet': date_orpha, 'mondo': version_mondo},
        'licence': 'CC BY 4.0. Orphanet (c) INSERM, Orphadata ; Mondo, Monarch Initiative ; NCBI Gene/MedGen. Voir README.',
        'genes': index, 'maladies': maladies, 'mondo': dict(sorted(sans_mim.items())),
        'orpha': dict(sorted(fiches.items(), key=lambda x: int(x[0]))),
    }, a_traduire


def phrase_courte(t, maxi=350):
    """Première phrase de la définition ; coupée à une virgule si elle dépasse `maxi` caractères."""
    p = re.split(r'(?<=[a-zà-ÿ0-9)»%]\.)\s+(?=[A-ZÀ-Þ])', t, maxsplit=1)[0]
    if len(p) <= maxi:
        return p
    c = p.rfind(', ', 0, maxi)
    return (p[:c] if c > 120 else p[:maxi].rsplit(' ', 1)[0]) + '…'


def ecrire(base, a_traduire):
    DATA.mkdir(exist_ok=True)
    with open(DATA / 'maladies-genes-fr.json', 'w', encoding='utf-8') as f:
        json.dump(base, f, ensure_ascii=False, separators=(',', ':'))
    with open(DATA / 'maladies-genes-fr.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['gene', 'mim', 'nom_fr', 'source_nom', 'reserve', 'orpha', 'relation', 'nom_orphanet', 'a_verifier',
                    'definition_courte', 'definition', 'nom_en', 'mondo'])
        for gene, liste in base['genes'].items():
            for p in liste:
                m = base['maladies'].get(p.get('mim'), {})
                code = p.get('orpha') or m.get('orpha')
                o = base['orpha'].get(str(code), {})
                w.writerow([gene, p.get('mim', ''), m.get('nom') or ('' if p.get('mim') else o.get('nom', '')),
                            m.get('source') or ('' if p.get('mim') else 'orphanet'), p.get('reserve', ''), code or '',
                            m.get('relation') or ('' if p.get('mim') else 'E'), o.get('nom', ''),
                            'plusieurs fiches Orphanet' if m.get('autres') else
                            'fiche plus étroite que le MIM' if m.get('relation') == 'NTBT' else '',
                            o.get('court', ''), o.get('definition', ''), m.get('en', ''), m.get('mondo', '')])
    with open(TRAD / 'a_traduire.tsv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['mim', 'genes', 'en'])
        w.writerows(a_traduire)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--telecharger', action='store_true', help='récupère les sources à jour avant de construire')
    if ap.parse_args().telecharger:
        telecharger()
    base, reste = construire()
    ecrire(base, reste)
    m = base['maladies'].values()
    relies = {p['mim'] for v in base['genes'].values() for p in v if 'mim' in p}
    print(f"{len(base['genes'])} gènes, {len(m)} phénotypes MIM dont {len(set(base['maladies']) - relies)} sans gène ; noms :",
          dict(collections.Counter(x.get('source', 'sans nom') for x in m)))
    print(f"{len(base['mondo'])} maladies sans MIM, par identifiant Mondo ; noms :",
          dict(collections.Counter(x['source'] for x in base['mondo'].values())))
    print(f"Sans nom français : {len(reste)} (traductions/a_traduire.tsv)")
