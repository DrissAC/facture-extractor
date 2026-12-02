# facture-extractor

Un script Python qui lit un dossier de factures PDF et en sort un tableau Excel : fournisseur, SIRET, numéro, dates, montants HT, TVA et TTC.

L'extraction est faite par un LLM (OpenAI par défaut), puis chaque facture est vérifiée par du code classique avant d'arriver dans le fichier. Si les montants ne tombent pas juste ou si une facture apparaît deux fois, la ligne est surlignée et l'anomalie est expliquée dans un onglet à part.

<img width="1535" height="200" alt="apercu_excel" src="https://github.com/user-attachments/assets/2db020a5-d6bc-4597-9d44-aa60d5e25909" />


## Pourquoi

Saisir des factures à la main est long, et on finit toujours par faire une faute de frappe dans un montant. Les LLM sont très bons pour lire des documents aux mises en page toutes différentes, mais on ne peut pas leur faire confiance les yeux fermés. L'idée est donc de laisser le modèle lire, puis de vérifier ce qu'il a compris.

## Installation

```bash
git clone https://github.com/DrissAC/facture-extractor.git
cd facture-extractor
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env             # puis mettre sa clé OpenAI dedans
```

## Utilisation

```bash
python -m facture\_extractor dossier\_factures/ -o factures.xlsx
```

Exemple de sortie :

```
\[1/8] 2026-10\_ImprimerieDuCanal\_F2026-0412.pdf
\[2/8] FAC\_EpicerieVerte\_10-2026.pdf
...
8 factures traitées en 14.2 s — 6 OK, 2 à vérifier, 0 en erreur
  ⚠ facture-transports-rapides-TR7781.pdf : HT + TVA ≠ TTC (280.00 + 56.00 ≠ 346.00, écart -10.00 €)
  ⚠ scan\_facture\_imprimerie\_copie.pdf : Doublon probable de 2026-10\_ImprimerieDuCanal\_F2026-0412.pdf
→ factures.xlsx
```

Options utiles : `-m` pour choisir le modèle (par défaut `gpt-4.1-mini`), et `--sans-cache` pour tout réextraire. Sinon, une facture déjà traitée n'est pas renvoyée au modèle.

Le script fonctionne aussi avec une API compatible OpenAI (Mistral, Ollama…) en renseignant `OPENAI\_BASE\_URL` dans le `.env`. Avec Ollama en local, les factures ne quittent pas la machine.

## Ce qui est vérifié

* HT + TVA = TTC, avec une tolérance de quelques centimes pour les arrondis
* le taux de TVA existe en France et correspond au montant de TVA
* les dates sont lisibles et l'échéance n'est pas antérieure à la date de facture
* le SIRET ou SIREN a le bon nombre de chiffres
* la même facture (même fournisseur, même numéro) n'apparaît pas deux fois

Les PDF scannés sont gérés : quand un PDF ne contient pas de texte, ses pages sont envoyées au modèle sous forme d'image.

## Tester avec les factures de démo

Le dossier `factures\_demo/` contient 8 factures fictives générées par `scripts/generer\_factures\_demo.py`, avec quelques pièges : une facture d'auto-entrepreneur sans TVA, une TVA à 5,5 %, un total faux, un doublon et une facture scannée.

```bash
python -m facture\_extractor factures\_demo/ -o demo.xlsx
python scripts/evaluer.py demo.xlsx
```

`evaluer.py` compare ce qui a été extrait aux vraies valeurs et donne un pourcentage de champs corrects. C'est pratique pour comparer deux modèles ou tester une modification du prompt.

Les tests (`pytest`) tournent sans clé API : le modèle y est simulé.

## Organisation du code

```
facture\_extractor/
  pdf\_reader.py   lecture du PDF (texte, ou image si scanné)
  llm.py          appel au modèle et validation de la réponse
  schema.py       format d'une facture (Pydantic)
  validation.py   contrôles et doublons
  pipeline.py     traitement du dossier et cache
  export.py       mise en forme de l'Excel
```

## Limites

Seuls les totaux sont extraits, pas les lignes de détail. Pour une facture avec plusieurs taux de TVA, le contrôle du taux peut lever une alerte alors que tout est correct ; la ligne passe alors simplement en « à vérifier ».

\---

Projet réalisé par Driss Ait-Chaite, développeur Python freelance. Contact : [Malt](https://www.malt.fr/profile/drissaitchaite)

