/**
 * Noms et descriptions de maladies en français, par numéro MIM ou par gène.
 *
 *   import { charger, franciser } from 'https://jimouse.github.io/maladies-genes-fr/maladies-genes-fr.js';
 *   const base = await charger();
 *   franciser(base, [{ name: 'retinitis pigmentosa 11', mim: '600138' }]);
 */
let promesse = null;

/** Charge la base une seule fois (≈ 1,1 Mo compressée). Un échec n'est pas mémorisé. */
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
  return m ? fiche(base, m, String(mim)) : null;
}

/** Fiche d'une maladie sans numéro MIM, par identifiant Mondo (« MONDO:0018801 »), ou null. */
export function parMondo(base, mondo) {
  const m = (base.mondo || {})[mondo];
  return m ? fiche(base, m, null) : null;
}

function fiche(base, m, mim) {
  const o = base.orpha[m.orpha] || {};
  const aVerifier = m.autres ? 'plusieurs fiches Orphanet'
    : m.relation === 'NTBT' ? 'fiche plus étroite que le MIM' : null;
  return {
    mim, nom: m.nom || null, source: m.source || null, en: m.en || null,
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

/**
 * Ajoute `nameFr`, `sourceFr` et `description` à des phénotypes `{ name, mim, mondo }` ; ceux qui
 * sont inconnus restent tels quels.
 *
 * `repete: true` marque une maladie sans MIM dont la fiche Orphanet est déjà celle d'une autre
 * maladie de la liste : « Absence congénitale bilatérale des canaux déférents » après le MIM 277180.
 */
export function franciser(base, phenotypes) {
  const fiches = phenotypes.map((p) => {
    const f = p.mim ? parMim(base, p.mim) : null;
    return f && f.nom ? f : p.mondo ? parMondo(base, p.mondo) : null;
  });
  return phenotypes.map((p, i) => {
    const f = fiches[i];
    if (!f) return p;
    const repete = !p.mim && !!f.orpha
      && fiches.some((g, j) => j !== i && g && g.orpha === f.orpha && (phenotypes[j].mim || j < i));
    return {
      ...p, nameFr: f.nom, sourceFr: f.source, description: f.description, ...(repete ? { repete } : {}),
    };
  });
}
