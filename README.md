# maladies-genes-fr

Nom français et courte description des maladies associées à chaque gène, par numéro MIM.
Base pré-calculée, utilisable depuis une page web, un script ou un tableur.

| | |
|---|---|
| Gènes | 5 310, dont 5 125 avec au moins un phénotype OMIM et 185 connus d'Orphanet seulement |
| Phénotypes MIM | 8 526, dont 1 547 sans gène dans les tables du NCBI |
| Maladies sans MIM | 1 711, par identifiant Mondo : 1 543 noms d'Orphanet, 168 traduits |
| Noms français des MIM | 8 399 : 3 813 d'Orphanet, 4 586 traduits |
| Définitions Orphanet | 6 351, dont 6 003 utilisables sans vérification du choix de la fiche |
| Versions | Orphanet 14/12/2026, Mondo 01/12/2026 |

> **Les 4 754 noms traduits l'ont été par une IA et n'ont pas été relus par un généticien.**
> Ils portent `source: "traduction"`. À relire avant de les reprendre dans un compte rendu.

## Fichiers

- `data/maladies-genes-fr.json` : la base (5,8 Mo, 1,1 Mo compressée)
- `data/maladies-genes-fr.tsv` : une ligne par couple gène–maladie (donc sans les MIM sans gène)
- `maladies-genes-fr.js` : module pour navigateur ou Node
- `traductions/modeles.tsv` : traductions par modèle, `retinitis pigmentosa {}` → `rétinite pigmentaire {}`
- `traductions/titres.tsv` : corrections et traductions pour un MIM, ou un identifiant Mondo, précis
- `traductions/a_traduire.tsv` : MIM sans nom français (1 583, dont 1 456 sans gène connu et absents de la base ; les 127 autres sont surtout des groupes sanguins et des traits non pathologiques)

## Utilisation

```js
import { charger, parGene, parMim, parMondo, franciser } from 'https://jimouse.github.io/maladies-genes-fr/maladies-genes-fr.js';

const base = await charger();
parMim(base, '600138').nom;          // « Rétinite pigmentaire 11 »
parMondo(base, 'MONDO:0018801').nom; // maladie sans numéro MIM
parGene(base, 'MECP2');              // tous les phénotypes du gène
franciser(base, phenotypes);         // ajoute nameFr, sourceFr et description à [{ name, mim, mondo }]
```

`franciser` marque `repete: true` une maladie sans MIM dont la fiche Orphanet est déjà celle d'une autre
maladie de la liste.

L'adresse ci-dessus suppose GitHub Pages activé sur ce dépôt.

## D'où vient chaque définition

| `relation` | Fiche Orphanet | `description` remplie |
|---|---|---|
| `E` | équivalente au MIM | oui |
| `NOM` | même nom anglais, sans lien MIM chez Orphanet | oui |
| `BTNT` | plus large : « Rétinite pigmentaire » pour la rétinite pigmentaire 11 | oui, si le choix est clair |
| `NTBT` | plus étroite que le MIM | non, voir `aVerifier` |

Quand plusieurs fiches conviennent sans que les noms permettent de trancher, `autres` les liste et
`description` reste vide. La définition complète reste lisible dans `definition`.

`reserve` reprend les mentions du NCBI : `susceptibilité`, `lien incertain`, `non-maladie`, `modificateur`.

## Corriger une traduction

- **Une série entière** : modifier la ligne de `traductions/modeles.tsv`.
- **Un seul MIM** : ajouter une ligne à `traductions/titres.tsv`. Avec le statut `validé`, elle passe
  aussi devant le nom d'Orphanet.

Puis `python3 build.py` et `python3 test.py`.

## Mettre à jour

```sh
python3 build.py --telecharger   # environ 180 Mo ; Python 3.9 ou plus, sans dépendance
```

Une nouvelle entrée d'une série connue est traduite d'office. Les autres arrivent dans `a_traduire.tsv`.

## Limites

- **Ce ne sont pas les titres d'OMIM**, que leur licence ne permet pas de rediffuser librement. Les noms
  traduits partent des libellés de Mondo, qui diffèrent parfois du titre OMIM en vigueur. Les écarts
  repérés sont corrigés dans `titres.tsv` ; il peut en rester.
- 2 175 phénotypes n'ont pas de définition : Orphanet ne couvre que les maladies rares et ne définit pas toutes ses fiches.
- Aide à la rédaction, pas un dispositif médical : la conclusion reste au biologiste.

## Sources et licences

Données dérivées sous [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Merci de citer :

- **Orphanet** : noms, définitions, liens MIM et gènes. Orphadata, © INSERM 1999, CC BY 4.0,
  <https://www.orphadata.com>. Définitions raccourcies à leur première phrase dans `court`.
- **Mondo Disease Ontology**, Monarch Initiative, CC BY 4.0. Libellés traduits en français.
- **NCBI** Gene et MedGen (`mim2gene_medgen`, `gene_info`).
- **Human Phenotype Ontology**, version du 09/12/2026, <https://hpo.jax.org> : noms anglais de `titres.tsv`.

OMIM® est une marque de la Johns Hopkins University. Ce projet n'y est pas affilié.
