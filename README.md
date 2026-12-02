# 🧾 Facture Extractor : des factures PDF vers Excel, automatiquement

Un outil Python qui **lit un dossier de factures PDF** (y compris des scans), **en extrait les informations comptables grâce à un LLM** et produit un **fichier Excel propre et vérifié**.

> \\\*\\\*Le problème :\\\*\\\* saisir des factures à la main prend du temps et provoque des erreurs de frappe.
> \\\*\\\*La solution :\\\*\\\* déposer les PDF dans un dossier, lancer une commande et récupérer un tableau Excel prêt à l'emploi, où les factures douteuses sont signalées.

!\[Aperçu de l'export Excel](docs/apercu\_excel.png)

\---

## ✨ Fonctionnalités

* **Extraction par IA** : fournisseur, SIRET, numéro, dates, montants HT / TVA / TTC, taux de TVA, devise
* **PDF natifs et PDF scannés** : le texte est lu directement quand il existe ; sinon la page est envoyée en image au modèle (vision)
* **Contrôles de cohérence automatiques** :

  * HT + TVA = TTC (avec une tolérance d'arrondi)
  * taux de TVA français valides (20 %, 10 %, 5,5 %, 2,1 %, 0 %)
  * dates lisibles, échéance postérieure à la date de facture
  * format SIRET/SIREN
  * **détection des doublons** (même fournisseur + même numéro, même si le fichier a un autre nom)
* **Export Excel mis en forme** : lignes « À vérifier » surlignées, formats monétaires et dates, filtres, totaux en formules Excel, feuille dédiée aux anomalies
* **Cache** : une facture déjà traitée n'est pas renvoyée au modèle (gain de temps et de coût)
* **Robuste** : nouvel essai automatique si le modèle renvoie un JSON invalide ; un fichier en échec ne bloque pas le reste du lot
* **Fournisseur LLM au choix** : OpenAI ou n'importe quelle API compatible (Mistral, Ollama en local…)

## 🚀 Installation

```bash
git clone https://github.com/<votre-compte>/facture-extractor.git
cd facture-extractor
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\\\\Scripts\\\\activate
pip install -r requirements.txt
cp .env.example .env             # puis renseignez votre clé API
```

## ▶️ Utilisation

```bash
python -m facture\\\_extractor chemin/vers/factures/ -o factures.xlsx
```

Exemple de sortie :

```
\\\[1/8] 2026-10\\\_ImprimerieDuCanal\\\_F2026-0412.pdf
\\\[2/8] FAC\\\_EpicerieVerte\\\_10-2026.pdf
...
8 factures traitées en 14.2 s — 6 OK, 2 à vérifier, 0 en erreur
  ⚠ facture-transports-rapides-TR7781.pdf : HT + TVA ≠ TTC (280.00 + 56.00 ≠ 346.00, écart -10.00 €)
  ⚠ scan\\\_facture\\\_imprimerie\\\_copie.pdf : Doublon probable de 2026-10\\\_ImprimerieDuCanal\\\_F2026-0412.pdf
→ factures.xlsx
```

|Option|Rôle|
|-|-|
|`-o`, `--sortie`|Fichier Excel de sortie (défaut : `factures.xlsx`)|
|`-m`, `--model`|Modèle à utiliser (défaut : `gpt-4.1-mini`)|
|`--sans-cache`|Force une nouvelle extraction de toutes les factures|

### Utiliser un autre fournisseur que OpenAI

Dans le fichier `.env` :

```ini
# Exemple avec Ollama en local (aucune donnée ne sort de la machine)
OPENAI\\\_BASE\\\_URL=http://localhost:11434/v1
OPENAI\\\_API\\\_KEY=ollama
OPENAI\\\_MODEL=llama3.2-vision
```

## 🧪 Démo et mesure de la précision

Le dépôt contient un générateur de **8 factures fictives** aux mises en page variées. Plusieurs cas pièges y sont volontairement glissés : une facture sans TVA (auto-entrepreneur, art. 293 B), une TVA à 5,5 %, un total faux, un doublon et une facture scannée.

|Facture classique|Facture scannée|
|-|-|
|!\[](docs/exemple\_facture.png)|!\[](docs/exemple\_facture\_scannee.png)|

```bash
python scripts/generer\\\_factures\\\_demo.py              # crée factures\\\_demo/ + les valeurs attendues
python -m facture\\\_extractor factures\\\_demo/ -o demo.xlsx
python scripts/evaluer.py demo.xlsx                  # compare l'extraction aux valeurs attendues
```

`evaluer.py` compare chaque champ extrait à la valeur réelle et affiche un taux de précision, ce qui permet de comparer objectivement plusieurs modèles ou plusieurs prompts.

## 🏗️ Architecture

```
facture\\\_extractor/
├── pdf\\\_reader.py   # lecture du PDF : texte natif ou rendu en image si scanné
├── llm.py          # appel au LLM, sortie JSON validée par Pydantic, nouvel essai si erreur
├── schema.py       # modèle de données d'une facture
├── validation.py   # contrôles comptables et détection des doublons
├── pipeline.py     # orchestration du lot + cache
├── export.py       # export Excel mis en forme
└── \\\_\\\_main\\\_\\\_.py     # interface en ligne de commande
scripts/
├── generer\\\_factures\\\_demo.py
└── evaluer.py
tests/              # tests unitaires et de bout en bout (sans appel API)
```

**Choix techniques :**

* **Le LLM extrait, Python vérifie.** Un modèle peut se tromper : chaque résultat passe par des règles déterministes avant d'arriver dans l'Excel. Rien n'est validé à l'aveugle.
* **Pydantic** définit le format attendu ; il sert à la fois à guider le modèle (schéma JSON dans le prompt) et à valider sa réponse.
* **L'extraction est injectée dans le pipeline**, ce qui permet de tester toute la chaîne sans clé API.

## ✅ Tests

```bash
pytest
```

## 🔒 Confidentialité

Les factures contiennent des données sensibles. Avec un modèle local (Ollama), **aucun document ne quitte la machine**. Avec OpenAI, les données passent par leur API ; par défaut, elles ne sont pas utilisées pour entraîner les modèles.

## 🛠️ Pistes d'évolution

* Extraction des lignes de détail (désignation, quantité, prix unitaire)
* Surveillance d'un dossier ou d'une boîte mail, avec traitement automatique des nouvelles factures
* Envoi direct vers un logiciel comptable ou un Google Sheet
* Interface web (Streamlit) en glisser-déposer

\---

**Besoin d'automatiser un traitement de documents ou de données ?**
Je suis développeur Python freelance (automatisation, data, IA générative). [Me contacter sur Malt](https://www.malt.fr/profile/drissaitchaite)

