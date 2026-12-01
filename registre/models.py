import re
import datetime
from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class Structure(models.Model):
    region = models.CharField(max_length=100, verbose_name="Région", null=True, blank=True, help_text="Ex: DU CAVALLY")
    prefecture = models.CharField(max_length=100, verbose_name="Département / Préfecture")
    sous_prefecture = models.CharField(max_length=100, verbose_name="Sous-Préfecture", null=True, blank=True)
    commune = models.CharField(max_length=100, verbose_name="Commune / Mairie", null=True, blank=True)
    nom_centre = models.CharField(max_length=100, verbose_name="Nom du centre")
    
    # Le texte d'aide précise maintenant que c'est réservé aux communes
    logo = models.ImageField(upload_to='logos_structures/', null=True, blank=True, verbose_name="Logo (Communes uniquement)", help_text="Importez le logo officiel uniquement pour les Mairies/Communes.")

    class Meta:
        verbose_name = "Structure Administrative"
        verbose_name_plural = "Structures Administratives"

    def __str__(self):
        tutelle = self.commune if self.commune else self.sous_prefecture
        return f"{self.prefecture} > {tutelle} > {self.nom_centre}"

    # NOUVEAU : VERROUILLAGE SÉCURITÉ
    def clean(self):
        super().clean()
        # Si le champ 'commune' est vide (donc c'est une Sous-Préfecture) et qu'un logo est ajouté : on bloque.
        if not self.commune and self.logo:
            raise ValidationError({'logo': "Interdit : Le logo est strictement réservé aux Mairies/Communes. Une Sous-Préfecture ne doit pas avoir de logo spécifique."})


