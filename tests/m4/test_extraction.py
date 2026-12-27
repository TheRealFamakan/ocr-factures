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


def test_total_position_ne_prend_pas_le_total_du_resume_de_taxes():
    regions = organiser([
        _morceau("TOTAL", 50, 100, 150, 120), _morceau("112.45", 300, 100, 380, 120),
        _morceau("GST SUMMARY", 50, 150, 180, 170),
        _morceau("TOTAL", 50, 200, 150, 220), _morceau("106.10", 300, 200, 380, 220),
    ])
    r = extraire("p2", texte_depuis_regions(regions), regions)
    assert r["total_ttc"] == 112.45


def test_total_position_ignore_le_montant_de_la_mention_total_incl_gst():
    regions = organiser([
        _morceau("TOTAL ROUNDED", 50, 100, 200, 120), _morceau("26.60", 300, 100, 380, 120),
        _morceau("TOTAL INCLUDES 6% GST", 50, 150, 250, 170), _morceau("1.51", 300, 150, 380, 170),
    ])
    r = extraire("p3", texte_depuis_regions(regions), regions)
    assert r["total_ttc"] == 26.6


def test_total_position_garde_le_total_final_inclusif_de_gst():
    regions = organiser([
        _morceau("TOTAL INCL .6% GST", 50, 100, 220, 120), _morceau("1.51", 300, 100, 380, 120),
        _morceau("TOTAL SALES (INCLUSIVE OF GST)", 50, 150, 300, 170),
        _morceau("32.70", 350, 150, 430, 170),
    ])
    r = extraire("p4", texte_depuis_regions(regions), regions)
    assert r["total_ttc"] == 32.7


def test_cashier_dans_un_numero_de_facture_n_est_pas_un_paiement():
    r = extraire(
        "p5",
        "STATION: CASHIER BILL NO: LCS03908\nCASH 73.00\nCHANGE 0.00\n",
    )
    assert r["total_ttc"] == 73.0
    assert r["methode_total"] == "cash_moins_monnaie"


def test_total_qty_ne_devient_pas_le_total_a_payer():
    r = extraire(
        "p6",
        "TOTAL QTY = 1.00\nTOTAL INCL .6% GST RM\nSUB TOTAL RM\n15.00\n",
    )
    assert r["total_ttc"] == 15.0
    assert r["methode_total"] == "sous_total"


def test_montant_du_sur_une_ligne_to_precede_le_sous_total():
    r = extraire(
        "p7",
        "SUB TOTAL : RM 68.87\nGST/TAX 6% : RM 4.13\nTO : RM 73.00\n",
    )
    assert r["total_ttc"] == 73.0
    assert r["methode_total"] == "montant_du"
    assert r["needs_review"] is False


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


def test_facture_francaise_ignore_le_titre_et_le_telephone_comme_adresse():
    resultat = extraire(
        "s22",
        "FACTURE\nCélia Naudin\nFacture n°12345\n06/01/25\n"
        "123-456-7890\nhello@example.com\n123 Anywhere St, Amy City\n"
        "Sous total 4 650 E\nTVA 20% 930 E\nTotal TTC 5 580 E\n",
    )
    assert resultat["fournisseur"] == "Célia Naudin"
    assert resultat["adresse"] == "123 Anywhere St, Amy City"
    assert resultat["numero_facture"] == "12345"
    assert resultat["date"] == "2025-01-06"
    assert resultat["devise"] == "EUR"
    assert (resultat["total_ht"], resultat["tva_taux"], resultat["tva_montant"], resultat["total_ttc"]) == (
        4650.0, 20.0, 930.0, 5580.0
    )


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


def test_adresse_ignore_le_numero_entreprise_et_commence_au_no():
    resultat = extraire(
        "s12",
        "PERNIAGAAN ZHENG HUI\nJM0325955-V\nNO.59 JALAN PERMAS 9/5\n"
        "BANDAR BARU PERMAS JAYA\n81760 JOHOR BAHRU\nTEL: 07-3867524\n",
    )
    assert resultat["adresse"] == (
        "NO.59 JALAN PERMAS 9/5 BANDAR BARU PERMAS JAYA 81760 JOHOR BAHRU"
    )


