import os
import io
import re
import csv
import json
import qrcode
import base64
from io import StringIO, BytesIO
from datetime import datetime, date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core import serializers
from django.core.management import call_command
from django.db.models import Count, Q
from django.forms import modelform_factory
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from num2words import num2words

from .models import (
    ActeNaissance, ActeDeces, ActeMariage, AgentProfil,
    CertificatResidence, CertificatCelibat, CertificatNonDeces,
    CertificatNonDivorce, CertificatNonRemariage, CertificatNonSeparationCorps,
    CertificatVie, CertificatDeclarationPerte, Structure
)


def verification_publique_acte(request):
    context = {}
    
    if request.method == 'POST':
        numero_complet = request.POST.get('numero', '')
        annee = request.POST.get('annee', '')
        date_naiss = request.POST.get('date_naissance', '')

        numero_db = numero_complet.strip()
        if " du " in numero_complet.lower():
            numero_db = numero_complet.lower().split(" du ")[0].strip()

        date_naiss_fr = date_naiss
        if date_naiss and "-" in date_naiss:
            try:
                an, mois, jour = date_naiss.split("-")
                date_naiss_fr = f"{jour}/{mois}/{an}"
            except ValueError:
                pass

        try:
            acte = ActeNaissance.objects.filter(
                Q(numero_registre__iexact=numero_db) | Q(numero_registre__iexact=numero_complet.strip()),
                annee_registre=annee
            ).filter(
                Q(date_naissance__icontains=date_naiss) | Q(date_naissance__icontains=date_naiss_fr)
            ).first()

            if acte:
                nom_masque = acte.nom_enfant[0] + "*" * (len(acte.nom_enfant) - 1) if acte.nom_enfant else ""
                
                prenom_masque = ""
                if acte.prenoms_enfant:
                    mots_prenom = acte.prenoms_enfant.split()
                    prenoms_masques_liste = [mot[0] + "*" * (len(mot) - 1) for mot in mots_prenom]
                    prenom_masque = " ".join(prenoms_masques_liste)

                nom_centre = acte.structure.nom_centre if hasattr(acte.structure, 'nom_centre') else acte.structure.sous_prefecture

                context = {
                    'statut': 'trouve',
                    'message': '✅ ACTE AUTHENTIQUE',
                    'identite_masquee': f"{nom_masque} {prenom_masque}",
                    'centre': nom_centre,
                    'numero_complet': numero_complet, 
                    'annee': annee
                }
            else:
                context = {
                    'statut': 'introuvable',
                    'message': '❌ ACTE INTROUVABLE OU INFORMATIONS INCORRECTES',
                    'details': "Assurez-vous que le numéro, l'année et la date de naissance sont exactement ceux inscrits sur le document."
                }

        except Exception as e:
            context = {
                'statut': 'erreur',
                'message': '⚠️ ERREUR SYSTÈME',
                'details': "Une erreur est survenue lors de la vérification. Veuillez réessayer."
            }

    return render(request, 'publique/verification.html', context)


def home(request):
    return render(request, 'registre/home.html')


@login_required
def ajouter_acte(request):
    return redirect('service_ajouter', slug='naissances')


@login_required
def modifier_acte(request, pk):
    return redirect('service_modifier', slug='naissances', pk=pk)


def formater_date_parent_en_lettres(valeur):
    if not valeur or str(valeur).strip().lower() == 'none':
        return ""
    
    texte = str(valeur).strip()
    mois_fr = {
        1: "janvier", 2: "février", 3: "mars", 4: "avril",
        5: "mai", 6: "juin", 7: "juillet", 8: "août",
        9: "septembre", 10: "octobre", 11: "novembre", 12: "décembre"
    }

    # Cas 1 : "vers 1932" ou "Vers 1932"
    match_vers = re.match(r'^vers\s+(\d{4})$', texte, re.IGNORECASE)
    if match_vers:
        annee = int(match_vers.group(1))
        annee_lettres = num2words(annee, lang='fr').replace("mille", "mil")
        return f"vers {annee_lettres}"

    # Cas 2 : Uniquement une année (ex: "1932")
    if texte.isdigit() and len(texte) == 4:
        annee_lettres = num2words(int(texte), lang='fr').replace("mille", "mil")
        return f"en l'an {annee_lettres}"

    # Cas 3 : Date complète (objet date ou texte JJ/MM/AAAA ou AAAA-MM-JJ)
    dt = None
    if isinstance(valeur, (date, datetime)):
        dt = valeur
    else:
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                dt = datetime.strptime(texte, fmt)
                break
            except ValueError:
                continue

    if dt:
        jour_lettres = "premier" if dt.day == 1 else num2words(dt.day, lang='fr')
        mois_lettres = mois_fr[dt.month]
        annee_lettres = num2words(dt.year, lang='fr').replace("mille", "mil")
        return f"le {jour_lettres} {mois_lettres} {annee_lettres}"

    # Cas 4 : Texte libre (convertit quand même une année en chiffres s'il y en a une)
    def remplacer_annee(m):
        return num2words(int(m.group(0)), lang='fr').replace("mille", "mil")
    
    texte_converti = re.sub(r'\b(18|19|20)\d{2}\b', remplacer_annee, texte).replace("mille", "mil")
    if texte_converti.lower().startswith(("vers ", "en ", "le ")):
        return texte_converti
    return f"le {texte_converti}"


