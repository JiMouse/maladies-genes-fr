/**
 * Noms et descriptions de maladies en français, par numéro MIM ou par gène.
 *
 *   import { charger, franciser } from 'https://jimouse.github.io/maladies-genes-fr/maladies-genes-fr.js';
 *   const base = await charger();
 *   franciser(base, [{ name: 'retinitis pigmentosa 11', mim: '600138' }]);
 */
let promesse = null;

/** Charge la base une seule fois (≈ 0,8 Mo compressée). Un échec n'est pas mémorisé. */
export function charger(url = new URL('./data/maladies-genes-fr.json', import.meta.url)) {
  promesse ||= fetch(url).then((r) => {
    if (!r.ok) throw new Error(`maladies-genes-fr : HTTP ${r.status}`);
    return r.json();
  }).catch((e) => { promesse = null; throw e; });
  return promesse;
}

/**
 * Fiche française d'un numéro MIM, ou null.
 *
 * `description` n'est remplie que si la définition Orphanet s'applique sans choix à faire :
 * fiche équivalente au MIM, ou plus large et unique. Sinon `aVerifier` dit pourquoi, et la
 * définition reste lisible dans `definition`.
 */
export function parMim(base, mim) {
  const m = base.maladies[String(mim)];
  if (!m) return null;
  const o = base.orpha[m.orpha] || {};
  const aVerifier = m.autres ? 'plusieurs fiches Orphanet'
    : m.relation === 'NTBT' ? 'fiche plus étroite que le MIM' : null;
  return {
    mim: String(mim), nom: m.nom || null, source: m.source || null, en: m.en || null,
    orpha: m.orpha || null, orphaNom: o.nom || null, relation: m.relation || null, autres: m.autres || [],
    description: aVerifier ? null : o.court || null, definition: o.definition || null, aVerifier,
  };
}

/** Phénotypes d'un gène (symbole HGNC). Sans MIM : maladie connue d'Orphanet seulement. */
export function parGene(base, symbole) {
  return (base.genes[symbole] || []).map((p) => {
    if (p.mim) return { ...parMim(base, p.mim), reserve: p.reserve || null };
    const o = base.orpha[p.orpha];
    return {
      mim: null, nom: o.nom, source: 'orphanet', en: null, orpha: p.orpha, orphaNom: o.nom, relation: 'E',
      autres: [], description: o.court || null, definition: o.definition || null, aVerifier: null, reserve: null,
    };
  });
}

/** Ajoute `nameFr`, `sourceFr` et `description` à des phénotypes `{ name, mim }` ; ceux qui sont inconnus restent tels quels. */
export function franciser(base, phenotypes) {
  return phenotypes.map((p) => {
    const f = p.mim ? parMim(base, p.mim) : null;
    return f && f.nom ? { ...p, nameFr: f.nom, sourceFr: f.source, description: f.description } : p;
  });
}
