#!/usr/bin/env python3
"""Cas de contrôle sur la base construite : python3 test.py"""
import json, sys
from build import DATA, phrase_courte, proximite, traduire

b = json.load(open(DATA / 'maladies-genes-fr.json', encoding='utf-8'))
M, O = b['maladies'], b['orpha']
MODELES = {'mitochondrial complex {} deficiency, nuclear type {}': 'déficit en complexe {} mitochondrial, type nucléaire {}',
           'retinitis pigmentosa {}': 'rétinite pigmentaire {}'}
CAS = [
    ('nom Orphanet', M['312750']['nom'], 'Syndrome de Rett'),
    ('nom traduit', M['600138']['nom'], 'Rétinite pigmentaire 11'),
    ('définition plus large', O[str(M['600138']['orpha'])]['nom'], 'Rétinite pigmentaire'),
    ('jamais le type 1 pour le type 2', O[str(M['133540']['orpha'])]['nom'], 'Syndrome de Cockayne'),
    ('Joubert 16 : fiche générale', O[str(M['614465']['orpha'])]['nom'], 'Syndrome de Joubert'),
    ('erreur Mondo corrigée', M['232240']['nom'], 'Glycogénose type Ic'),
    ('choix ambigu signalé', 'autres' in M['115700'], True),
    ('réserve', next(p['reserve'] for p in b['genes']['BRCA1'] if p['mim'] == '604370'), 'susceptibilité'),
    ('MIM sans gène chez le NCBI', M['268000']['nom'], 'Rétinite pigmentaire'),
    ('sans MIM, par Mondo', b['mondo']['MONDO:0018801']['nom'], 'Absence congénitale bilatérale des canaux déférents'),
    ('sans MIM ni fiche Orphanet', b['mondo']['MONDO:0800395']['nom'], 'Rétinopathie associée à PRPF31'),
    ('chiffres romains', traduire('mitochondrial complex 2 deficiency, nuclear type 3', MODELES),
     'Déficit en complexe II mitochondrial, type nucléaire 3'),
    ('modèle appliqué à un nouveau numéro', traduire('retinitis pigmentosa 150', MODELES), 'Rétinite pigmentaire 150'),
    ('type contredit', proximite('X syndrome type 1', 'X syndrome type 2')[0], True),
    ('première phrase', phrase_courte('Maladie rare. Elle touche le foie.'), 'Maladie rare.'),
    ('codes ORPHA tous résolus', all(str(m['orpha']) in O for m in M.values() if 'orpha' in m), True),
]
echecs = [(n, o, a) for n, o, a in CAS if o != a]
for n, o, a in echecs:
    print(f'✗ {n} : obtenu {o!r}, attendu {a!r}')
print(f'{len(CAS) - len(echecs)} vérifications passées, {len(echecs)} en échec')
sys.exit(bool(echecs))