@login_required
def voir_extrait(request, pk):
    acte = get_object_or_404(ActeNaissance, pk=pk)
    
    # ----------------------------------------------------
    # 1. NETTOYAGE DES NOMS ET PRÉNOMS DE L'ENFANT
    # ----------------------------------------------------
    raw_prenom = acte.prenoms_enfant if acte.prenoms_enfant and str(acte.prenoms_enfant).strip().lower() != 'none' else ""
    raw_nom = acte.nom_enfant if acte.nom_enfant and str(acte.nom_enfant).strip().lower() != 'none' else ""
    
    prenoms_enfant_clean = str(raw_prenom).strip()
    nom_enfant_clean = str(raw_nom).strip()

    # Sécurité anti-doublon : retirer le nom s'il a été saisi à la fin du prénom
    if prenoms_enfant_clean.upper().endswith(nom_enfant_clean.upper()) and nom_enfant_clean != "":
        longueur_nom = len(nom_enfant_clean)
        prenoms_enfant_clean = prenoms_enfant_clean[:-longueur_nom].strip()

    # ----------------------------------------------------
    # 2. NETTOYAGE INTELLIGENT DE LA STRUCTURE (TUTELLE)
    # ----------------------------------------------------
    s = acte.structure
    est_commune = False
    tutelle_nom = "................"
    region_clean = "................"
    prefecture_clean = "................"
    centre_clean = "................"
    
    if s:
        if s.region and str(s.region).strip().lower() != 'none': 
            region_clean = str(s.region).strip().upper()
        if s.prefecture and str(s.prefecture).strip().lower() != 'none': 
            prefecture_clean = str(s.prefecture).strip().upper()
        if s.nom_centre and str(s.nom_centre).strip().lower() != 'none': 
            centre_clean = str(s.nom_centre).strip().upper()
        
        # Logique de détermination (Mairie vs Sous-préfecture)
        if s.commune and str(s.commune).strip().lower() != 'none':
            est_commune = True
            tutelle_nom = str(s.commune).strip().upper()
        elif s.sous_prefecture and str(s.sous_prefecture).strip().lower() != 'none':
            tutelle_nom = str(s.sous_prefecture).strip().upper()

    # ----------------------------------------------------
    # 3. GESTION DES DATES ET HEURES EN LETTRES
    # ----------------------------------------------------
    date_lettres = acte.infos_naissance_lettres
    traductions_mois = {
        "January": "janvier", "February": "février", "March": "mars", 
        "April": "avril", "May": "mai", "June": "juin", 
        "July": "juillet", "August": "août", "September": "septembre", 
        "October": "octobre", "November": "novembre", "December": "décembre"
    }
    if date_lettres:
        for en, fr in traductions_mois.items():
            date_lettres = date_lettres.replace(en, fr).replace(en.lower(), fr)
        date_lettres = date_lettres.replace("mille", "mil")
        if date_lettres.startswith("un "):
            date_lettres = date_lettres.replace("un ", "premier ", 1)

    mois_list = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    a_un_mois = any(m in date_lettres.lower() for m in mois_list) if date_lettres else False

    if date_lettres and not a_un_mois:
        phrase_date = f"En l'an {date_lettres}"
    else:
        phrase_date = f"Le {date_lettres}"
        
    phrase_heure = ""
    if acte.heure_naissance:
        h, m = acte.heure_naissance.hour, acte.heure_naissance.minute
        conv = {0: "zéro", 1: "une", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq", 6: "six", 7: "sept", 8: "huit", 9: "neuf", 10: "dix", 11: "onze", 12: "douze", 13: "treize", 14: "quatorze", 15: "quinze", 16: "seize", 17: "dix-sept", 18: "dix-huit", 19: "dix-neuf", 20: "vingt", 21: "vingt et une", 22: "vingt-deux", 23: "vingt-trois", 30: "trente", 40: "quarante", 50: "cinquante"}
        txt_h = conv.get(h, str(h)) + (" heure" if h <= 1 else " heures")
        txt_m = ""
        if m > 0:
            if m <= 20 or m in [30, 40, 50]: txt_m = " " + conv.get(m)
            else:
                d, u = divmod(m, 10)
                txt_m = f" {conv.get(d*10)}{' et ' if u == 1 else '-'}{conv.get(u)}"
        phrase_heure = f"à {txt_h}{txt_m}"

    sexe_enfant = getattr(acte, 'sexe', 'M')
    enfant_label = "Fille de " if sexe_enfant == 'F' else "Fils de "
    accord_ne = "née" if sexe_enfant == 'F' else "né"

    # ----------------------------------------------------
    # 4. FILIATION DÉTAILLÉE (DATES EN TOUTES LETTRES)
    # ----------------------------------------------------
    # PÈRE
    if acte.nom_pere and str(acte.nom_pere).strip().lower() != 'none' and str(acte.nom_pere).strip() != '':
        pere_info = f"{acte.nom_pere}"
        date_pere_lettres = formater_date_parent_en_lettres(acte.date_naissance_pere)
        if date_pere_lettres:
            pere_info += f", né {date_pere_lettres}"
        if acte.profession_pere and str(acte.profession_pere).strip().lower() != 'none':
            pere_info += f", {acte.profession_pere}"
        if acte.nationalite_pere and str(acte.nationalite_pere).strip().lower() != 'none':
            pere_info += f" de nationalité {str(acte.nationalite_pere).strip()}"
        if acte.domicile_pere and str(acte.domicile_pere).strip().lower() != 'none':
            pere_info += f" et domicilié à {acte.domicile_pere}"
        pere_label = enfant_label 
    else:
        pere_info = "de père inconnu"
        pere_label = ""

    # MÈRE
    if acte.nom_mere and str(acte.nom_mere).strip().lower() != 'none' and str(acte.nom_mere).strip() != '':
        mere_info = f"{acte.nom_mere}"
        date_mere_lettres = formater_date_parent_en_lettres(acte.date_naissance_mere)
        if date_mere_lettres:
            mere_info += f", née {date_mere_lettres}"
        if acte.profession_mere and str(acte.profession_mere).strip().lower() != 'none':
            mere_info += f", {acte.profession_mere}"
        if acte.nationalite_mere and str(acte.nationalite_mere).strip().lower() != 'none':
            mere_info += f" de nationalité {str(acte.nationalite_mere).strip()}"
        if acte.domicile_mere and str(acte.domicile_mere).strip().lower() != 'none':
            mere_info += f" et domiciliée à {acte.domicile_mere}"
        mere_label = "et de " 
    else:
        mere_info = "de mère inconnue"
        mere_label = "et "

    # ----------------------------------------------------
    # 5. GÉNÉRATION DU QR CODE
    # ----------------------------------------------------
    date_str = acte.date_declaration.strftime('%d/%m/%Y') if acte.date_declaration else ""
    prefixe_tutelle = f"MAIRIE DE {tutelle_nom}" if est_commune else f"SP DE {tutelle_nom}"
    qr_data = f"{prefixe_tutelle}\nACTE N: {acte.numero_registre} DU {date_str}\nNOM: {nom_enfant_clean}\nPRENONS: {prenoms_enfant_clean}\nSEXE: {sexe_enfant}".upper()
    
    qr = qrcode.QRCode(version=1, box_size=4, border=0)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    context = {
        'acte': acte,
        'prenoms_enfant_clean': prenoms_enfant_clean,
        'nom_enfant_clean': nom_enfant_clean,
        'est_commune': est_commune,
        'tutelle_nom': tutelle_nom,
        'region_clean': region_clean,
        'prefecture_clean': prefecture_clean,
        'centre_clean': centre_clean,
        'phrase_date': phrase_date,
        'phrase_heure': phrase_heure,
        'pere_info': pere_info,
        'pere_label': pere_label,
        'mere_info': mere_info,
        'mere_label': mere_label,
        'qr_base64': qr_base64,
        'accord_ne': accord_ne
    }
    return render(request, 'registre/extrait_naissance.html', context)


@login_required
def exporter_donnees_completes_json(request):
    donnees = (
        list(Structure.objects.all()) +
        list(CertificatResidence.objects.all()) +
        list(CertificatCelibat.objects.all()) +
        list(CertificatNonDeces.objects.all()) +
        list(CertificatNonDivorce.objects.all()) +
        list(CertificatNonRemariage.objects.all()) +
        list(CertificatNonSeparationCorps.objects.all()) +
        list(CertificatVie.objects.all()) +
        list(CertificatDeclarationPerte.objects.all()) +
        list(ActeNaissance.objects.all()) +
        list(ActeDeces.objects.all()) +
        list(ActeMariage.objects.all())
    )
    data_json = serializers.serialize('json', donnees, ensure_ascii=False, indent=4)
    response = HttpResponse(data_json, content_type='application/json; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="sauvegarde_integrale_etat_civil.json"'
    return response


@login_required
def importer_donnees_web(request):
    if request.method == 'POST' and request.FILES.get('fichier_json'):
        fichier = request.FILES['fichier_json']
        try:
            contenu_json = fichier.read().decode('utf-8')
            donnees_usb = json.loads(contenu_json)
            
            stats = {"crees": 0, "mis_a_jour": 0}
            
            map_modeles = {
                'registre.certificatresidence': CertificatResidence,
                'registre.certificatcelibat': CertificatCelibat,
                'registre.certificatnondeces': CertificatNonDeces,
                'registre.certificatnondivorce': CertificatNonDivorce,
                'registre.certificatnonremariage': CertificatNonRemariage,
                'registre.certificatnonseparationcorps': CertificatNonSeparationCorps,
                'registre.certificatvie': CertificatVie,
                'registre.certificatdeclarationperte': CertificatDeclarationPerte,
            }

            for element in donnees_usb:
                modele = element.get('model')
                champs = element.get('fields')
                
                if not modele or not champs:
                    continue
                    
                structure_id = None
                if 'structure' in champs:
                    structure_id = champs.pop('structure')
                    champs['structure_id'] = structure_id

                if modele == 'registre.structure':
                    structure_existante = Structure.objects.filter(
                        sous_prefecture=champs.get('sous_prefecture')
                    ).first()
                    
                    if structure_existante:
                        for cle, valeur in champs.items():
                            setattr(structure_existante, cle, valeur)
                        structure_existante.save()
                        stats["mis_a_jour"] += 1
                    else:
                        Structure.objects.create(**champs)
                        stats["crees"] += 1

                elif modele == 'registre.actenaissance':
                    acte_existant = ActeNaissance.objects.filter(
                        numero_registre=champs.get('numero_registre'),
                        annee_registre=champs.get('annee_registre'),
                        structure_id=structure_id  
                    ).first()
                    
                    if acte_existant:
                        for cle, valeur in champs.items():
                            setattr(acte_existant, cle, valeur)
                        acte_existant.save()
                        stats["mis_a_jour"] += 1
                    else:
                        ActeNaissance.objects.create(**champs)
                        stats["crees"] += 1

                elif modele == 'registre.actedeces':
                    acte_existant = ActeDeces.objects.filter(
                        numero_registre=champs.get('numero_registre'),
                        annee_registre=champs.get('annee_registre'),
                        structure_id=structure_id  
                    ).first()
                    
                    if acte_existant:
                        for cle, valeur in champs.items():
                            setattr(acte_existant, cle, valeur)
                        acte_existant.save()
                        stats["mis_a_jour"] += 1
                    else:
                        ActeDeces.objects.create(**champs)
                        stats["crees"] += 1

                elif modele == 'registre.actemariage':
                    acte_existant = ActeMariage.objects.filter(
                        numero_registre=champs.get('numero_registre'),
                        annee_registre=champs.get('annee_registre'),
                        structure_id=structure_id  
                    ).first()
                    
                    if acte_existant:
                        for cle, valeur in champs.items():
                            setattr(acte_existant, cle, valeur)
                        acte_existant.save()
                        stats["mis_a_jour"] += 1
                    else:
                        ActeMariage.objects.create(**champs)
                        stats["crees"] += 1
                        
                elif modele in map_modeles:
                    ModelClass = map_modeles[modele]
                    
                    filtre_recherche = {}
                    
                    if 'numero_certificat' in champs:
                        filtre_recherche['numero_certificat'] = champs.get('numero_certificat')
                        
                    if 'nom' in champs:
                        filtre_recherche['nom'] = champs.get('nom')
                    elif 'nom_prenoms' in champs:
                        filtre_recherche['nom_prenoms'] = champs.get('nom_prenoms')
                        
                    if structure_id:
                        filtre_recherche['structure_id'] = structure_id 
                        
                    certif_existant = ModelClass.objects.filter(**filtre_recherche).first()
                    
                    if certif_existant:
                        for cle, valeur in champs.items():
                            setattr(certif_existant, cle, valeur)
                        certif_existant.save()
                        stats["mis_a_jour"] += 1
                    else:
                        ModelClass.objects.create(**champs)
                        stats["crees"] += 1

            messages.success(request, f"✅ Importation intelligente réussie ! {stats['crees']} nouveaux enregistrements, {stats['mis_a_jour']} mis à jour.")
        except Exception as e:
            messages.error(request, f"❌ Erreur lors de l'analyse du fichier : {str(e)}")
        
        return HttpResponseRedirect(request.path)

    return render(request, 'registre/importer_donnees.html')


@login_required
def exporter_actes_csv(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="Registre_Naissance_2026.csv"'
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Numéro', 'Date Déclaration', 'Sexe', 'Nom', 'Prénoms'])
    for acte in ActeNaissance.objects.all():
        writer.writerow([acte.numero_registre, acte.date_declaration, acte.sexe, acte.nom_enfant, acte.prenoms_enfant])
    return response


@login_required
def exporter_deces_csv(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="Registre_Deces_2026.csv"'
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Numéro', 'Date Déclaration', 'Sexe', 'Nom Défunt', 'Prénoms Défunt', 'Date Décès'])
    for d in ActeDeces.objects.all():
        writer.writerow([d.numero_registre, d.date_declaration, d.sexe, d.nom_defunt, d.prenoms_defunt, d.date_deces])
    return response


@login_required
def exporter_mariage_csv(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="Registre_Mariage_2026.csv"'
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Numéro', 'Année Registre', 'Date Mariage', 'Époux', 'Épouse'])
    for m in ActeMariage.objects.all():
        writer.writerow([m.numero_registre, m.annee_registre, m.date_mariage, m.nom_prenoms_epoux, m.nom_prenoms_epouse])
    return response


def imprimer_certificat_residence(request, certificat_id):
    c = get_object_or_404(CertificatResidence, id=certificat_id)
    structure = c.structure if c.structure else Structure.objects.first()

    date_str = c.date_etablissement.strftime('%d/%m/%Y') if c.date_etablissement else ""
    
    est_commune = False
    tutelle_nom = ""
    if structure:
        if structure.commune and str(structure.commune).strip().lower() != 'none':
            est_commune = True
            tutelle_nom = str(structure.commune).strip().upper()
        elif structure.sous_prefecture and str(structure.sous_prefecture).strip().lower() != 'none':
            tutelle_nom = str(structure.sous_prefecture).strip().upper()
            
    prefixe_tutelle = f"COMMUNE DE {tutelle_nom}" if est_commune else f"SP DE {tutelle_nom}"
    
    qr_data = f"{prefixe_tutelle}\nCERTIFICAT RESIDENCE N: {c.numero_certificat} DU {date_str}\nNOM: {c.nom} {c.prenoms}".upper()
    
    qr = qrcode.QRCode(version=1, box_size=4, border=0)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    context = {
        'certificat': c,
        'structure': structure,
        'qr_base64': qr_base64
    }
    return render(request, 'registre/certificat_residence_print.html', context)


def imprimer_certificat_perte(request, certificat_id):
    c = get_object_or_404(CertificatDeclarationPerte, id=certificat_id)
    structure = c.structure if c.structure else Structure.objects.first()

    date_str = c.date_etablissement.strftime('%d/%m/%Y') if c.date_etablissement else ""
    
    est_commune = False
    tutelle_nom = ""
    if structure:
        if structure.commune and str(structure.commune).strip().lower() != 'none':
            est_commune = True
            tutelle_nom = str(structure.commune).strip().upper()
        elif structure.sous_prefecture and str(structure.sous_prefecture).strip().lower() != 'none':
            tutelle_nom = str(structure.sous_prefecture).strip().upper()
            
    prefixe_tutelle = f"COMMUNE DE {tutelle_nom}" if est_commune else f"SP DE {tutelle_nom}"
    
    qr_data = f"{prefixe_tutelle}\nPERTE N: {c.numero_certificat} DU {date_str}\nNOM: {c.nom} {c.prenoms}\nOBJET: {c.objet_perdu}".upper()
    
    qr = qrcode.QRCode(version=1, box_size=4, border=0)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    context = {
        'certificat': c,
        'structure': structure,
        'qr_base64': qr_base64
    }
    return render(request, 'registre/certificat_perte_print.html', context)


def cgu(request):
    return render(request, 'registre/cgu.html')


def confidentialite(request):
    return render(request, 'registre/confidentialite.html')


# ============================================================
# CONFIGURATION DES SERVICES DE L'ESPACE AGENT (PORTAIL WEB)
# ============================================================
SERVICES_CONFIG = {
    'naissances': {
        'titre': 'Actes de Naissance', 'icone': '👶', 'model': ActeNaissance,
        'search_fields': ['numero_registre', 'nom_enfant', 'prenoms_enfant', 'nom_mere'],
        'print_url': lambda obj: f"/extrait/{obj.id}/",
        'copie_url': lambda obj: f"/admin/acte_naissance/{obj.id}/copie_integrale/",
        'sections': [
            ("1. L'ENFANT ET LE REGISTRE", [
                'structure', 'numero_registre', 'annee_registre', 'date_declaration',
                'nom_enfant', 'prenoms_enfant', 'sexe', 'date_naissance', 'heure_naissance', 'lieu_naissance'
            ]),
            ("2. FILIATION (PÈRE ET MÈRE)", [
                'nom_pere', 'date_naissance_pere', 'profession_pere', 'domicile_pere', 'nationalite_pere',
                'nom_mere', 'date_naissance_mere', 'profession_mere', 'domicile_mere', 'nationalite_mere'
            ]),
            ("3. MENTIONS ÉVENTUELLES", [
                'date_mariage', 'conjoint_mariage', 'dissolution_mariage',
                'date_deces', 'lieu_deces', 'mention_mariage'
            ]),
            ("4. OFFICIERS, SIGNATAIRES ET TRANSCRIPTION", [
                'nom_sous_prefet', 'nom_officier_creation', 'declarant', 'signataires', 'transcription_justice'
            ]),
        ],
    },
    'mariages': {
        'titre': 'Actes de Mariage', 'icone': '💍', 'model': ActeMariage,
        'search_fields': ['numero_registre', 'nom_prenoms_epoux', 'nom_prenoms_epouse'],
        'print_url': lambda obj: f"/admin/acte_mariage/{obj.id}/imprimer/",
        'sections': [
            ("1. INFORMATIONS DU REGISTRE", [
                'structure', 'numero_registre', 'annee_registre', 'date_mariage', 'date_etablissement', 'nom_officier'
            ]),
            ("2. L'ÉPOUX (LE MARI)", [
                'nom_prenoms_epoux', 'date_naissance_epoux', 'lieu_naissance_epoux', 'nationalite_epoux',
                'pere_epoux', 'nationalite_pere_epoux', 'mere_epoux', 'nationalite_mere_epoux', 'domicile_parents_epoux'
            ]),
            ("3. L'ÉPOUSE (LA FEMME)", [
                'nom_prenoms_epouse', 'date_naissance_epouse', 'lieu_naissance_epouse', 'nationalite_epouse',
                'pere_epouse', 'nationalite_pere_epouse', 'mere_epouse', 'nationalite_mere_epouse', 'domicile_parents_epouse'
            ]),
            ("4. MENTIONS MARGINALES", ['mentions_marginales']),
        ],
    },
    'deces': {
        'titre': 'Actes de Décès', 'icone': '🕊️', 'model': ActeDeces,
        'search_fields': ['numero_registre', 'nom_defunt', 'prenoms_defunt'],
        'print_url': lambda obj: f"/admin/registre/actedeces/{obj.id}/imprimer/",
        'sections': [
            ("1. INFORMATIONS DU DÉCÈS ET REGISTRE", [
                'structure', 'numero_registre', 'annee_registre', 'date_declaration',
                'nom_defunt', 'prenoms_defunt', 'sexe', 'date_deces', 'heure_deces', 'lieu_deces'
            ]),
            ("2. INFORMATIONS DU DÉFUNT", [
                'date_naissance_defunt', 'lieu_naissance_defunt', 'profession_defunt',
                'nationalite_defunt', 'nom_pere', 'nom_mere'
            ]),
        ],
    },
    'residence': {
        'titre': 'Certificats de Résidence', 'icone': '🏠', 'model': CertificatResidence,
        'search_fields': ['numero_certificat', 'nom', 'prenoms'],
        'print_url': lambda obj: f"/certificat/{obj.id}/imprimer/",
    },
    'celibat': {
        'titre': 'Certificats de Célibat', 'icone': '📄', 'model': CertificatCelibat,
        'search_fields': ['numero_certificat', 'nom_prenoms'],
        'print_url': lambda obj: f"/admin/certificat_celibat/{obj.id}/imprimer/",
    },
    'vie': {
        'titre': 'Certificats de Vie', 'icone': '❤️', 'model': CertificatVie,
        'search_fields': ['numero_certificat', 'nom_prenoms'],
        'print_url': lambda obj: f"/admin/certificat_vie/{obj.id}/imprimer/",
    },
    'perte': {
        'titre': 'Déclarations de Perte', 'icone': '🔍', 'model': CertificatDeclarationPerte,
        'search_fields': ['numero_certificat', 'nom', 'prenoms', 'objet_perdu'],
        'print_url': lambda obj: f"/certificat-perte/{obj.id}/imprimer/",
    },
    'non-deces': {
        'titre': 'Non-Déclaration de Décès', 'icone': '📋', 'model': CertificatNonDeces,
        'search_fields': ['numero_certificat', 'nom_defunt'],
        'print_url': lambda obj: f"/admin/certificat_non_deces/{obj.id}/imprimer/",
    },
    'non-divorce': {
        'titre': 'Certificats de Non-Divorce', 'icone': '📋', 'model': CertificatNonDivorce,
        'search_fields': ['numero_certificat', 'nom_prenoms'],
        'print_url': lambda obj: f"/admin/certificat_non_divorce/{obj.id}/imprimer/",
    },
    'non-remariage': {
        'titre': 'Certificats de Non-Remariage', 'icone': '📋', 'model': CertificatNonRemariage,
        'search_fields': ['numero_certificat', 'nom_prenoms'],
        'print_url': lambda obj: f"/admin/certificat_non_remariage/{obj.id}/imprimer/",
    },
    'non-separation': {
        'titre': 'Non-Séparation de Corps', 'icone': '📋', 'model': CertificatNonSeparationCorps,
        'search_fields': ['numero_certificat', 'nom_prenoms'],
        'print_url': lambda obj: f"/admin/certificat_non_separation/{obj.id}/imprimer/",
    },
}


def get_entete_et_filtre_structure(request, queryset):
    """Applique le cloisonnement multi-tenant (Commune / Sous-Préfecture / Régional / National)."""
    if request.user.is_superuser:
        return "Administration Centrale", queryset
    if hasattr(request.user, 'profil'):
        profil = request.user.profil
        if profil.role == 'NATIONAL':
            return "Administration Centrale", queryset
        if profil.role == 'REGIONAL' and profil.region:
            return f"Direction Régionale : {profil.region.upper()}", queryset.filter(structure__region__iexact=profil.region)
        if profil.structure:
            s = profil.structure
            if s.commune:
                return f"Commune de {s.commune}", queryset.filter(structure__commune=s.commune)
            return f"Sous-Préfecture de {s.sous_prefecture}", queryset.filter(structure__sous_prefecture=s.sous_prefecture)
    return "Structure non affectée", queryset.none()


def formater_libelle_liste(slug, obj):
    """Affiche le numéro complet avec la date de déclaration pour les actes."""
    if slug == 'naissances':
        date_dec = obj.date_declaration.strftime('%d/%m/%Y') if obj.date_declaration else ""
        ref = f"Acte N° {obj.numero_registre} du {date_dec}" if date_dec else f"Acte N° {obj.numero_registre}"
        prenoms = obj.prenoms_enfant or ""
        return f"{ref} — {obj.nom_enfant} {prenoms}".strip()

    if slug == 'deces':
        date_dec = obj.date_declaration.strftime('%d/%m/%Y') if obj.date_declaration else ""
        ref = f"Acte N° {obj.numero_registre} du {date_dec}" if date_dec else f"Acte N° {obj.numero_registre}"
        return f"{ref} — {obj.nom_defunt} {obj.prenoms_defunt}".strip()

    if slug == 'mariages':
        date_m = obj.date_mariage.strftime('%d/%m/%Y') if obj.date_mariage else ""
        ref = f"Acte N° {obj.numero_registre} du {date_m}" if date_m else f"Acte N° {obj.numero_registre}"
        return f"{ref} — {obj.nom_prenoms_epoux} & {obj.nom_prenoms_epouse}"

    return str(obj)


@login_required
def dashboard(request):
    entete, qs_naiss = get_entete_et_filtre_structure(request, ActeNaissance.objects.all())
    _, qs_mar = get_entete_et_filtre_structure(request, ActeMariage.objects.all())
    _, qs_dec = get_entete_et_filtre_structure(request, ActeDeces.objects.all())

    certif_models = [
        CertificatResidence, CertificatCelibat, CertificatVie, CertificatDeclarationPerte,
        CertificatNonDeces, CertificatNonDivorce, CertificatNonRemariage, CertificatNonSeparationCorps
    ]
    total_certificats = sum(get_entete_et_filtre_structure(request, m.objects.all())[1].count() for m in certif_models)

    # Récupération des années disponibles pour la génération du registre annuel des naissances
    annees_brutes = qs_naiss.values_list('annee_registre', flat=True).distinct().order_by('-annee_registre')
    annees_disponibles = [a for a in annees_brutes if a and str(a).strip() != '']

    return render(request, 'registre/dashboard.html', {
        'active_slug': 'dashboard',
        'entete_structure': entete,
        'total_naissances': qs_naiss.count(),
        'total_mariages': qs_mar.count(),
        'total_deces': qs_dec.count(),
        'total_certificats': total_certificats,
        'annees_disponibles': annees_disponibles,
    })


def _filtrer_date_flexible(qs, field_name, valeur_date):
    """Filtre une date qu'elle soit enregistrée en texte (JJ/MM/AAAA) ou en DateField."""
    val = valeur_date.strip().replace('-', '/')
    filtre = Q(**{f"{field_name}__icontains": val})
    try:
        dt = datetime.strptime(val, '%d/%m/%Y').date()
        filtre |= Q(**{field_name: dt})
    except ValueError:
        pass
    return qs.filter(filtre)


def _appliquer_recherche_deux_niveaux(qs, slug, q_reference, q_nom, q_prenoms, q_date, q_mere):
    """Applique la recherche à 2 niveaux : Référence complète OU Identité du citoyen."""
    est_certificat = slug not in ['naissances', 'mariages', 'deces']
    champ_num = 'numero_certificat' if est_certificat else 'numero_registre'

    # --- NIVEAU 1 : RECHERCHE PAR RÉFÉRENCE COMPLÈTE (ex: 1170 du 22/09/2022) ---
    if q_reference:
        ref_clean = q_reference.strip()
        ref_lower = ref_clean.lower()

        if " du " in ref_lower:
            morceaux = ref_lower.split(" du ", 1)
            num = morceaux[0].strip()
            date_str = morceaux[1].strip().replace('-', '/')
            nums = [num, str(int(num))] if num.isdigit() else [num]

            filtre_num = Q(**{f"{champ_num}__in": nums}) | Q(**{f"{champ_num}__iexact": num})
            filtre_date = Q()

            try:
                date_obj = datetime.strptime(date_str, '%d/%m/%Y').date()
                if slug in ['naissances', 'deces']:
                    filtre_date = Q(date_declaration=date_obj)
                    if slug == 'naissances':
                        filtre_date |= Q(date_naissance__icontains=date_str)
                elif slug == 'mariages':
                    filtre_date = Q(date_mariage=date_obj) | Q(date_etablissement=date_obj)
                else:
                    filtre_date = Q(date_etablissement=date_obj)
            except ValueError:
                if slug == 'naissances':
                    filtre_date = Q(date_naissance__icontains=date_str)

            # Couvre aussi le cas où la référence complète a été saisie telle quelle en base
            qs = qs.filter((filtre_num & filtre_date) | Q(**{f"{champ_num}__iexact": ref_clean}))
        else:
            qs = qs.filter(**{f"{champ_num}__icontains": ref_clean})

    # --- NIVEAU 2 : RECHERCHE PAR IDENTITÉ DU CITOYEN ---
    if q_nom:
        if slug == 'naissances':
            qs = qs.filter(nom_enfant__icontains=q_nom)
        elif slug in ['deces', 'non-deces']:
            qs = qs.filter(nom_defunt__icontains=q_nom)
        elif slug == 'mariages':
            qs = qs.filter(nom_prenoms_epoux__icontains=q_nom)
        elif slug in ['residence', 'perte']:
            qs = qs.filter(nom__icontains=q_nom)
        else:
            qs = qs.filter(nom_prenoms__icontains=q_nom)

    if q_prenoms:
        if slug == 'naissances':
            qs = qs.filter(prenoms_enfant__icontains=q_prenoms)
        elif slug == 'deces':
            qs = qs.filter(prenoms_defunt__icontains=q_prenoms)
        elif slug == 'mariages':
            qs = qs.filter(nom_prenoms_epouse__icontains=q_prenoms)
        elif slug in ['residence', 'perte']:
            qs = qs.filter(prenoms__icontains=q_prenoms)

    if q_date:
        if slug == 'naissances':
            qs = _filtrer_date_flexible(qs, 'date_naissance', q_date)
        elif slug == 'deces':
            qs = _filtrer_date_flexible(qs, 'date_deces', q_date)
        elif slug == 'mariages':
            qs = _filtrer_date_flexible(qs, 'date_mariage', q_date)
        else:
            qs = _filtrer_date_flexible(qs, 'date_etablissement', q_date)

    if q_mere and slug in ['naissances', 'deces']:
        qs = qs.filter(nom_mere__icontains=q_mere)

    return qs


@login_required
def service_liste(request, slug):
    config = SERVICES_CONFIG.get(slug)
    if not config:
        raise Http404("Service introuvable")

    entete, qs = get_entete_et_filtre_structure(request, config['model'].objects.all().order_by('-id'))

    q_reference = request.GET.get('q_reference', '').strip()
    q_nom = request.GET.get('q_nom', '').strip()
    q_prenoms = request.GET.get('q_prenoms', '').strip()
    q_date = request.GET.get('q_date', '').strip()
    q_mere = request.GET.get('q_mere', '').strip()

    recherche_active = any([q_reference, q_nom, q_prenoms, q_date, q_mere])
    if recherche_active:
        qs = _appliquer_recherche_deux_niveaux(qs, slug, q_reference, q_nom, q_prenoms, q_date, q_mere)

    items = []
    for obj in qs[:100]:
        items.append({
            'obj': obj,
            'libelle': formater_libelle_liste(slug, obj),
            'print_url': config['print_url'](obj) if 'print_url' in config else None,
            'copie_url': config['copie_url'](obj) if 'copie_url' in config else None,
        })

    return render(request, 'registre/service_liste.html', {
        'active_slug': slug,
        'entete_structure': entete,
        'config': config,
        'items': items,
        'q_reference': q_reference,
        'q_nom': q_nom,
        'q_prenoms': q_prenoms,
        'q_date': q_date,
        'q_mere': q_mere,
        'recherche_active': recherche_active,
    })


@login_required
def service_formulaire(request, slug, pk=None):
    config = SERVICES_CONFIG.get(slug)
    if not config:
        raise Http404("Service introuvable")

    ModelClass = config['model']
    entete, qs_autorise = get_entete_et_filtre_structure(request, ModelClass.objects.all())
    instance = get_object_or_404(qs_autorise, pk=pk) if pk else None

    FormClass = modelform_factory(ModelClass, fields='__all__')
    form = FormClass(request.POST or None, instance=instance)

    # Restreindre la liste des centres à la tutelle de l'agent
    if 'structure' in form.fields and not request.user.is_superuser and hasattr(request.user, 'profil'):
        profil = request.user.profil
        if profil.structure:
            s = profil.structure
            if s.commune:
                form.fields['structure'].queryset = Structure.objects.filter(commune=s.commune)
            else:
                form.fields['structure'].queryset = Structure.objects.filter(sous_prefecture=s.sous_prefecture)
            if not instance:
                form.fields['structure'].initial = s
        elif profil.role == 'REGIONAL' and profil.region:
            form.fields['structure'].queryset = Structure.objects.filter(region__iexact=profil.region)

    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        if not request.user.is_superuser and hasattr(request.user, 'profil') and request.user.profil.structure and not obj.structure:
            obj.structure = request.user.profil.structure
        obj.save()
        messages.success(request, f"✅ Enregistrement sauvegardé avec succès ({config['titre']}).")
        return redirect('service_liste', slug=slug)

    # Regroupement des champs par section
    sections_form = []
    if 'sections' in config:
        champs_places = set()
        for titre_sec, noms_champs in config['sections']:
            champs_sec = [form[nom] for nom in noms_champs if nom in form.fields]
            champs_places.update(noms_champs)
            if champs_sec:
                sections_form.append((titre_sec, champs_sec))
        restants = [form[nom] for nom in form.fields if nom not in champs_places]
        if restants:
            sections_form.append(("AUTRES INFORMATIONS", restants))
    else:
        sections_form.append((config['titre'].upper(), list(form)))

    return render(request, 'registre/service_form.html', {
        'active_slug': slug,
        'entete_structure': entete,
        'config': config,
        'form': form,
        'sections_form': sections_form,
        'action': 'Modifier' if instance else 'Ajouter',
    })


# ============================================================
# OUTILS DU TABLEAU DE BORD (REGISTRE ANNUEL, EXCEL, BACKUP)
# ============================================================
@login_required
def imprimer_registre_annuel(request):
    annee = request.GET.get('annee', str(timezone.now().year)).strip()
    entete, qs = get_entete_et_filtre_structure(request, ActeNaissance.objects.all())
    actes = qs.filter(annee_registre=annee).order_by('structure__nom_centre', 'numero_registre')

    return render(request, 'registre/registre_annuel_print.html', {
        'actes': actes,
        'annee': annee,
        'total': actes.count(),
        'date_edition': timezone.now(),
        'entete_structure': entete,
    })


@login_required
def sauvegarder_base_sqlite(request):
    db_path = str(settings.DATABASES['default']['NAME'])
    if not os.path.exists(db_path):
        messages.error(request, "Fichier de base de données introuvable.")
        return redirect('dashboard')

    nom_fichier = f'sauvegarde_etat_civil_{timezone.now().strftime("%d_%m_%Y")}.sqlite3'
    return FileResponse(open(db_path, 'rb'), as_attachment=True, filename=nom_fichier)


@login_required
def importer_naissances_excel(request):
    entete, _ = get_entete_et_filtre_structure(request, ActeNaissance.objects.none())

    if request.method == "POST":
        csv_file = request.FILES.get('csv_file')
        if not csv_file or not csv_file.name.lower().endswith('.csv'):
            messages.error(request, "Veuillez sélectionner un fichier au format CSV (séparateur point-virgule ';').")
            return redirect('importer_naissances_excel')

        try:
            decoded_file = csv_file.read().decode('utf-8-sig')
            reader = csv.reader(io.StringIO(decoded_file), delimiter=';')
            try:
                header = next(reader)
            except StopIteration:
                messages.error(request, "Le fichier sélectionné est vide.")
                return redirect('importer_naissances_excel')

            compteur_ajouts = 0
            compteur_doublons = 0
            is_old_format = len(header) < 15

            agent_structure = None
            if hasattr(request.user, 'profil') and request.user.profil.structure:
                agent_structure = request.user.profil.structure

            def parse_date(d_str):
                if not d_str:
                    return None
                d_str = str(d_str).strip()
                for fmt in ('%d/%m/%Y', '%Y-%m-%d'):
                    try:
                        return datetime.strptime(d_str, fmt).date()
                    except ValueError:
                        continue
                return None

            def parse_time(t_str):
                if not t_str:
                    return None
                try:
                    return datetime.strptime(str(t_str).strip(), '%H:%M').time()
                except ValueError:
                    return None

            for row in reader:
                if len(row) < 4:
                    continue

                if is_old_format:
                    numero = row[0].strip()
                    date_dec = parse_date(row[1]) if len(row) > 1 else None
                    annee = str(date_dec.year) if date_dec else str(timezone.now().year)
                    if " du " in numero.lower():
                        numero = numero.lower().split(" du ")[0].strip()

                    structure = agent_structure or Structure.objects.get_or_create(
                        nom_centre="CENTRE INCONNU",
                        defaults={'region': 'À DÉFINIR', 'prefecture': 'À DÉFINIR', 'sous_prefecture': "CENTRE INCONNU"}
                    )[0]

                    if ActeNaissance.objects.filter(numero_registre=numero, annee_registre=annee, structure=structure).exists():
                        compteur_doublons += 1
                        continue

                    ActeNaissance.objects.create(
                        numero_registre=numero,
                        annee_registre=annee,
                        date_declaration=date_dec,
                        structure=structure,
                        sexe=row[2].strip() if len(row) > 2 else 'M',
                        nom_enfant=row[3].strip() if len(row) > 3 else '',
                        prenoms_enfant=row[4].strip() if len(row) > 4 else '',
                        lieu_naissance=row[5].strip() if len(row) > 5 else '',
                        nom_pere=row[6].strip() if len(row) > 6 else '',
                        nom_mere=row[7].strip() if len(row) > 7 else '',
                    )
                    compteur_ajouts += 1
                else:
                    if len(row) < 26:
                        continue
                    numero = row[0].strip()
                    annee = row[1].strip()
                    centre_nom = row[3].strip() or "CENTRE INCONNU"

                    structure = agent_structure or Structure.objects.get_or_create(
                        nom_centre=centre_nom,
                        defaults={'region': 'À DÉFINIR', 'prefecture': 'À DÉFINIR', 'sous_prefecture': centre_nom}
                    )[0]

                    if ActeNaissance.objects.filter(numero_registre=numero, annee_registre=annee, structure=structure).exists():
                        compteur_doublons += 1
                        continue

                    ActeNaissance.objects.create(
                        numero_registre=numero,
                        annee_registre=annee,
                        date_declaration=parse_date(row[2]),
                        structure=structure,
                        nom_enfant=row[4],
                        prenoms_enfant=row[5],
                        sexe=row[6],
                        date_naissance=row[7],
                        heure_naissance=parse_time(row[8]),
                        lieu_naissance=row[9],
                        nom_pere=row[10],
                        date_naissance_pere=row[11],
                        profession_pere=row[12],
                        domicile_pere=row[13],
                        nationalite_pere=row[14],
                        nom_mere=row[15],
                        date_naissance_mere=row[16],
                        profession_mere=row[17],
                        domicile_mere=row[18],
                        nationalite_mere=row[19],
                        date_mariage=row[20],
                        conjoint_mariage=row[21],
                        dissolution_mariage=row[22],
                        date_deces=row[23],
                        lieu_deces=row[24],
                        transcription_justice=row[25],
                        nom_sous_prefet=row[26] if len(row) > 26 else "",
                        nom_officier_creation=row[27] if len(row) > 27 else "",
                    )
                    compteur_ajouts += 1

            messages.success(request, f"✅ Importation terminée : {compteur_ajouts} acte(s) ajouté(s), {compteur_doublons} doublon(s) ignoré(s).")
            return redirect('service_liste', slug='naissances')

        except Exception as e:
            messages.error(request, f"Erreur lors de l'importation : {str(e)}")
            return redirect('importer_naissances_excel')

    return render(request, 'registre/importer_excel.html', {
        'entete_structure': entete,
    })


# ============================================================
# REDIRECTION AUTOMATIQUE SELON LE RÔLE APRÈS CONNEXION
# ============================================================
@login_required
def redirection_espace(request):
    if request.user.is_superuser:
        return redirect('national_dashboard')
    if hasattr(request.user, 'profil'):
        role = request.user.profil.role
        if role == 'NATIONAL':
            return redirect('national_dashboard')
        if role == 'REGIONAL':
            return redirect('regional_dashboard')
    return redirect('dashboard')


# ============================================================
# ESPACE ADMINISTRATION RÉGIONALE
# ============================================================
def _verifier_acces_regional(request):
    if request.user.is_superuser:
        return True, request.GET.get('region', '')
    if hasattr(request.user, 'profil') and request.user.profil.role == 'REGIONAL' and request.user.profil.region:
        return True, request.user.profil.region.strip()
    return False, None


@login_required
def regional_dashboard(request):
    autorise, region_nom = _verifier_acces_regional(request)
    if not autorise:
        messages.error(request, "Accès réservé à l'Administration Régionale.")
        return redirect('redirection_espace')

    structures = Structure.objects.filter(region__iexact=region_nom) if region_nom else Structure.objects.all()
    naissances = ActeNaissance.objects.filter(structure__in=structures)
    mariages = ActeMariage.objects.filter(structure__in=structures)
    deces = ActeDeces.objects.filter(structure__in=structures)
    agents = AgentProfil.objects.filter(role='AGENT', structure__in=structures).select_related('user', 'structure')

    stats_centres = []
    for s in structures.order_by('prefecture', 'nom_centre'):
        stats_centres.append({
            'structure': s,
            'naissances': ActeNaissance.objects.filter(structure=s).count(),
            'mariages': ActeMariage.objects.filter(structure=s).count(),
            'deces': ActeDeces.objects.filter(structure=s).count(),
        })

    return render(request, 'registre/regional_dashboard.html', {
        'espace': 'REGIONAL',
        'active_menu': 'reg_dashboard',
        'region_nom': region_nom or "Toutes les régions",
        'total_structures': structures.count(),
        'total_agents': agents.count(),
        'total_naissances': naissances.count(),
        'total_mariages': mariages.count(),
        'total_deces': deces.count(),
        'stats_centres': stats_centres,
    })


@login_required
def regional_agents(request):
    autorise, region_nom = _verifier_acces_regional(request)
    if not autorise:
        return redirect('redirection_espace')

    structures = Structure.objects.filter(region__iexact=region_nom).order_by('prefecture', 'nom_centre') if region_nom else Structure.objects.all()

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        telephone = request.POST.get('telephone', '').strip()
        structure_id = request.POST.get('structure_id')

        if not username or not password or not structure_id:
            messages.error(request, "Veuillez remplir l'identifiant, le mot de passe et la structure.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, f"L'identifiant '{username}' existe déjà.")
        else:
            structure_cible = get_object_or_404(structures, id=structure_id)
            user = User.objects.create_user(
                username=username, password=password,
                first_name=first_name, last_name=last_name, is_staff=True
            )
            AgentProfil.objects.create(
                user=user, role='AGENT', structure=structure_cible,
                region=structure_cible.region, telephone=telephone
            )
            messages.success(request, f"✅ Compte agent '{username}' créé pour {structure_cible.nom_centre}.")
            return redirect('regional_agents')

    agents = AgentProfil.objects.filter(role='AGENT', structure__in=structures).select_related('user', 'structure').order_by('-id')
    return render(request, 'registre/regional_agents.html', {
        'espace': 'REGIONAL',
        'active_menu': 'reg_agents',
        'region_nom': region_nom or "Toutes les régions",
        'structures': structures,
        'agents': agents,
    })


@login_required
def regional_structures(request):
    autorise, region_nom = _verifier_acces_regional(request)
    if not autorise:
        return redirect('redirection_espace')

    structures = Structure.objects.filter(region__iexact=region_nom).order_by('prefecture', 'nom_centre') if region_nom else Structure.objects.all()

    if request.method == 'POST':
        action = request.POST.get('action', 'creer')

        # Mise à jour du logo d'une Mairie déjà enregistrée
        if action == 'maj_logo':
            struct_id = request.POST.get('structure_id')
            logo_fichier = request.FILES.get('logo')
            structure_cible = get_object_or_404(structures, id=struct_id)
            if not structure_cible.commune:
                messages.error(request, "Seules les Communes / Mairies peuvent avoir un logo personnalisé.")
            elif not logo_fichier:
                messages.error(request, "Veuillez sélectionner une image avant d'enregistrer.")
            else:
                structure_cible.logo = logo_fichier
                structure_cible.save()
                messages.success(request, f"✅ Logo enregistré pour la Commune de {structure_cible.commune} ({structure_cible.nom_centre}).")
            return redirect('regional_structures')

        # Création d'une nouvelle structure
        prefecture = request.POST.get('prefecture', '').strip()
        type_tutelle = request.POST.get('type_tutelle', 'sous_prefecture')
        nom_tutelle = request.POST.get('nom_tutelle', '').strip()
        nom_centre = request.POST.get('nom_centre', '').strip()
        logo_fichier = request.FILES.get('logo') if type_tutelle == 'commune' else None

        if not prefecture or not nom_tutelle or not nom_centre:
            messages.error(request, "Tous les champs obligatoires doivent être remplis.")
        else:
            Structure.objects.create(
                region=region_nom or request.POST.get('region', '').strip(),
                prefecture=prefecture,
                commune=nom_tutelle if type_tutelle == 'commune' else None,
                sous_prefecture=nom_tutelle if type_tutelle == 'sous_prefecture' else None,
                nom_centre=nom_centre,
                logo=logo_fichier
            )
            messages.success(request, f"✅ Centre '{nom_centre}' ajouté à la région {region_nom}.")
            return redirect('regional_structures')

    return render(request, 'registre/regional_structures.html', {
        'espace': 'REGIONAL',
        'active_menu': 'reg_structures',
        'region_nom': region_nom or "Toutes les régions",
        'structures': structures,
    })


# ============================================================
# ESPACE ADMINISTRATION NATIONALE (BASE CENTRALE)
# ============================================================
def _verifier_acces_national(request):
    if request.user.is_superuser:
        return True
    return hasattr(request.user, 'profil') and request.user.profil.role == 'NATIONAL'


@login_required
def national_dashboard(request):
    if not _verifier_acces_national(request):
        messages.error(request, "Accès réservé à l'Administration Nationale.")
        return redirect('redirection_espace')

    q = request.GET.get('q', '').strip()
    resultats_recherche = None
    if q:
        resultats_recherche = ActeNaissance.objects.filter(
            Q(numero_registre__icontains=q) | Q(nom_enfant__icontains=q) | Q(prenoms_enfant__icontains=q)
        ).select_related('structure').order_by('-id')[:50]

    regions_brutes = Structure.objects.exclude(region__isnull=True).exclude(region='').values_list('region', flat=True).distinct()
    stats_regions = []
    for reg in sorted(set(r.strip().upper() for r in regions_brutes)):
        s_reg = Structure.objects.filter(region__iexact=reg)
        stats_regions.append({
            'region': reg,
            'centres': s_reg.count(),
            'naissances': ActeNaissance.objects.filter(structure__in=s_reg).count(),
            'mariages': ActeMariage.objects.filter(structure__in=s_reg).count(),
            'deces': ActeDeces.objects.filter(structure__in=s_reg).count(),
        })

    return render(request, 'registre/national_dashboard.html', {
        'espace': 'NATIONAL',
        'active_menu': 'nat_dashboard',
        'total_regions': len(stats_regions),
        'total_structures': Structure.objects.count(),
        'total_naissances': ActeNaissance.objects.count(),
        'total_mariages': ActeMariage.objects.count(),
        'total_deces': ActeDeces.objects.count(),
        'stats_regions': stats_regions,
        'q': q,
        'resultats_recherche': resultats_recherche,
    })


@login_required
def national_regionaux(request):
    if not _verifier_acces_national(request):
        return redirect('redirection_espace')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        region = request.POST.get('region', '').strip().upper()
        telephone = request.POST.get('telephone', '').strip()

        if not username or not password or not region:
            messages.error(request, "Veuillez renseigner l'identifiant, le mot de passe et la région.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, f"L'identifiant '{username}' existe déjà.")
        else:
            user = User.objects.create_user(
                username=username, password=password,
                first_name=first_name, last_name=last_name, is_staff=True
            )
            AgentProfil.objects.create(user=user, role='REGIONAL', region=region, telephone=telephone)
            messages.success(request, f"✅ Administrateur Régional '{username}' créé pour la région {region}.")
            return redirect('national_regionaux')

    regionaux = AgentProfil.objects.filter(role='REGIONAL').select_related('user').order_by('region')
    return render(request, 'registre/national_regionaux.html', {
        'espace': 'NATIONAL',
        'active_menu': 'nat_regionaux',
        'regionaux': regionaux,
    })