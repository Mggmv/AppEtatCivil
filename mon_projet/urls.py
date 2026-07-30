from django.contrib import admin
from django.urls import path, include
from registre import views
from registre.admin import custom_admin_site

# NOUVEAU : Importations pour permettre l'affichage des logos téléchargés
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Page d'accueil (sans /admin/)
    path('', views.home, name='home'),
    
    # Authentification pour les agents
    path('accounts/', include('django.contrib.auth.urls')),
    
    # Administration (Tableau de bord centralisé)
    path('admin/', custom_admin_site.urls),
    
    # Vos pages de travail
    path('dashboard/', views.dashboard, name='dashboard'),
    path('extrait/<int:pk>/', views.voir_extrait, name='voir_extrait'),
    
    # Exportation du registre vers Excel
    path('exporter-registre/', views.exporter_actes_csv, name='exporter_actes'),

    # Le lien magique pour l'impression du certificat de résidence
    path('certificat/<int:certificat_id>/imprimer/', views.imprimer_certificat_residence, name='imprimer_certificat'),
    
    # Portail public de vérification de l'authenticité des actes
    path('verifier-acte/', views.verification_publique_acte, name='verification_publique'),
]

# NOUVEAU : Autorise Django à lire et afficher les fichiers du dossier 'media' en mode développement
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
