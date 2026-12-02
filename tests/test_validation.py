from facture_extractor.schema import Facture
from facture_extractor.validation import controler, trouver_doublons


def facture(**kw) -> Facture:
    base = dict(
        fournisseur="ACME SAS", siret="81245367900027", numero_facture="F-1",
        date_facture="2026-10-01", date_echeance="2026-10-31",
        montant_ht=100.0, montant_tva=20.0, montant_ttc=120.0, taux_tva=20.0,
    )
    return Facture(**(base | kw))


def test_facture_coherente():
    assert controler(facture()) == []


def test_arrondi_tolere():
    assert controler(facture(montant_ht=33.33, montant_tva=6.67, montant_ttc=40.01)) == []


def test_total_faux():
    anomalies = controler(facture(montant_ttc=130.0))
    assert any("HT + TVA ≠ TTC" in a for a in anomalies)


def test_exoneration_293b():
    assert controler(facture(montant_tva=0, taux_tva=0, montant_ttc=100.0)) == []


def test_taux_inhabituel():
    assert any("inhabituel" in a for a in controler(facture(taux_tva=19.6, montant_tva=19.6, montant_ttc=119.6)))


def test_echeance_avant_facture():
    assert any("Échéance" in a for a in controler(facture(date_echeance="2026-09-01")))


def test_date_illisible():
    assert any("illisible" in a for a in controler(facture(date_facture="01/10/2026")))


def test_siret_invalide():
    assert any("SIRET" in a for a in controler(facture(siret="1234")))


def test_doublons():
    a, b = facture(), facture(fournisseur="  acme sas ")
    assert trouver_doublons([("a.pdf", a), ("b.pdf", b), ("c.pdf", facture(numero_facture="F-2"))]) == {"b.pdf": "a.pdf"}
