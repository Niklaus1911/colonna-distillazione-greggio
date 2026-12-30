"""Cartelle di consegna, tutte definite qui. C101_OUT permette di rigenerare altrove senza toccare i file consegnati."""
import os

CODICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.environ.get("C101_OUT") or os.path.dirname(CODICE)
DOCUMENTI, TAVOLE, MODELLO, TAGLIO, IMMAGINI, WEB = (os.path.join(ROOT, n) for n in (
    "1_documenti", "2_tavole", "3_modello_3d", "4_taglio", "5_immagini", "6_visualizzatore"))
