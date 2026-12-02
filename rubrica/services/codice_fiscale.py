from codicefiscale import codicefiscale
from geodati.models import Comune


class CodiceFiscaleService:

    def decode(self, codice_fiscale):
        result = codicefiscale.decode(codice_fiscale.upper())
        codice_istat = (result["birthplace"]["code"])
        comune = (Comune.objects.filter(codice_istat=codice_istat).first())
        return {
            "data_nascita": result["birthdate"].date(),
            "sesso": result["gender"],
            "comune": comune,
        }

    def valida(self, codice_fiscale):
        result = None
        if codice_fiscale:
            codice_fiscale = codice_fiscale.strip().upper()
            try:
                self.decode(codice_fiscale)
                return result
            except ValueError:
                return 'Codice Fiscale non valido'