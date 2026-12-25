"""Tests du module P4. Lancer depuis la racine du dépôt :  python -m pytest tests/m4 -q"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from m4_extraction import extraire
from m4_extraction.entrees import organiser, texte_depuis_regions
from m4_extraction.nettoyage_texte import nettoyer_date_plus, nettoyer_nombre

FACTURE = """SOCIETE ATLAS SARL
ICE : 001234567000089
Facture N° FA-2026-0142
Date : 12/11/2026
Papier A4 10 45,00 450,00
Total HT 450,00
TVA 20% 90,00
Total TTC 540,00 MAD
"""


def test_nombres():
    assert nettoyer_nombre("1 234,56") == 1234.56
    assert nettoyer_nombre("45.000") == 45000.0
    assert nettoyer_nombre("1,234.56") == 1234.56


def test_dates():
    assert nettoyer_date_plus("Date : 12/11/2026") == "2026-11-12"
    assert nettoyer_date_plus("14 MAR 2018") == "2018-03-14"
    assert nettoyer_date_plus("pas de date ici") is None


def test_facture_complete():
    r = extraire("f1", FACTURE)
    assert r["fournisseur"] == "SOCIETE ATLAS SARL"
    assert r["numero_facture"] == "FA-2026-0142"
    assert r["date"] == "2026-11-12"
    assert r["devise"] == "MAD"
    assert (r["total_ht"], r["tva_taux"], r["tva_montant"], r["total_ttc"]) == (450.0, 20.0, 90.0, 540.0)
    assert r["needs_review"] is False


def test_total_incoherent_est_signale():
    r = extraire("f2", FACTURE.replace("540,00", "590,00"))
    assert r["needs_review"] is True
    assert any("HT + TVA" in w for w in r["warnings"])


def _morceau(texte, x1, y1, x2, y2):
    return {"text": texte, "quad": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]}


def test_total_par_position():
    # 'TOTAL' et son montant sont à la même hauteur ; le cash est plus bas : on ne doit pas le prendre
    regions = organiser([
        _morceau("TOTAL", 50, 100, 150, 120), _morceau("41,000", 300, 100, 380, 120),
        _morceau("CASH", 50, 130, 130, 150), _morceau("50.000", 300, 130, 380, 150),
    ])
    r = extraire("p1", texte_depuis_regions(regions), regions, profil="cord")
    assert r["total_ttc"] == 41000.0
    assert r["methode_total"] == "position_total"


def test_exemple_sroie():
    regions = organiser([
        _morceau("TAN WOON YANN", 72, 25, 326, 64),
        _morceau("BOOK TA .K(TAMAN DAYA) SDN BND", 50, 82, 440, 121),
        _morceau("789417-W", 205, 121, 285, 139),
        _morceau("NO.53 55,57 & 59, JALAN SAGU 18,", 110, 144, 383, 163),
        _morceau("TAMAN DAYA,", 192, 169, 299, 187),
        _morceau("81100 JOHOR BAHRU,", 162, 193, 334, 211),
        _morceau("JOHOR.", 217, 216, 275, 233),
        _morceau("DOCUMENT NO : TD01167104", 50, 342, 279, 359),
        _morceau("DATE:", 50, 372, 96, 390),
        _morceau("25/12/2018 8:13:39 PM", 165, 372, 342, 389),
        _morceau("TOTAL:", 50, 500, 120, 520), _morceau("9.00", 300, 500, 380, 520),
    ])
    r = extraire("s1", texte_depuis_regions(regions), regions)
    assert r["fournisseur"] == "BOOK TA .K(TAMAN DAYA) SDN BND"
    assert r["adresse"] == "NO.53 55,57 & 59, JALAN SAGU 18, TAMAN DAYA, 81100 JOHOR BAHRU, JOHOR."
    assert r["date"] == "2018-12-25"
    assert r["total_ttc"] == 9.0


def test_fournisseur_sans_numero_et_recolle_sur_deux_lignes():
    texte = (
        "TAN WOON YANN\n"
        "HOME MASTER HARDWARE & (519537-X)\n"
        "ELECTRICAL\n"
        "NO. 12, JALAN MAJU\n"
    )
    resultat = extraire("s2", texte)
    assert resultat["fournisseur"] == "HOME MASTER HARDWARE & ELECTRICAL"
    assert "519537" not in resultat["fournisseur"]
    assert resultat["adresse"] == "NO. 12, JALAN MAJU"


def test_fournisseur_ne_prend_pas_le_nom_de_personne():
    resultat = extraire(
        "s6",
        "TAN WOON YANN\nINDAH GIFT & HOME DECO\n27\nTAMAN JOHOR JAYA\n",
    )
    assert resultat["fournisseur"] == "INDAH GIFT & HOME DECO"


def test_fournisseur_recolle_plusieurs_lignes_de_raison_sociale():
    resultat = extraire(
        "s7",
        "AIK HUAT HARDWARE\nENTERPRISE (SETIA\nALAM) SDN BHD\n"
        "822737-X\nNO. 17-G\n(X) U13/X\n",
    )
    assert resultat["fournisseur"] == "AIK HUAT HARDWARE ENTERPRISE (SETIA ALAM) SDN BHD"
    assert resultat["adresse"].startswith("NO. 17-G")


def test_fournisseur_reconnait_le_suffixe_malaisien_s_sur_b():
    resultat = extraire(
        "s8",
        "BREWERY TAP\nDWNER BY CASTLE BLUE S/B\n(1035693-T)\nGST NO: 002108047360\n",
    )
    assert resultat["fournisseur"] == "OWNER BY CASTLE BLUE S/B"


def test_fournisseur_malaisien_sans_suffixe_corporatif():
    resultat = extraire("s9", "PERNIAGAAN ZHENG HUI\nJM0325955-V\nNO.59 JALAN PERMAS 9/5\n")
    assert resultat["fournisseur"] == "PERNIAGAAN ZHENG HUI"


def test_fournisseur_a_quatre_mots_n_est_pas_pris_pour_une_personne():
    resultat = extraire("s10", "YHM AEON TEBRAU CITY\nS117\nAEON TEBRAU CITY\n")
    assert resultat["fournisseur"] == "YHM AEON TEBRAU CITY"


def test_adresse_sarrete_aux_identifiants_et_telephone():
    for borne in ("COMPANY NO: 519537-X", "BR NO: 519537-X", "TELEPHONE: 0123456789"):
        resultat = extraire("s3", f"BOOK TA HARDWARE\n12, JALAN MAJU\n{borne}\nSUITE INTERDITE")
        assert resultat["adresse"] == "12, JALAN MAJU"

    resultat = extraire("s4", "BOOK TA HARDWARE\nTELEPHONE: 0123456789")
    assert resultat["adresse"] is None


def test_adresse_ignore_la_ligne_company_registration():
    resultat = extraire(
        "s11",
        "MR D.T.Y. (JOHOR) SDN BHD\n(CO.REG : 933109-X)\n"
        "LOT 1851-A & 1851-B\nKAWASAN PERINDUSTRIAN BALAKONG\n"
        "43300 SERI KEMBANGAN\n(MR DIY TESCO TERBAU)\n",
    )
    assert resultat["adresse"].startswith("LOT 1851-A & 1851-B")
    assert "MR DIY TESCO TERBAU" in resultat["adresse"]


def test_total_myr_arrondi_au_multiple_de_cinq_sen():
    resultat = extraire("s5", "BOOK TA HARDWARE\nTOTAL 60.31 MYR")
    assert resultat["total_ttc"] == 60.3