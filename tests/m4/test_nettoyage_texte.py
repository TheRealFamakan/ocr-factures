from m4_extraction.nettoyage_texte import normaliser_montant, normaliser_texte


def test_normaliser_texte_reduit_les_espaces():
    assert normaliser_texte("  Total\u00a0\u00a0TTC \n  120,00  ") == "Total TTC 120,00"


def test_normaliser_montant_accepte_le_format_francais():
    assert normaliser_montant("1 234,56 €") == 1234.56


def test_normaliser_montant_accepte_le_separateur_de_milliers_point():
    assert normaliser_montant("1.234,56 MAD") == 1234.56


def test_normaliser_montant_refuse_un_format_invalide():
    assert normaliser_montant("12,345.67") is None
