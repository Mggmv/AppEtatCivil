from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse

from .models import ActeNaissance, CertificatResidence, Structure

# Imports pour le QR Code
import qrcode
import base64
from io import BytesIO

# Imports pour export EXCEL
import csv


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
def dashboard(request):
    actes = ActeNaissance.objects.all().order_by('-date_declaration')
    return render(request, 'registre/dashboard.html', {'actes': actes})

@login_required
def voir_extrait(request, pk):
    acte = get_object_or_404(ActeNaissance, pk=pk)
    
    # Date en lettres
    date_lettres = acte.infos_naissance_lettres
    
    # BOUCLIER DE TRADUCTION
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

    # GESTION ANNEE SEULE (En l an) OU DATE COMPLETE (Le)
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

    # ==========================================
    # --- FILIATION DÉTAILLÉE ---
    # ==========================================
    
    # PÈRE
    if acte.nom_pere and str(acte.nom_pere).strip() != 'None' and str(acte.nom_pere).strip() != '':
        pere_info = f"{acte.nom_pere}"
        if acte.date_naissance_pere and str(acte.date_naissance_pere).strip() != 'None' and str(acte.date_naissance_pere).strip() != '':
            pere_info += f", né le {acte.date_naissance_pere}"
        if acte.profession_pere and str(acte.profession_pere).strip() != 'None' and str(acte.profession_pere).strip() != '':
            pere_info += f", {acte.profession_pere}"
        if acte.nationalite_pere and str(acte.nationalite_pere).strip() != 'None' and str(acte.nationalite_pere).strip() != '':
            pere_info += f" de nationalité {str(acte.nationalite_pere).strip()}"
        if acte.domicile_pere and str(acte.domicile_pere).strip() != 'None' and str(acte.domicile_pere).strip() != '':
            pere_info += f" et domicilié à {acte.domicile_pere}"
        pere_label = enfant_label 
    else:
        pere_info = "de père inconnu"
        pere_label = ""

    # MÈRE
    if acte.nom_mere and str(acte.nom_mere).strip() != 'None' and str(acte.nom_mere).strip() != '':
        mere_info = f"{acte.nom_mere}"
        if acte.date_naissance_mere and str(acte.date_naissance_mere).strip() != 'None' and str(acte.date_naissance_mere).strip() != '':
            mere_info += f", née le {acte.date_naissance_mere}"
        if acte.profession_mere and str(acte.profession_mere).strip() != 'None' and str(acte.profession_mere).strip() != '':
            mere_info += f", {acte.profession_mere}"
        if acte.nationalite_mere and str(acte.nationalite_mere).strip() != 'None' and str(acte.nationalite_mere).strip() != '':
            mere_info += f" de nationalité {str(acte.nationalite_mere).strip()}"
        if acte.domicile_mere and str(acte.domicile_mere).strip() != 'None' and str(acte.domicile_mere).strip() != '':
            mere_info += f" et domiciliée à {acte.domicile_mere}"
        mere_label = "et de " 
    else:
        mere_info = "de mère inconnue"
        mere_label = "et "

    # QR CODE
    date_str = acte.date_declaration.strftime('%d/%m/%Y') if acte.date_declaration else ""
    sp_nom = acte.structure.sous_prefecture if hasattr(acte, 'structure') and acte.structure else ""
    qr_data = f"SP DE {sp_nom}\nACTE N: {acte.numero_registre} DU {date_str}\nNOM: {acte.nom_enfant}\nSEXE: {sexe_enfant}".upper()
    qr = qrcode.QRCode(version=1, box_size=4, border=0)
    qr.add_data(qr_data); qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO(); img.save(buffer, format="PNG")
    qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')

    context = {'acte': acte, 'phrase_date': phrase_date, 'phrase_heure': phrase_heure, 'pere_info': pere_info, 'pere_label': pere_label, 'mere_info': mere_info, 'mere_label': mere_label, 'qr_base64': qr_base64, 'accord_ne': accord_ne}
    return render(request, 'registre/extrait_naissance.html', context)

@login_required
def exporter_actes_csv(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="Registre_2026.csv"'
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Numéro', 'Date Déclaration', 'Sexe', 'Nom', 'Prénoms'])
    for acte in ActeNaissance.objects.all():
        writer.writerow([acte.numero_registre, acte.date_declaration, acte.sexe, acte.nom_enfant, acte.prenoms_enfant])
    return response


def imprimer_certificat_residence(request, certificat_id):
    c = get_object_or_404(CertificatResidence, id=certificat_id)
    structure = c.structure if c.structure else Structure.objects.first()

    # --- GÉNÉRATION DU QR CODE POUR LE CERTIFICAT DE RÉSIDENCE ---
    date_str = c.date_etablissement.strftime('%d/%m/%Y') if c.date_etablissement else ""
    sp_nom = structure.sous_prefecture if structure else ""
    qr_data = f"SP DE {sp_nom}\nCERTIFICAT RESIDENCE N: {c.numero_certificat} DU {date_str}\nNOM: {c.nom} {c.prenoms}".upper()
    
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
