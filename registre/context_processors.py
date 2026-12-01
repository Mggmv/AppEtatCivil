# registre/context_processors.py
from .models import Structure


def infos_structure(request):
    structure_agent = None
    logo_url = None
    nom = "Sous-Préfecture"

    try:
        # 1. Récupération de la structure liée au profil de l'utilisateur connecté
        if hasattr(request, 'user') and request.user.is_authenticated and hasattr(request.user, 'profil'):
            structure_agent = request.user.profil.structure

        # 2. Logo personnalisé uniquement pour une Commune/Mairie ayant un logo enregistré
        if structure_agent and structure_agent.commune and structure_agent.logo:
            logo_url = structure_agent.logo.url

        # 3. Nom dynamique (compatibilité avec vos templates existants)
        struct_nom = structure_agent or Structure.objects.first()
        if struct_nom:
            if struct_nom.commune:
                nom = f"Commune de {struct_nom.commune}"
            elif struct_nom.sous_prefecture:
                nom = f"Sous-Préfecture de {struct_nom.sous_prefecture}"
    except Exception:
        # Sécurité au cas où la base de données est vide ou pas encore migrée
        nom = "Sous-Préfecture"

    return {
        'nom_structure_dynamique': nom,
        'structure_agent': structure_agent,
        'logo_structure_url': logo_url,
    }