def test_adresse_ignore_company_no_et_site_avant_l_adresse():
    resultat = extraire(
        "s13",
        "SUN WONG KUT SDN BHD\nCOMPANY NO: 20965-W\nSITE: 1046\n"
        "176 JLN SUNGEI BESI\n57100 KUALA LUMPUR.\nTELEPHONE: 03-9221345\n",
    )
    assert resultat["adresse"] == "176 JLN SUNGEI BESI 57100 KUALA LUMPUR."


def test_adresse_ecarte_le_nom_du_magasin_et_garde_le_nom_du_lieu():
    resultat = extraire(
        "s14",
        "OWNER BY CASTLE BLUE S/B\nGST NO: 002108047360\nAVTIVO PLAZA\n"
        "NO1.JALAN PJU 9/1\nBANDAR SRI D'SARA\nTEL: +603-62629219\n",
    )
    assert resultat["adresse"] == "AVTIVO PLAZA NO1.JALAN PJU 9/1 BANDAR SRI D'SARA"


def test_adresse_et_fournisseur_ne_prennent_pas_une_ligne_brn_pour_une_entreprise():
    resultat = extraire(
        "s15",
        "MR . DAKGALBI SOLARIS\nBRN GST NO . 000417619968 PRESIDENT : KANG\n"
        "NO . J-G-02\n480 KL\nGST NO .\n",
    )
    assert resultat["fournisseur"] == "MR . DAKGALBI SOLARIS"
    assert resultat["adresse"] == "NO . J-G-02 480 KL"


def test_fournisseur_prefere_la_raison_sociale_a_la_marque_du_magasin():
    resultat = extraire(
        "s16",
        "MYDIN MART SRI MUDA\nTRI SHAAS SDN BHD (12345-X)\n"
        "NO. 1 JALAN MAJU\n",
    )
    assert resultat["fournisseur"] == "TRI SHAAS SDN BHD"


def test_fournisseur_recolle_un_suffixe_juridique_separe():
    resultat = extraire(
        "s17",
        "PASARAYA BORONG PINTAR\nSDN BHD\nBR NO.: (124525-H)\n"
        "NO. 19 JALAN TASIK UTAMA\n",
    )
    assert resultat["fournisseur"] == "PASARAYA BORONG PINTAR SDN BHD"
    assert resultat["adresse"] == "NO. 19 JALAN TASIK UTAMA"


def test_fournisseur_ne_prend_pas_un_article_contenant_cafe():
    resultat = extraire(
        "s18",
        "RELAIS TOTAL OULMES\nAUTOROUTE RABAT MEKNES\n15000 KHEMISSET\n"
        "TEL: 05.22.95.66.66\nDESIGNATION\nCAFE CREME 12.00 2 24.00\n",
    )
    assert resultat["fournisseur"] == "RELAIS TOTAL OULMES"


def test_adresse_garde_le_nom_du_centre_commercial_apres_le_fournisseur():
    resultat = extraire(
        "s19",
        "GUARDIAN HEALTH AND BEAUTY SDN BHD\nGUARDIAN GIANT BREM MALL\n"
        "G-19 LEVEL G\nBREM MALL\nTEL: 03-62584088\n",
    )
    assert resultat["adresse"] == "GUARDIAN GIANT BREM MALL G-19 LEVEL G BREM MALL"


def test_nom_fournisseur_suivi_directement_d_une_rue_n_est_pas_un_nom_personne():
    resultat = extraire(
        "s20",
        "TAX INVOICE\nBHPETROL SUBANG AIRPORT\nJALAN LAPANGAN TERBANG SUBANG\n"
        "47200 SUBANG\nSELANGOR\nTEL: 03-9221345\n",
    )
    assert resultat["fournisseur"] == "BHPETROL SUBANG AIRPORT"
    assert resultat["adresse"].startswith("JALAN LAPANGAN TERBANG SUBANG")


def test_total_myr_arrondi_au_multiple_de_cinq_sen():
    resultat = extraire("s5", "BOOK TA HARDWARE\nTOTAL 60.31 MYR")
    assert resultat["total_ttc"] == 60.3
    resultat = extraire("s21", "BOOK TA HARDWARE\nTOTAL 10.33 MYR")
    assert resultat["total_ttc"] == 10.35