"""Listes de mots-clés et expressions régulières (français / anglais)."""
import re

REGEX_TOTAL = re.compile(r"t[o0]t[a4][l1i]")

MOTS_A_EVITER = ["subtotal", "sub total", "sous-total", "sous total", "total ht", "hors taxe",
                 "disc", "tax", "tva", "pb1", "ppn", "pajak", "service", "item",
                 "qty", "quantity"]


def total_a_eviter(texte):
    bas = texte.lower()
    if any(m in bas for m in MOTS_A_EVITER):
        return True
    if re.search(r"\b(?:incl|excl|includes|included)\b", bas):
        return True
    return "gst" in bas and "inclusive" not in bas

REGEX_CHANGE = re.compile(r"chan[gq9]e|kembali|rendu")

MOTS_CASH = ["cash", "tunai"]

MOTS_CARTE = ["credit", "debit", "edc", "gopay", "ovo", "dana", "card", "bayar"]

MOTS_HT      = ["subtotal", "sub total", "sous-total", "sous total", "total ht", "hors taxe", "montant ht"]

MOTS_TVA     = ["tva", "vat", "tax", "pb1", "ppn", "pajak"]

MOTS_SERVICE = ["service", "srv"]

MOTS_REMISE  = ["disc", "remise", "reduction", "réduction"]

REGEX_NUMERO = re.compile(
    r"(?:facture|invoice|bill|receipt|check|ticket|nota|inv)\b\s*(?:n\s*[°o]\.?|no\.?|num[ée]ro|number|#)?[\s:#\-]*([A-Za-z0-9][A-Za-z0-9\-/]{2,})",
    re.I)

MOTS_SOCIETE = r"\b(sdn|bhd|bnd|s\s*/\s*b|ltd|limited|plc|inc|corp|co|company|enterprise|enterprises|trading|perniagaan|restaurant|store|stores|mart|market|supermarket|cafe|bakery|shop|pharmacy|hardware|stationery|resources|industries|holdings|services|food|kopitiam|sarl|(?:o|d)wner\s+by)\b"

MOTS_SOCIETE_FORMELLE = (
    r"\b(sdn|bhd|bnd|s\s*/\s*b|ltd|limited|plc|inc|corp|company|enterprise|"
    r"enterprises|trading|resources|industries|holdings|services|sarl|"
    r"(?:o|d)wner\s+by)\b"
)

MOTS_IGNORES = [
    "tax invoice", "invoice", "facture", "receipt", "cash bill", "duplicate",
    "original", "copy", "welcome", "thank",
]

MOTS_FIN_ADRESSE = (
    r"\b(tel|telephone|phone|fax|gst|doc|document|invoice|receipt|date|cashier|table|"
    r"bill|slip|reg|company\s+(?:no|number)|br\s+(?:no|number)|no\s*:|order|time|"
    r"facture|ice|if|rc|client|devis|outlet|careline|session|st\s+id|description|"
    r"qty|quantity|price|prix|amount|sub\s*total|sous[\s-]*total|total)\b"
)

METHODES_FIABLES = ("position_total", "ligne_total", "montant_du")

# devise : (code, expression régulière). MYR = ringgit malaisien (SROIE), IDR = rupiah (CORD)
DEVISES = [("MAD", r"\bmad\b|\bdhs?\b"), ("MYR", r"\brm\b|\bmyr\b"), ("IDR", r"\brp\b|\bidr\b"),
           ("EUR", r"€|\beur\b|\beuros?\b|\b\d+(?:[.,]\d{2})?\s+e\b"), ("USD", r"\$|\busd\b")]