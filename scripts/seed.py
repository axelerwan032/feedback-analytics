"""Génère un jeu de démonstration et l'analyse.

Usage : .venv/Scripts/python.exe -m scripts.seed --n 500

Les textes sont écrits à la main, répartis sur les familles de la taxonomie, pour
que les thèmes et les sentiments varient réellement. Aucun appel réseau si aucun
fournisseur n'est configuré : le pipeline retombe sur l'heuristique.
"""

from __future__ import annotations

import argparse
import random
from datetime import UTC, datetime, timedelta

from api.db import connect, init_db
from api.ingest import insert_feedback

# (texte, note) — la note pèse sur le sentiment calculé par l'heuristique.
TEMPLATES: list[tuple[str, int | None]] = [
    ("Commande arrivée avec 5 jours de retard, aucun message pour prévenir.", 1),
    ("Colis reçu abîmé, l'emballage était ouvert et un article manquait.", 1),
    ("Livraison rapide et conforme, merci pour le suivi.", 5),
    ("Le transporteur a déposé le colis chez le voisin sans me prévenir.", 2),
    ("Produit conforme à la description, très bonne qualité.", 5),
    ("La matière est fragile, le produit s'est cassé au bout de deux semaines.", 1),
    ("Taille beaucoup trop petite par rapport au guide des tailles.", 2),
    ("Excellent rapport qualité prix, je recommande.", 5),
    ("Les frais de port sont excessifs pour un article à 15 euros.", 3),
    ("Code promo refusé au moment du paiement, sans explication.", 2),
    ("Abonnement impossible à résilier depuis le site.", 1),
    ("Le prix a augmenté de 20 % sans prévenir les abonnés.", 2),
    ("Conseiller injoignable, j'ai attendu 25 minutes au téléphone.", 1),
    ("Réponse claire et rapide du support, problème résolu le jour même.", 5),
    ("Le conseiller ne comprenait pas ma demande, réponses contradictoires.", 2),
    ("Toujours aucune réponse à mon email de la semaine dernière.", 1),
    ("Le site plante à chaque fois que je valide mon panier.", 1),
    ("Application mobile lente, il faut dix secondes pour ouvrir une fiche.", 2),
    ("Navigation simple et recherche efficace, rien à redire.", 5),
    ("Impossible de payer avec ma carte, erreur sans explication.", 1),
    ("Double débit constaté sur mon compte, toujours pas remboursé.", 1),
    ("Paiement en trois fois disponible, très pratique.", 5),
    ("Remboursement reçu en trois jours, conforme à la promesse.", 5),
    ("Retour compliqué : étiquette impossible à générer depuis mon compte.", 2),
    ("Les conditions de retour changent selon le conseiller, c'est flou.", 2),
    ("Échange refusé alors que le produit est défectueux.", 1),
    ("Remboursement partiel sans explication sur les frais retenus.", 2),
    ("Programme de fidélité incompréhensible, mes points ont expiré.", 2),
    ("Trop d'emails promotionnels, je me désabonne.", 2),
    ("Marque sérieuse, je commande depuis trois ans sans problème.", 5),
    ("Publicité trompeuse sur les soldes, les prix affichés étaient faux.", 1),
    ("Produit éthique et bien sourcé, c'est ce que je cherchais.", 5),
    ("Je ne recommanderai pas, expérience globalement décevante.", 1),
    ("Service client disponible en français, appréciable.", 4),
    ("Facture introuvable dans mon espace client.", 3),
    ("Aucun moyen de paiement en plusieurs fois pour ce montant.", 3),
    ("Le produit correspond exactement à la photo, très satisfait.", 5),
    ("Livraison en point relais impossible à modifier après commande.", 2),
    ("Site accessible, contrastes corrects, navigation au clavier possible.", 5),
    ("Commande annulée sans motif, aucune information reçue.", 1),
    ("Emballage soigné et produit protégé, merci.", 5),
    ("Délai annoncé de 48 h, colis reçu en huit jours.", 1),
]

SOURCES = ["enquete", "avis-site", "app-store", "support-email"]


def build(n: int) -> list[dict]:
    rng = random.Random(42)
    now = datetime.now(UTC)
    rows = []
    for index in range(n):
        text, rating = TEMPLATES[index % len(TEMPLATES)]
        # Variante de surface : la clé de dédoublonnage reste unique par external_id.
        variant = f" (commande #{1000 + index})" if index >= len(TEMPLATES) else ""
        rows.append(
            {
                "content": text + variant,
                "source": SOURCES[index % len(SOURCES)],
                "external_id": f"seed-{index:05d}",
                "rating": rating,
                "created_at": (
                    now - timedelta(days=rng.randint(0, 29), hours=rng.randint(0, 23))
                ).isoformat(),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Jeu de démonstration")
    parser.add_argument("--n", type=int, default=500, help="nombre de retours")
    parser.add_argument(
        "--no-analyze", action="store_true", help="insérer seulement, sans lancer le pipeline"
    )
    args = parser.parse_args()

    init_db()
    conn = connect()
    inserted = duplicates = 0
    for row in build(args.n):
        _, is_duplicate = insert_feedback(conn, **row)
        inserted += not is_duplicate
        duplicates += is_duplicate
    conn.execute(
        "INSERT INTO kv(key, value) VALUES('seeded', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (datetime.now(UTC).isoformat(),),
    )

    analyzed = 0
    if not args.no_analyze:
        from worker.llm.registry import from_db
        from worker.pipeline import run_pending

        analyzer, provider = from_db(conn)
        source = f"{provider['kind']}:{provider['model']}" if provider else "heuristique"
        analyzed = run_pending(conn, analyzer)
        print(f"moteur d'analyse : {source}")
    else:
        print("analyse non lancée (--no-analyze) : les retours restent en file")

    total = conn.execute("SELECT COUNT(*) AS n FROM feedback").fetchone()["n"]
    topics = conn.execute(
        """SELECT topic_key, COUNT(*) AS n FROM analysis WHERE is_current = 1
           GROUP BY topic_key ORDER BY n DESC LIMIT 5"""
    ).fetchall()
    print(f"insérés : {inserted} · doublons ignorés : {duplicates} · analysés : {analyzed}")
    print(f"total en base : {total} retours")
    print("top thèmes : " + ", ".join(f"{r['topic_key']} ({r['n']})" for r in topics))


if __name__ == "__main__":
    main()