# ==========================================
# 2. CERTIFICATS
# ==========================================
class CertificatResidence(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro de Registre", unique=True)
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    
    nom = models.CharField(max_length=100, verbose_name="Nom")
    prenoms = models.CharField(max_length=150, verbose_name="Prénoms")
    sexe = models.CharField(max_length=1, choices=[('M', 'Masculin'), ('F', 'Féminin')], default='M', verbose_name="Sexe")
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité")
    profession = models.CharField(max_length=100, verbose_name="Profession", blank=True, null=True)
    
    piece_identite = models.CharField(max_length=100, verbose_name="Pièce d'identité (Type et N°)", help_text="Ex: CNI (CC) : BF. 38400...")
    adresse_locale = models.CharField(max_length=200, verbose_name="Adresse / Quartier")

    nom_pere = models.CharField(max_length=150, verbose_name="Fils/Fille de (Nom du père)", null=True, blank=True)
    nom_mere = models.CharField(max_length=150, verbose_name="et de (Nom de la mère)", null=True, blank=True)
    resident_depuis = models.CharField(max_length=4, verbose_name="Résident depuis (Année)", help_text="Ex: 2020", null=True, blank=True)

    class Meta:
        verbose_name = "Certificat de Résidence"
        verbose_name_plural = "Certificats de Résidence"

    def __str__(self):
        return f"Certificat N°{self.numero_certificat} - {self.nom} {self.prenoms}"

class CertificatCelibat(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", help_text="Ex: 012 RC/D.TLP/ SP-TLP")
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre_naissance = models.CharField(max_length=4, verbose_name="Année du Registre de Naissance", help_text="Ex: 1974")
    numero_acte_naissance = models.CharField(max_length=50, verbose_name="N° de l'acte de naissance")
    date_acte_naissance = models.DateField(verbose_name="Date de l'acte de naissance")
    nom_prenoms = models.CharField(max_length=200, verbose_name="Nom et Prénoms")
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité", default="Ivoirienne")
    domicile = models.CharField(max_length=150, verbose_name="Domicile")
    profession = models.CharField(max_length=100, verbose_name="Profession")

    class Meta:
        verbose_name = "Certificat de Célibat"
        verbose_name_plural = "Certificats de Célibat"

    def __str__(self):
        return f"Certificat N°{self.numero_certificat} - {self.nom_prenoms}"

class CertificatNonDeces(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", help_text="Ex: 2023/______/SP-TLP")
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre = models.CharField(max_length=4, verbose_name="Année du registre vérifié")
    nom_defunt = models.CharField(max_length=200, verbose_name="Nom et Prénoms du défunt")
    date_lieu_naissance_defunt = models.CharField(max_length=200, verbose_name="Né(e) le/vers et à", help_text="Ex: vers 1930 à Ziombli")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    date_deces = models.CharField(max_length=100, verbose_name="Date présumée du décès", help_text="Ex: 1er janvier 1975 ou 2009")
    lieu_deces = models.CharField(max_length=150, verbose_name="Lieu du décès", help_text="Ex: Ziombli, Sous-Préfecture de Toulépleu")
    nom_declarant = models.CharField(max_length=150, verbose_name="Nom du déclarant")
    infos_declarant = models.CharField(max_length=255, verbose_name="Infos (Naissance, profession, domicile)", help_text="Ex: né(e) le 29/12/1953 à Méo, Planteur à Méo")
    nom_temoin1 = models.CharField(max_length=150, verbose_name="Nom du 1er témoin")
    infos_temoin1 = models.CharField(max_length=255, verbose_name="Infos 1er témoin", help_text="Ex: né le 01/01/1954 à Ziombli, planteur à Ziombli")
    cni_temoin1 = models.CharField(max_length=200, verbose_name="Pièce d'identité 1er témoin", blank=True, null=True, help_text="Ex: CNI N° C 0099 2173 07 du 23/10/2009 à Toulepleu")
    nom_temoin2 = models.CharField(max_length=150, verbose_name="Nom du 2ème témoin", blank=True, null=True)
    infos_temoin2 = models.CharField(max_length=255, verbose_name="Infos 2ème témoin", blank=True, null=True)
    cni_temoin2 = models.CharField(max_length=200, verbose_name="Pièce d'identité 2ème témoin", blank=True, null=True)

    class Meta:
        verbose_name = "Certificat de Non Déclaration de Décès"
        verbose_name_plural = "Certificats de Non Déclaration de Décès"

    def __str__(self):
        return f"N°{self.numero_certificat} - Défunt: {self.nom_defunt}"

class CertificatDeclarationPerte(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", unique=True, help_text="Ex: 07 / RC/ DB/ SP-TINH")
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet/Maire)", help_text="Ex: Sorel M. Loukouri DIEBRE")

    nom = models.CharField(max_length=100, verbose_name="Nom du déclarant")
    prenoms = models.CharField(max_length=150, verbose_name="Prénoms du déclarant")
    date_naissance = models.CharField(max_length=100, verbose_name="Né(e) le / vers", help_text="Ex: 02 août 1987")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance", help_text="Ex: MTE koko (CIV)")

    nom_pere = models.CharField(max_length=150, verbose_name="Fils/Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")

    objet_perdu = models.CharField(max_length=200, verbose_name="Objet déclaré perdu", help_text="Ex: sa Carte d'Identité Nationale, son Passeport...")
    date_perte = models.CharField(max_length=100, verbose_name="Perdu depuis le", help_text="Ex: 20 juillet 2026")

    class Meta:
        verbose_name = "Certificat de Déclaration de Perte"
        verbose_name_plural = "Certificats de Déclaration de Perte"

    def __str__(self):
        return f"Perte N°{self.numero_certificat} - {self.nom} {self.prenoms}"

class CertificatNonDivorce(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", blank=True, null=True)
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre_naissance = models.CharField(max_length=4, verbose_name="Année du Registre de Naissance")
    numero_acte_naissance = models.CharField(max_length=50, verbose_name="N° de l'acte de naissance")
    date_acte_naissance = models.DateField(verbose_name="Date de l'acte de naissance")
    nom_prenoms = models.CharField(max_length=200, verbose_name="Nom et Prénoms")
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité", default="Ivoirienne")
    domicile = models.CharField(max_length=150, verbose_name="Domicile")
    profession = models.CharField(max_length=100, verbose_name="Profession")

    class Meta:
        verbose_name = "Certificat de Non Divorce"
        verbose_name_plural = "Certificats de Non Divorce"

    def __str__(self):
        return f"Non Divorce - {self.nom_prenoms}"

class CertificatNonRemariage(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", blank=True, null=True)
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre_naissance = models.CharField(max_length=4, verbose_name="Année du Registre de Naissance")
    numero_acte_naissance = models.CharField(max_length=50, verbose_name="N° de l'acte de naissance")
    date_acte_naissance = models.DateField(verbose_name="Date de l'acte de naissance")
    nom_prenoms = models.CharField(max_length=200, verbose_name="Nom et Prénoms")
    date_naissance = models.DateField(verbose_name="Date de naissance")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité", default="Ivoirienne")
    domicile = models.CharField(max_length=150, verbose_name="Domicile")
    profession = models.CharField(max_length=100, verbose_name="Profession")

    class Meta:
        verbose_name = "Certificat de Non Remariage"
        verbose_name_plural = "Certificats de Non Remariage"

    def __str__(self):
        return f"Non Remariage - {self.nom_prenoms}"

class CertificatNonSeparationCorps(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", blank=True, null=True)
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre_naissance = models.CharField(max_length=4, verbose_name="Année du Registre")
    numero_acte_naissance = models.CharField(max_length=50, verbose_name="N° de l'acte de naissance")
    date_acte_naissance = models.CharField(max_length=100, verbose_name="Date de l'acte de naissance", help_text="Ex: 07/01/1985")
    nom_prenoms = models.CharField(max_length=200, verbose_name="Nom et Prénoms")
    date_naissance = models.CharField(max_length=100, verbose_name="Né(e) le / vers", help_text="Ex: 01/01/1985 ou Vers 1925")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité", default="Ivoirienne")
    domicile = models.CharField(max_length=150, verbose_name="Domicile")
    profession = models.CharField(max_length=100, verbose_name="Profession")

    class Meta:
        verbose_name = "Certificat de Non Séparation de Corps"
        verbose_name_plural = "Certificats de Non Séparation de Corps"

    def __str__(self):
        return f"Non Séparation - {self.nom_prenoms}"

class CertificatVie(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_certificat = models.CharField(max_length=50, verbose_name="Numéro du Certificat", blank=True, null=True)
    date_etablissement = models.DateField(verbose_name="Date d'établissement")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier (Sous-préfet)")
    annee_registre_naissance = models.CharField(max_length=4, verbose_name="Année du Registre")
    numero_acte_naissance = models.CharField(max_length=50, verbose_name="N° de l'acte de naissance")
    date_acte_naissance = models.CharField(max_length=100, verbose_name="Date de l'acte de naissance")
    nom_prenoms = models.CharField(max_length=200, verbose_name="Nom et Prénoms")
    date_naissance = models.CharField(max_length=100, verbose_name="Né(e) le / vers", help_text="Ex: 31/12/1950 ou Vers 1925")
    lieu_naissance = models.CharField(max_length=100, verbose_name="Lieu de naissance")
    nom_pere = models.CharField(max_length=150, verbose_name="Fils / Fille de (Père)")
    nom_mere = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite = models.CharField(max_length=100, verbose_name="Nationalité", default="Ivoirienne")
    domicile = models.CharField(max_length=150, verbose_name="Domicile")
    profession = models.CharField(max_length=100, verbose_name="Profession")

    class Meta:
        verbose_name = "Certificat de Vie"
        verbose_name_plural = "Certificats de Vie"

    def __str__(self):
        return f"Certificat de Vie - {self.nom_prenoms}"


# ==========================================
# 3. ACTES (NAISSANCE, DÉCÈS, MARIAGE)
# ==========================================
class ActeNaissance(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_registre = models.CharField(max_length=50, verbose_name="N° de l'acte")
    annee_registre = models.CharField(max_length=4, verbose_name="Année du registre")
    date_declaration = models.DateField(verbose_name="Date de declaration", null=True, blank=True)

    nom_enfant = models.CharField(max_length=150, verbose_name="Nom de l'enfant")
    prenoms_enfant = models.CharField(max_length=200, verbose_name="Prénoms de l'enfant", blank=True, null=True)
    sexe = models.CharField(max_length=10, choices=[('M', 'Masculin'), ('F', 'Féminin')], verbose_name="Sexe")
    date_naissance = models.CharField(max_length=150, verbose_name="Date de naissance (ou Année)", blank=True, null=True, help_text="Ex: 12/05/2004 ou 2004")
    heure_naissance = models.TimeField(verbose_name="Heure de naissance", null=True, blank=True)
    lieu_naissance = models.CharField(max_length=200, verbose_name="Lieu de naissance")

    nom_pere = models.CharField(max_length=200, verbose_name="Nom et prénoms du père", blank=True, null=True)
    date_naissance_pere = models.CharField(max_length=150, verbose_name="Né le/vers (Père)", blank=True, null=True)
    profession_pere = models.CharField(max_length=150, verbose_name="Profession du père", blank=True, null=True)
    domicile_pere = models.CharField(max_length=200, verbose_name="Domicilié à (Père)", blank=True, null=True)
    nationalite_pere = models.CharField(max_length=100, verbose_name="Nationalité du père", default="Ivoirienne", blank=True, null=True)

    nom_mere = models.CharField(max_length=200, verbose_name="Nom et prénoms de la mère", blank=True, null=True)
    date_naissance_mere = models.CharField(max_length=150, verbose_name="Née le/vers (Mère)", blank=True, null=True)
    profession_mere = models.CharField(max_length=150, verbose_name="Profession de la mère", blank=True, null=True)
    domicile_mere = models.CharField(max_length=200, verbose_name="Domiciliée à (Mère)", blank=True, null=True)
    nationalite_mere = models.CharField(max_length=100, verbose_name="Nationalité de la mère", default="Ivoirienne", blank=True, null=True)

    date_mariage = models.CharField(max_length=150, verbose_name="Date de mariage", blank=True, null=True)
    conjoint_mariage = models.CharField(max_length=200, verbose_name="Conjoint(e)", blank=True, null=True)
    dissolution_mariage = models.CharField(max_length=150, verbose_name="Date de dissolution du mariage", blank=True, null=True)
    date_deces = models.CharField(max_length=150, verbose_name="Date de décès", blank=True, null=True)
    lieu_deces = models.CharField(max_length=200, verbose_name="Lieu de décès", blank=True, null=True)
    mention_mariage = models.BooleanField(default=False, verbose_name="Mention 'En vue de mariage'")

    declarant = models.CharField(max_length=255, blank=True, null=True, verbose_name="19. Sur la déclaration de (Déclarant)")
    signataires = models.CharField(max_length=255, blank=True, null=True, verbose_name="25/26. Nous avons signé (Signataires)")
    
    transcription_justice = models.TextField(verbose_name="Transcription de décision de justice", blank=True, null=True)
    nom_sous_prefet = models.CharField(max_length=150, verbose_name="Nom et Prénoms du Sous-préfet", blank=True, null=True, help_text="Ex: TRA Bi Bah Albert")
    nom_officier_creation = models.CharField(max_length=150, blank=True, null=True, verbose_name="Officier d'état civil (Créateur de l'acte)")

    class Meta:
        verbose_name = "Acte de Naissance"
        verbose_name_plural = "Actes de Naissance"
        # Le verrouillage absolu :
        constraints = [
            models.UniqueConstraint(
                fields=['structure', 'numero_registre', 'annee_registre'],
                name='unique_acte_naissance_par_centre'
            )
        ]


    def __str__(self):
        pr = self.prenoms_enfant if self.prenoms_enfant else ""
        return f"Acte N°{self.numero_registre} - {self.nom_enfant} {pr}"

    @property
    def infos_naissance_lettres(self):
        if not self.date_naissance:
            return ""
        valeur = str(self.date_naissance).strip()
        try:
            from num2words import num2words
            jours = ["premier", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", 
                     "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", 
                     "dix-neuf", "vingt", "vingt et un", "vingt-deux", "vingt-trois", "vingt-quatre", 
                     "vingt-cinq", "vingt-six", "vingt-sept", "vingt-huit", "vingt-neuf", "trente", "trente et un"]
            mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
            
            if '-' in valeur and len(valeur.split('-')) == 3:
                parts = valeur.split('-')
                y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                annee_lettres = num2words(y, lang='fr').replace('mille', 'mil')
                return f"{jours[d-1]} {mois[m-1]} {annee_lettres}"
            elif '/' in valeur and len(valeur.split('/')) == 3:
                parts = valeur.split('/')
                d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
                annee_lettres = num2words(y, lang='fr').replace('mille', 'mil')
                return f"{jours[d-1]} {mois[m-1]} {annee_lettres}"

            match = re.search(r'\b(19|20)\d{2}\b', valeur)
            if match:
                y = int(match.group())
                return num2words(y, lang='fr').replace('mille', 'mil')
        except Exception:
            pass
        return valeur 

    @property
    def date_declaration_lettres(self):
        if not self.date_declaration: return ""
        if isinstance(self.date_declaration, str): return self.date_declaration
        try:
            from num2words import num2words
            jours = ["premier", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", 
                     "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", 
                     "dix-neuf", "vingt", "vingt et un", "vingt-deux", "vingt-trois", "vingt-quatre", 
                     "vingt-cinq", "vingt-six", "vingt-sept", "vingt-huit", "vingt-neuf", "trente", "trente et un"]
            mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
            d = self.date_declaration
            annee_lettres = num2words(d.year, lang='fr').replace('mille', 'mil')
            return f"{jours[d.day-1]} {mois[d.month-1]} {annee_lettres}"
        except: return str(self.date_declaration)

    @property
    def heure_naissance_lettres(self):
        if not self.heure_naissance: return ""
        if isinstance(self.heure_naissance, str): return self.heure_naissance
        try:
            from num2words import num2words
            h, m = self.heure_naissance.hour, self.heure_naissance.minute
            if h == 0 and m == 0: return "minuit"
            elif h == 12 and m == 0: return "midi"
            heure_str = "minuit" if h == 0 else "midi" if h == 12 else f"{num2words(h, lang='fr')} heure{'s' if h > 1 else ''}"
            minute_str = "" if m == 0 else f" {num2words(m, lang='fr')} minute{'s' if m > 1 else ''}"
            return f"{heure_str}{minute_str}"
        except: return str(self.heure_naissance)

    def clean(self):
        super().clean()
        
        # On vérifie uniquement si la structure, le numéro et l'année sont renseignés
        if self.structure and self.numero_registre and self.annee_registre:
            # On cherche s'il existe déjà un acte avec les mêmes critères
            doublons = ActeNaissance.objects.filter(
                structure=self.structure,
                numero_registre=self.numero_registre,
                annee_registre=self.annee_registre
            )
            
            # Si on est en train de modifier un acte existant, on l'exclut de la recherche
            if self.pk:
                doublons = doublons.exclude(pk=self.pk)
                
            # Si un doublon est trouvé, on bloque la sauvegarde et on lève une erreur
            if doublons.exists():
                raise ValidationError({
                    'numero_registre': f"Erreur : L'acte N° {self.numero_registre} de l'année {self.annee_registre} existe déjà dans les registres de ce centre."
                })


class ActeDeces(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Centre d'État Civil")
    numero_registre = models.CharField(max_length=50, verbose_name="N° Acte")
    annee_registre = models.IntegerField(verbose_name="Année du registre")
    date_declaration = models.DateField(verbose_name="Date de déclaration")
    
    nom_defunt = models.CharField(max_length=150, verbose_name="Nom du défunt")
    prenoms_defunt = models.CharField(max_length=150, verbose_name="Prénoms du défunt")
    date_deces = models.DateField(verbose_name="Date du décès")
    heure_deces = models.TimeField(verbose_name="Heure du décès")
    lieu_deces = models.CharField(max_length=200, verbose_name="Lieu du décès")
    
    date_naissance_defunt = models.CharField(max_length=100, verbose_name="Date de naissance (ou 'Vers')")
    lieu_naissance_defunt = models.CharField(max_length=200, verbose_name="Lieu de naissance")
    profession_defunt = models.CharField(max_length=100, verbose_name="Profession")
    sexe = models.CharField(max_length=1, choices=[('M', 'Masculin'), ('F', 'Féminin')], default='M', verbose_name="Sexe")
    nationalite_defunt = models.CharField(
        max_length=100,
        default="Ivoirienne",
        blank=True,
        null=True,
        verbose_name="Nationalité du défunt"
    )    
    nom_pere = models.CharField(max_length=150, verbose_name="Nom du père", blank=True, null=True)
    nom_mere = models.CharField(max_length=150, verbose_name="Nom de la mère", blank=True, null=True)
    
    class Meta:
        verbose_name = "Acte de décès"
        constraints = [
            models.UniqueConstraint(
                fields=['structure', 'numero_registre', 'annee_registre'],
                name='unique_acte_deces_par_centre'
            )
        ]


    @property
    def date_deces_lettres(self):
        if not self.date_deces: return ""
        mois_fr = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
        jour, mois, annee = self.date_deces.day, mois_fr[self.date_deces.month - 1], self.date_deces.year
        jour_str = "premier" if jour == 1 else str(jour)
        try:
            from num2words import num2words
            if jour > 1: jour_str = num2words(jour, lang='fr')
            annee_str = num2words(annee, lang='fr').replace("mille", "mil")
        except:
            annee_str = str(annee)
            if 1900 <= annee < 2000: annee_str = f"mil neuf cent {annee - 1900}"
            elif 2000 <= annee < 2100:
                reste = annee - 2000
                annee_str = f"deux mil {reste}" if reste > 0 else "deux mil"
        return f"{jour_str} {mois} {annee_str}"

    @property
    def heure_deces_lettres(self):
        if not self.heure_deces: return ""
        try:
            from num2words import num2words
            heure = num2words(self.heure_deces.hour, lang='fr')
            minute = num2words(self.heure_deces.minute, lang='fr') if self.heure_deces.minute > 0 else ""
            return f"{heure} heures {minute}".strip()
        except:
            heure_str = f"{self.heure_deces.hour} heures"
            if self.heure_deces.minute > 0: heure_str += f" {self.heure_deces.minute}"
            return heure_str

class ActeMariage(models.Model):
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'état civil")
    numero_registre = models.CharField(max_length=50, verbose_name="N° de l'acte")
    annee_registre = models.CharField(max_length=4, verbose_name="Année du registre")
    date_mariage = models.DateField(verbose_name="Date du mariage")
    date_etablissement = models.DateField(verbose_name="Date d'établissement de l'extrait")
    nom_officier = models.CharField(max_length=150, verbose_name="Nom de l'Officier d'état civil")

    nom_prenoms_epoux = models.CharField(max_length=255, verbose_name="Nom et Prénoms de l'Époux")
    date_naissance_epoux = models.CharField(max_length=150, verbose_name="Né le / Vers")
    lieu_naissance_epoux = models.CharField(max_length=150, verbose_name="À (Lieu de naissance)")
    nationalite_epoux = models.CharField(max_length=100, verbose_name="Nationalité de l'époux", default="Ivoirienne")
    pere_epoux = models.CharField(max_length=150, verbose_name="Fils de (Père)")
    nationalite_pere_epoux = models.CharField(max_length=100, verbose_name="Nationalité du père", blank=True, null=True)
    mere_epoux = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite_mere_epoux = models.CharField(max_length=100, verbose_name="Nationalité de la mère", blank=True, null=True)
    domicile_parents_epoux = models.CharField(max_length=200, verbose_name="Domiciliés à (Parents)", blank=True, null=True)

    nom_prenoms_epouse = models.CharField(max_length=255, verbose_name="Nom et Prénoms de l'Épouse")
    date_naissance_epouse = models.CharField(max_length=150, verbose_name="Née le / Vers")
    lieu_naissance_epouse = models.CharField(max_length=150, verbose_name="À (Lieu de naissance)")
    nationalite_epouse = models.CharField(max_length=100, verbose_name="Nationalité de l'épouse", default="Ivoirienne")
    pere_epouse = models.CharField(max_length=150, verbose_name="Fille de (Père)")
    nationalite_pere_epouse = models.CharField(max_length=100, verbose_name="Nationalité du père", blank=True, null=True)
    mere_epouse = models.CharField(max_length=150, verbose_name="Et de (Mère)")
    nationalite_mere_epouse = models.CharField(max_length=100, verbose_name="Nationalité de la mère", blank=True, null=True)
    domicile_parents_epouse = models.CharField(max_length=200, verbose_name="Domiciliés à (Parents)", blank=True, null=True)

    mentions_marginales = models.TextField(blank=True, null=True, verbose_name="Mentions (Divorce, Décès, etc.)")

    class Meta:
        verbose_name = "Extrait de Mariage"
        verbose_name_plural = "Extraits de Mariage"
        constraints = [
            models.UniqueConstraint(
                fields=['structure', 'numero_registre', 'annee_registre'],
                name='unique_acte_mariage_par_centre'
            )
        ]


    def __str__(self):
        return f"Mariage N°{self.numero_registre} : {self.nom_prenoms_epoux} & {self.nom_prenoms_epouse}"

    @property
    def date_mariage_lettres(self):
        if not self.date_mariage: return ""
        try:
            from num2words import num2words
            jours = ["premier", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", 
                     "onze", "douze", "treize", "quatorze", "quinze", "seize", "dix-sept", "dix-huit", 
                     "dix-neuf", "vingt", "vingt et un", "vingt-deux", "vingt-trois", "vingt-quatre", 
                     "vingt-cinq", "vingt-six", "vingt-sept", "vingt-huit", "vingt-neuf", "trente", "trente et un"]
            mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
            d = self.date_mariage
            annee_lettres = num2words(d.year, lang='fr').replace('mille', 'mil')
            return f"{jours[d.day-1]} {mois[d.month-1]} {annee_lettres}"
        except: return str(self.date_mariage)

class AgentProfil(models.Model):
    ROLES = [
        ('AGENT', 'Agent Local (Mairie / Sous-Préfecture)'),
        ('REGIONAL', 'Administrateur Régional'),
        ('NATIONAL', 'Administrateur National (Base Centrale)'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil', verbose_name="Utilisateur")
    role = models.CharField(max_length=15, choices=ROLES, default='AGENT', verbose_name="Niveau d'accès")

    # Pour les Agents locaux (obligatoire pour eux, vide pour Régional/National)
    structure = models.ForeignKey(Structure, on_delete=models.RESTRICT, null=True, blank=True, verbose_name="Structure d'affectation")

    # Pour les Admins Régionaux (ex: "CAVALLY", "TONKPI", "ABIDJAN")
    region = models.CharField(max_length=100, blank=True, null=True, verbose_name="Région de supervision")

    telephone = models.CharField(max_length=15, blank=True, null=True, verbose_name="Téléphone")

    class Meta:
        verbose_name = "Profil Utilisateur"
        verbose_name_plural = "Profils Utilisateurs"

    def clean(self):
        super().clean()
        if self.role == 'REGIONAL':
            # Un admin régional supervise toute sa région, pas une seule structure
            self.structure = None
            if not self.region or not self.region.strip():
                raise ValidationError({'region': "Veuillez renseigner la région de supervision."})
            self.region = self.region.strip().upper()
        elif self.role == 'NATIONAL':
            self.structure = None
            self.region = None
        elif self.role == 'AGENT' and not self.structure:
            raise ValidationError({'structure': "Un agent local doit obligatoirement être affecté à une structure."})

    def __str__(self):
        if self.role == 'NATIONAL':
            return f"National : {self.user.username}"
        if self.role == 'REGIONAL':
            return f"Régional ({self.region}) : {self.user.username}"
        return f"Agent : {self.user.username} - {self.structure}"